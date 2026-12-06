/** Định dạng dùng chung của giao diện edu_hr. */

/** YYYY-MM-DD → dd/mm/yyyy (chuỗi khác giữ nguyên). */
export function formatDate(value) {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value || "");
    return match ? `${match[3]}/${match[2]}/${match[1]}` : value || "";
}

/** Đổi mọi ngày YYYY-MM-DD trong một chuỗi sang dd/mm/yyyy (ví dụ "2020-01-01 – nay"). */
export function formatDatesIn(text) {
    return (text || "").replace(/(\d{4})-(\d{2})-(\d{2})/g, "$3/$2/$1");
}
