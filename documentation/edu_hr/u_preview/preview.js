/* CHỈ DÙNG CHO TRANG XEM TRƯỚC: công tắc phương án màu, phát lại hoạt ảnh, giả lập đổi kỳ/lọc.
   Bản thật dùng trạng thái OWL; chuyển động vẫn hoàn toàn bằng CSS (theme.css). */
(function () {
    var store = window.localStorage;
    var roots = function () { return Array.prototype.slice.call(document.querySelectorAll('[data-demo-root]')); };
    function get(key, def) { try { return store.getItem(key) || def; } catch (e) { return def; } }
    function set(key, value) { try { store.setItem(key, value); } catch (e) { /* bỏ qua */ } }

    function apply() {
        var variant = get('ehVariant', 'a'), onText = get('ehOnText', 'dark'), reduce = get('ehReduce', 'off');
        roots().forEach(function (root) {
            if (root.hasAttribute('data-fixed-variant')) { /* bảng so sánh A/B cố định */ } else {
                root.classList.toggle('eh--a', variant === 'a');
                root.classList.toggle('eh--b', variant === 'b');
            }
            root.classList.toggle('eh-ontext-white', onText === 'white');
            root.classList.toggle('eh-reduce', reduce === 'on');
        });
        document.querySelectorAll('[data-pv-variant]').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.pvVariant === variant)); });
        document.querySelectorAll('[data-pv-ontext]').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.pvOntext === onText)); });
        document.querySelectorAll('[data-pv-reduce]').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.pvReduce === reduce)); });
    }
    function replay() {
        roots().forEach(function (root) {
            root.classList.remove('eh-enter', 'eh-refresh');
            void root.offsetWidth;                       // buộc tính lại để chạy lại hoạt ảnh
            root.classList.add('eh-enter');
        });
    }
    document.addEventListener('click', function (event) {
        var t = event.target.closest('button');
        if (!t) { return; }
        if (t.dataset.pvVariant) { set('ehVariant', t.dataset.pvVariant); apply(); }
        if (t.dataset.pvOntext) { set('ehOnText', t.dataset.pvOntext); apply(); }
        if (t.dataset.pvReduce) { set('ehReduce', t.dataset.pvReduce); apply(); replay(); }
        if (t.dataset.pvReplay !== undefined) { replay(); }
        if (t.dataset.seg) {                             // nút phân đoạn (segmented)
            var group = t.closest('[data-seg-group]');
            group.querySelectorAll('button').forEach(function (b) { b.setAttribute('aria-pressed', String(b === t)); });
            document.querySelectorAll('[data-seg-panel="' + group.dataset.segGroup + '"] [data-seg-item]').forEach(function (p) {
                p.hidden = p.dataset.segItem !== t.dataset.seg;
            });
        }
        if (t.classList.contains('eh-chip') && t.closest('[data-chip-group]')) {   // chip lọc bảng
            var chips = t.closest('[data-chip-group]'), kind = t.dataset.kind;
            chips.querySelectorAll('.eh-chip').forEach(function (c) { c.setAttribute('aria-pressed', String(c === t)); });
            var scope = document.querySelector(chips.dataset.chipGroup);
            scope.querySelectorAll('[data-type]').forEach(function (row) { row.hidden = !(kind === 'all' || row.dataset.type === kind); });
            var visible = scope.querySelectorAll('[data-type]:not([hidden])').length;
            scope.querySelectorAll('[data-empty-when-none]').forEach(function (e) { e.hidden = visible !== 0; });
        }
        if (t.dataset.view) {                            // bảng <-> dòng thời gian
            document.querySelectorAll('[data-view-btn]').forEach(function (b) { b.setAttribute('aria-pressed', String(b === t)); });
            document.querySelectorAll('[data-view-panel]').forEach(function (p) { p.hidden = p.dataset.viewPanel !== t.dataset.view; });
        }
        if (t.dataset.emptyToggle !== undefined) {       // xem trạng thái trống
            var on = t.getAttribute('aria-pressed') !== 'true';
            t.setAttribute('aria-pressed', String(on));
            document.querySelectorAll('[data-has-data]').forEach(function (p) { p.hidden = on; });
            document.querySelectorAll('[data-no-data]').forEach(function (p) { p.hidden = !on; });
        }
    });

    /* Đổi kỳ: tự cập nhật (không cần bấm Xem). Giả lập: khung xương ~600 ms rồi số mới; KHÔNG chạy lại hoạt ảnh vào trang. */
    var fake = { last30: [52, 1, 5], month: [52, 0, 5], quarter: [52, 1, 5], year: [52, 2, 5], custom: [52, 1, 5] };
    var timer;
    document.querySelectorAll('[data-period-select]').forEach(function (select) {
        select.addEventListener('change', function () {
            var form = select.closest('.eh-period'), kind = select.value;
            form.querySelectorAll('[data-for]').forEach(function (f) { f.hidden = f.dataset.for.split(' ').indexOf(kind) === -1; });
            refresh(kind);
        });
        select.dispatchEvent(new Event('change'));
    });
    document.querySelectorAll('.eh-period input, .eh-period select:not([data-period-select])').forEach(function (el) {
        el.addEventListener('change', function () { refresh(); });
    });
    function refresh(kind) {
        var root = document.querySelector('[data-demo-root]');
        if (!root || !root.querySelector('[data-skel]')) { return; }
        if (root.dataset.booted !== '1') { root.dataset.booted = '1'; return; }
        clearTimeout(timer);
        root.classList.remove('eh-enter'); root.classList.add('eh-refresh');
        root.querySelectorAll('[data-skel-target]').forEach(function (e) { e.hidden = true; });
        root.querySelectorAll('[data-skel]').forEach(function (e) { e.hidden = false; });
        timer = setTimeout(function () {
            root.querySelectorAll('[data-skel]').forEach(function (e) { e.hidden = true; });
            root.querySelectorAll('[data-skel-target]').forEach(function (e) { e.hidden = false; e.classList.remove('eh-flash'); void e.offsetWidth; e.classList.add('eh-flash'); });
            var values = fake[kind] || fake.last30;
            root.querySelectorAll('[data-kpi]').forEach(function (e, i) { var v = values[i]; if (v !== undefined) { e.style.setProperty('--eh-n', v); e.querySelector('.eh-sr').textContent = v; } });
            var label = root.querySelector('[data-period-label]');
            if (label) { label.textContent = document.querySelector('[data-period-select] option:checked').textContent; }
        }, 600);
    }
    document.querySelectorAll('[data-pv-nav]').forEach(function (a) { if (location.pathname.endsWith(a.getAttribute('href'))) { a.setAttribute('aria-current', 'page'); } });
    apply();
})();
