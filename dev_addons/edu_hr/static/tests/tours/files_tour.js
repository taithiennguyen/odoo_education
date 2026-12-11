/** Tour Đợt H4: tải lên/tải xuống tệp THẬT bằng trình duyệt thật (chỉ nạp khi chạy test, bundle web.assets_tests).
 * Trưởng khoa chọn tệp bằng ô chọn tệp của giao diện; mọi tệp tải về được so SHA-256 với tệp gốc.
 * Tệp mẫu: static/tests/samples/ (Word/Excel/Pillow/reportlab ghi, xem scripts/make_h4_samples.py). */
import { registry } from "@web/core/registry";

const SAMPLES = "/edu_hr/static/tests/samples/";
const UPLOAD = "/edu_hr/attachment/upload";
const MIB = 1024 * 1024;
const ROW = "li.list-group-item";
const PDF_HEAD = "%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n";
const OOXML_WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
const OOXML_EXCEL = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
// [tệp mẫu, tên khi tải lên (có dấu; một số ở dạng NFD), loại nội dung, ghi chú]
const KINDS = [
    ["quyet-dinh-mau.pdf", "Quyết định khen thưởng.pdf", "application/pdf"],
    ["anh-mau.jpg", "Ảnh chụp quyết định.jpg", "image/jpeg"],
    ["anh-mau.png", "Ảnh chụp quyết định.png", "image/png"],
    ["van-ban-mau.doc", "Văn bản Word cũ.doc".normalize("NFD"), "application/msword"],
    ["van-ban-mau.docx", "Văn bản Word.docx", OOXML_WORD],
    ["bang-mau.xls", "Bảng Excel cũ.xls".normalize("NFD"), "application/vnd.ms-excel"],
    ["bang-mau.xlsx", "Bảng Excel.xlsx", OOXML_EXCEL],
];

function fail(message) {
    throw new Error(message);
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function until(predicate, what, ms = 110000) {
    const started = Date.now();
    while (Date.now() - started < ms) {
        const value = predicate();
        if (value) {
            return value;
        }
        await sleep(100);
    }
    return fail(`Hết giờ chờ: ${what}`);
}

async function sha256(buffer) {
    const digest = await crypto.subtle.digest("SHA-256", buffer);
    return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

const links = () => [...document.querySelectorAll(`${ROW} a[download]`)];
const linkNames = () => links().map((link) => link.innerText.trim());
const alertText = () => (document.querySelector("p.alert-danger") || {}).innerText || "";

function pickFile(file) {
    const input = document.querySelector(`${ROW} input[type=file]`);
    if (!input) {
        fail("Không thấy ô chọn tệp trong dòng quyết định");
    }
    const transfer = new DataTransfer();
    transfer.items.add(file);
    input.files = transfer.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
}

function paddedPdf(size) {
    const head = new TextEncoder().encode(PDF_HEAD);
    const bytes = new Uint8Array(size);
    bytes.set(head);
    return bytes;
}

async function fetchSample(name) {
    const response = await fetch(SAMPLES + name);
    if (!response.ok) {
        fail(`Không lấy được tệp mẫu ${name}: ${response.status}`);
    }
    return new Uint8Array(await response.arrayBuffer());
}

/** Tải lên bằng giao diện rồi tải về qua đường dẫn của chính giao diện; so từng byte (SHA-256), tên và loại nội dung. */
async function uploadAndVerify(bytes, sentName, mimes, label) {
    const expectedName = sentName.normalize("NFC");
    const before = linkNames().length;
    const started = performance.now();
    pickFile(new File([bytes], sentName, { type: "application/octet-stream" }));
    const link = await until(
        () => links().find((item) => item.innerText.trim() === expectedName),
        `${label}: tệp "${expectedName}" xuất hiện trong dòng sau khi tải lên (lỗi: ${alertText()})`
    );
    const uploaded = performance.now() - started;
    if (linkNames().length !== before + 1) {
        fail(`${label}: số tệp phải tăng đúng 1`);
    }
    const fetched = performance.now();
    const response = await fetch(link.href);
    if (!response.ok) {
        fail(`${label}: tải về lỗi ${response.status}`);
    }
    const buffer = await response.arrayBuffer();
    const downloaded = performance.now() - fetched;
    if (buffer.byteLength !== bytes.byteLength || (await sha256(buffer)) !== (await sha256(bytes))) {
        fail(`${label}: nội dung tải về khác tệp gốc (SHA-256)`);
    }
    const disposition = response.headers.get("Content-Disposition") || "";
    const match = /filename\*=UTF-8''([^;]+)/.exec(disposition);
    if (!match || decodeURIComponent(match[1]) !== expectedName) {
        fail(`${label}: tên tải về sai, tiêu đề: ${disposition}`);
    }
    const served = (response.headers.get("Content-Type") || "").split(";")[0];
    if (!mimes.includes(served)) {
        fail(`${label}: loại nội dung ${served} không thuộc ${mimes}`);
    }
    // eslint-disable-next-line no-console
    console.log(`H4 – ${label}: ${bytes.byteLength} byte, tải lên ${uploaded.toFixed(0)} ms, tải xuống ${downloaded.toFixed(0)} ms`);
}

/** Thay tệp trong yêu cầu tải lên mà GIAO DIỆN gửi bằng tệp quá lớn: chứng minh máy chủ không tin chặn của giao diện. */
async function serverRefusesOversize(sizeBytes, expectedStatus, expectedText, label) {
    const original = window.fetch;
    const seen = [];
    window.fetch = async (url, init) => {
        if (String(url).includes(UPLOAD) && init && init.body instanceof FormData) {
            init.body.set("ufile", new File([paddedPdf(sizeBytes)], "Vuot-gioi-han.pdf", { type: "application/pdf" }));
            try {
                const response = await original(url, init);
                seen.push({ status: response.status, text: await response.clone().text() });
                return response;
            } catch (error) {
                seen.push({ error: String(error) });
                throw error;
            }
        }
        return original(url, init);
    };
    try {
        pickFile(new File([paddedPdf(2048)], "Hop-le-nho.pdf", { type: "application/pdf" }));     // qua được chặn của giao diện
        await until(() => seen.length, `${label}: máy chủ trả lời`);
    } finally {
        // chờ giao diện xử lý xong phản hồi rồi mới trả fetch về nguyên bản
        await until(() => alertText().includes(expectedText), `${label}: giao diện hiện lại thông báo của máy chủ (đang hiện: ${alertText()})`);
        window.fetch = original;
    }
    const [answer] = seen;
    if (answer.error) {
        fail(`${label}: trình duyệt không đọc được phản hồi của máy chủ (${answer.error})`);
    }
    if (answer.status !== expectedStatus || !answer.text.includes(expectedText)) {
        fail(`${label}: mong ${expectedStatus} chứa "${expectedText}", nhận ${answer.status}: ${answer.text.slice(0, 200)}`);
    }
    if (!alertText().includes(expectedText)) {
        fail(`${label}: giao diện phải hiện lại thông báo của máy chủ, đang hiện: ${alertText()}`);
    }
}

// Ghi thời gian của từng yêu cầu tải lên do GIAO DIỆN gửi (lưu ý: trong bài test, trình duyệt có Fetch.enable nên chậm hơn thực tế).
const nativeFetch = window.fetch.bind(window);
window.fetch = async (url, init) => {
    if (!String(url).includes(UPLOAD)) {
        return nativeFetch(url, init);
    }
    const started = performance.now();
    try {
        return await nativeFetch(url, init);
    } finally {
        // eslint-disable-next-line no-console
        console.log(`H4 – yêu cầu tải lên: ${(performance.now() - started).toFixed(0)} ms trong fetch`);
    }
};

const UPLOAD_LABEL = `${ROW} label:contains("Tải lên tệp")`;

// Mặc định một bước tour chờ 10 s; tour chỉ cho đặt tối đa 60 s.
function step(content, run, trigger = UPLOAD_LABEL) {
    return { trigger, content, run, timeout: 60000 };
}

/** Tệp lớn: trình duyệt của bài test Odoo bật Fetch.enable của DevTools nên mỗi yêu cầu có thân 10 MB phải đi qua
 * websocket kiểm thử (đo độc lập: 93 ms khi không bật, 18 s khi bật; máy chủ chỉ mất 31 ms) và có thể mất cả phút.
 * Một bước tour tối đa 60 s, nên tách làm hai bước: bước 1 khởi động, bước 2 chờ kết quả (tổng tối đa 120 s). */
function bigSteps(content, start) {
    return [
        step(`${content} (bắt đầu)`, () => {
            window.__h4 = start().then(() => null, (error) => error);
        }),
        step(`${content} (chờ kết quả)`, async () => {
            const error = await window.__h4;
            if (error) {
                throw error;
            }
        }, ROW),
    ];
}

/* Đợt H4 tách làm ba tour chạy nối tiếp trong cùng một test (mỗi tour một trình duyệt mới) để mỗi lần chạy ngắn hơn,
   ít bị ngắt kết nối khi máy nặng. Dữ liệu giữ nguyên giữa các tour: 8 tệp sau tour 1, vẫn 8 sau tour 2, 10 sau tour 3. */
const OPEN_RECORD = [
    { trigger: ".o_edu_hr_dashboard .eh-tab[data-tab='people']", content: "Tab danh sách nhân sự", run: "click" },
    { trigger: ".o_edu_hr_dash_people td button:contains('NS H4 UI')", content: "Mở hồ sơ", run: "click" },
    { trigger: "button[aria-pressed]:contains('Khen thưởng')", content: "Mở quá trình Khen thưởng", run: "click" },
    { trigger: `${ROW} label:contains("Tải lên tệp")`, content: "Dòng quyết định có nút tải lên" },
];

registry.category("web_tour.tours").add("edu_hr_h4_files_types", {
    steps: () => [
        ...OPEN_RECORD,
        ...KINDS.map(([sample, name, mime]) => step(`Tải lên và tải về ${sample}`, async () => {
            const bytes = await fetchSample(sample);
            await uploadAndVerify(bytes, name, mime === OOXML_WORD || mime === OOXML_EXCEL
                ? [mime, "application/octet-stream"] : [mime], sample);
        })),
        ...bigSteps("Tệp 9,9 MB được chấp nhận và tải về đúng từng byte", () =>
            uploadAndVerify(paddedPdf(Math.floor(9.9 * MIB)), "Gần giới hạn 9,9 MB.pdf", ["application/pdf"], "9,9 MiB")),
    ],
});

registry.category("web_tour.tours").add("edu_hr_h4_files_oversize", {
    steps: () => [
        ...OPEN_RECORD,
        step("Giao diện chặn tệp 10,1 MB bằng thông báo tiếng Việt và không gửi yêu cầu nào", async () => {
            const original = window.fetch;
            let uploads = 0;
            window.fetch = (url, init) => {
                if (String(url).includes(UPLOAD)) {
                    uploads += 1;
                }
                return original(url, init);
            };
            try {
                const before = linkNames().length;
                pickFile(new File([paddedPdf(Math.floor(10.1 * MIB))], "Qua-10mb.pdf", { type: "application/pdf" }));
                await until(() => alertText().includes("lớn hơn 10 MB"), `thông báo "lớn hơn 10 MB" (đang hiện: ${alertText()})`);
                await sleep(300);
                if (uploads !== 0) {
                    fail(`Giao diện không được gửi tệp quá 10 MB (đã gửi ${uploads} lần)`);
                }
                if (linkNames().length !== before) {
                    fail("Tệp quá 10 MB không được xuất hiện trong danh sách");
                }
            } finally {
                window.fetch = original;
            }
        }),
        ...bigSteps("Máy chủ tự từ chối tệp 10,1 MB dù giao diện bị qua mặt", () => serverRefusesOversize(
            Math.floor(10.1 * MIB), 400, "lớn hơn 10 MB", "10,1 MiB gửi thẳng")),
        ...bigSteps("Máy chủ từ chối yêu cầu 12 MB bằng thông báo tiếng Việt, trình duyệt đọc được phản hồi", () => serverRefusesOversize(
            12 * MIB, 413, "tối đa 10 MB", "12 MiB gửi thẳng")),
        step("Vẫn còn đúng 8 tệp hợp lệ, không có tệp quá cỡ nào lọt vào", async () => {
            const names = linkNames();
            if (names.length !== KINDS.length + 1) {
                fail(`Phải còn ${KINDS.length + 1} tệp, đang có ${names.length}: ${names}`);
            }
        }),
    ],
});

registry.category("web_tour.tours").add("edu_hr_h4_files_limit", {
    steps: () => [
        ...OPEN_RECORD,
        step("Tệp thứ 9 và thứ 10", async () => {
            await uploadAndVerify(paddedPdf(2048), "Tệp thứ chín.pdf", ["application/pdf"], "tệp 9");
            await uploadAndVerify(paddedPdf(4096), "Tệp thứ mười.pdf", ["application/pdf"], "tệp 10");
        }, ROW),
        {
            trigger: `${ROW} a[download]:contains("Tệp thứ mười.pdf")`,
            content: "Đủ 10 tệp thì giao diện không còn nút tải lên",
            run: async () => {
                await sleep(300);
                if (document.querySelector(`${ROW} input[type=file]`)) {
                    fail("Đủ 10 tệp mà vẫn còn ô chọn tệp");
                }
                if (linkNames().length !== 10) {
                    fail(`Phải có đúng 10 tệp, đang có ${linkNames().length}`);
                }
            },
        },
    ],
});
