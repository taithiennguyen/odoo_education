"""Đợt U (U3 + U4): hệ màu và hoạt ảnh nằm ở MỘT file CSS, bọc trong lớp riêng `.eh` (ngoài khối thanh menu),
tương phản đạt chuẩn, chuyển động đúng thông số, tôn trọng `prefers-reduced-motion`. Kiểm bằng cách đọc file thật."""
import ast
import re
from pathlib import Path

from odoo.tests import TransactionCase, tagged

ROOT = Path(__file__).resolve().parent.parent
THEME = ROOT / 'static' / 'src' / 'css' / 'edu_hr_theme.css'
NAV_BEGIN, NAV_END = '/* NAVBAR:BEGIN */', '/* NAVBAR:END */'
BTN_BEGIN, BTN_END = '/* BUTTONS:BEGIN */', '/* BUTTONS:END */'


def strip_comments(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def luminance(hex_color):
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(foreground, background):
    high, low = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def rules(css, parent=''):
    """[(prelude, body, ngữ_cảnh)]: khối cấp 1 và khối trong @media/@supports; @keyframes/@property có ngữ cảnh 'at'."""
    css = strip_comments(css)
    out, i, n = [], 0, len(css)
    while i < n:
        brace = css.find('{', i)
        if brace == -1:
            break
        prelude = css[i:brace].strip()
        depth, j = 1, brace + 1
        while depth and j < n:
            depth += {'{': 1, '}': -1}.get(css[j], 0)
            j += 1
        body = css[brace + 1:j - 1]
        if prelude.startswith(('@media', '@supports')):
            out.extend(rules(body, prelude))
        elif prelude.startswith('@'):
            out.append((prelude, body, 'at'))
        else:
            out.append((prelude, body, parent))
        i = j
    return out


def flat_rules(text, parent=''):
    """[(selector đầy đủ, khai báo TRỰC TIẾP)] cho CSS/SCSS lồng nhau (`&` thay bằng selector cha; @media đi vào trong)."""
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
    text = re.sub(r'(?m)^\s*//.*$', '', text)
    out, i, n, direct = [], 0, len(text), []
    while i < n:
        brace, semi = text.find('{', i), text.find(';', i)
        if brace == -1 or (semi != -1 and semi < brace):
            end = semi if semi != -1 else n
            direct.append(text[i:end + 1])
            i = end + 1
            continue
        prelude = text[i:brace].strip()
        depth, j = 1, brace + 1
        while depth and j < n:
            depth += {'{': 1, '}': -1}.get(text[j], 0)
            j += 1
        body = text[brace + 1:j - 1]
        if prelude.startswith('@media') or prelude.startswith('@supports'):
            out.extend(flat_rules(body, parent))
        elif prelude.startswith('@'):
            pass
        else:
            full = prelude.replace('&', parent) if '&' in prelude else (parent + ' ' + prelude).strip()
            out.extend(flat_rules(body, full))
        i = j
    if direct:
        out.append((parent, ''.join(direct).lower()))
    return out


@tagged('post_install', '-at_install', 'edu_hr')
class TestThemeCss(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        assert THEME.exists(), 'chưa có %s' % THEME
        cls.css = THEME.read_text(encoding='utf-8')
        cls.plain = strip_comments(cls.css)
        manifest = ast.literal_eval((ROOT / '__manifest__.py').read_text(encoding='utf-8'))
        cls.manifest_assets = manifest['assets']['web.assets_backend']

    def token(self, name):
        match = re.search(r'--%s\s*:\s*([^;]+);' % re.escape(name), self.plain)
        self.assertTrue(match, 'thiếu biến --%s' % name)
        return match.group(1).strip().lower()

    # ---------------------------------------------------------------- một file, một chỗ khai báo
    def test_theme_is_registered_in_the_backend_bundle(self):
        self.assertIn('edu_hr/static/src/css/edu_hr_theme.css', self.manifest_assets)

    def test_tokens_are_declared_only_in_the_theme_file(self):
        for path in (ROOT / 'static' / 'src').rglob('*'):
            if path.is_file() and path.suffix in ('.scss', '.css') and path != THEME:
                with self.subTest(file=path.name):
                    text = path.read_text(encoding='utf-8')
                    self.assertIsNone(re.search(r'--eh-[a-z0-9-]+\s*:', text),
                                      'biến --eh-* chỉ được khai báo trong edu_hr_theme.css')

    def test_old_navy_palette_is_gone_from_the_other_stylesheets(self):
        for name in ('scss/personal_page.scss', 'scss/organization_chart.scss'):
            with self.subTest(file=name):
                text = (ROOT / 'static' / 'src' / name).read_text(encoding='utf-8').lower()
                self.assertNotIn('#0b2a5b', text)
                self.assertNotIn('#1e6fd9', text)

    # ---------------------------------------------------------------- bảng màu đã duyệt
    def test_approved_palette_values(self):
        self.assertEqual(self.token('eh-orange'), '#ff4f00')
        self.assertEqual(self.token('eh-orange-hover'), '#ff6a2b')
        self.assertEqual(self.token('eh-orange-press'), '#ff7a3d')
        self.assertEqual(self.token('eh-purple'), '#451d3f')
        self.assertEqual(self.token('eh-purple-hover'), '#5a2a53')
        self.assertEqual(self.token('eh-bg'), '#ffffff')
        self.assertEqual(self.token('eh-on-primary'), '#1a1a1a')        # chữ tối trên nút cam
        self.assertEqual(self.token('eh-primary'), 'var(--eh-orange)')   # phương án A: cam là nút chính
        self.assertEqual(self.token('eh-secondary'), 'var(--eh-purple)')

    def test_only_variant_a_remains(self):
        self.assertNotIn('.eh--b', self.plain)
        self.assertNotIn('eh-ontext-white', self.plain)

    def test_status_colours_are_not_the_brand_orange(self):
        for name in ('eh-ok', 'eh-wait', 'eh-stop', 'eh-gone'):
            self.assertNotIn(self.token(name), ('#ff4f00', '#ff6a2b', '#ff7a3d'))

    def test_text_contrast_meets_wcag_aa(self):
        pairs = {
            'chữ tối / trắng': ('eh-ink', 'eh-bg'), 'chữ phụ / trắng': ('eh-ink-muted', 'eh-bg'),
            'chữ phụ / nền thẻ': ('eh-ink-muted', 'eh-surface-alt'),
            'chữ nút cam': ('eh-on-primary', 'eh-orange'), 'chữ nút cam rê chuột': ('eh-on-primary', 'eh-orange-hover'),
            'chữ nút cam nhấn': ('eh-on-primary', 'eh-orange-press'), 'chữ trắng / tím': ('eh-on-secondary', 'eh-purple'),
            'tím rê chuột': ('eh-on-secondary', 'eh-purple-hover'), 'tím nhấn': ('eh-on-secondary', 'eh-purple-press'),
            'nhãn xanh': ('eh-ok', 'eh-ok-bg'), 'nhãn hổ phách': ('eh-wait', 'eh-wait-bg'),
            'nhãn đỏ': ('eh-stop', 'eh-stop-bg'), 'nhãn xám': ('eh-gone', 'eh-gone-bg'),
            'chữ tím / thanh tiêu đề khối': ('eh-title-ink', 'eh-title-bg'),
            'chữ tím / thanh menu': ('eh-purple', 'eh-nav-bg'),
            'chữ tím / thanh menu rê chuột': ('eh-purple', 'eh-nav-hover'),
            'chữ tối / mục thả xuống rê chuột': ('eh-ink', 'eh-title-bg'),
            'nút phụ: chữ tím / trắng': ('eh-purple', 'eh-bg'),
            'nút phụ rê chuột: chữ tím / tím nhạt': ('eh-purple', 'eh-purple-tint'),
            'nút phụ trên thanh hồng đào': ('eh-purple', 'eh-title-bg'),
            'nút vô hiệu: chữ / nền xám': ('eh-disabled-ink', 'eh-disabled-bg'),
            'nút nguy hiểm: chữ trắng / đỏ': ('eh-on-secondary', 'eh-stop'),
        }
        values = {}
        for label, (fg, bg) in pairs.items():
            resolved = []
            for name in (fg, bg):
                value = self.token(name)
                while value.startswith('var('):
                    value = self.token(value[6:-1])
                resolved.append(value)
            values[label] = contrast(*resolved)
        for label, ratio in values.items():
            with self.subTest(pair=label):
                self.assertGreaterEqual(ratio, 4.5, '%s chỉ đạt %.2f:1' % (label, ratio))

    def test_orange_is_never_used_as_small_text_colour(self):
        for prelude, body, _parent in rules(self.css):
            if self.in_navbar_block(prelude):
                continue
            for match in re.finditer(r'(?<![-\w])color\s*:\s*([^;}]+)', body):
                value = match.group(1).strip().lower()
                with self.subTest(selector=prelude):
                    self.assertFalse(
                        'eh-orange' in value or '#ff4f00' in value or 'var(--eh-primary)' in value,
                        'không dùng cam làm màu chữ: %s { color: %s }' % (prelude, value))

    def in_navbar_block(self, prelude):
        return prelude.startswith('.o_main_navbar') or '.o_main_navbar' in prelude

    # ---------------------------------------------------------------- phạm vi: chỉ lớp `.eh` (+ khối thanh menu)
    def test_navbar_block_is_one_marked_block(self):
        self.assertEqual(self.css.count(NAV_BEGIN), 1)
        self.assertEqual(self.css.count(NAV_END), 1)
        self.assertLess(self.css.index(NAV_BEGIN), self.css.index(NAV_END))
        block = self.css[self.css.index(NAV_BEGIN):self.css.index(NAV_END)].lower()
        for needle in ('#ffede6', '#f3cfc3', '#ffdccf', '#451d3f', '.o_main_navbar'):
            self.assertIn(needle, block)

    def test_every_rule_outside_the_navbar_block_is_scoped_to_eh(self):
        before = self.css[:self.css.index(BTN_BEGIN)]
        after = self.css[self.css.index(NAV_END) + len(NAV_END):]
        for label, part in (('trước khối menu', before), ('sau khối menu', after)):
            for prelude, _body, parent in rules(part):
                if prelude.startswith('@') or parent == 'at':
                    continue                                      # @property, @keyframes (không chọn phần tử)
                for selector in [piece.strip() for piece in prelude.split(',')]:
                    with self.subTest(part=label, selector=selector):
                        self.assertRegex(selector, r'^\.eh\b', 'selector ngoài lớp .eh sẽ rò sang giao diện Odoo')

    def test_navbar_block_only_touches_the_main_navbar(self):
        block = self.css[self.css.index(NAV_BEGIN) + len(NAV_BEGIN):self.css.index(NAV_END)]
        for prelude, _body, parent in rules(block):
            if prelude.startswith('@') or parent == 'at':
                continue
            for selector in [piece.strip() for piece in prelude.split(',')]:
                with self.subTest(selector=selector):
                    self.assertRegex(selector, r'^\.o_main_navbar\b|^\.o-dropdown--menu\b|^\.o_navbar_apps_menu\b')

    def test_no_global_selectors_or_imports(self):
        self.assertNotRegex(self.plain, r'(^|[},\s])(:root|html|body)\s*[,{]')
        self.assertNotIn('@import', self.plain)
        eh_part = strip_comments(self.css[:self.css.index(BTN_BEGIN)]).replace(self.reduced_motion_block(), '')
        self.assertNotIn('!important', eh_part)

    def test_navbar_keeps_the_standard_odoo_notification_badge(self):
        block = self.css[self.css.index(NAV_BEGIN):self.css.index(NAV_END)]
        self.assertNotIn('badge', block)                       # huy hiệu thông báo giữ màu chuẩn của Odoo

    # ---------------------------------------------------------------- hoạt ảnh (U4)
    def test_animation_durations_follow_the_approved_values(self):
        self.assertEqual(self.token('eh-dur-fast'), '150ms')
        self.assertEqual(self.token('eh-dur'), '200ms')
        self.assertEqual(self.token('eh-dur-slow'), '250ms')
        self.assertEqual(self.token('eh-dur-count'), '750ms')
        self.assertRegex(self.plain, r'\.eh-bar-fill\s*\{[^}]*animation:\s*eh-grow\s+650ms')

    def test_reduced_motion_is_respected(self):
        block = self.reduced_motion_block()
        self.assertTrue(block)
        self.assertIn('animation-duration', block)
        self.assertIn('transition-duration', block)

    def reduced_motion_block(self):
        match = re.search(r'@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{', self.plain)
        if not match:
            return ''
        depth, i = 1, match.end()
        while depth and i < len(self.plain):
            depth += {'{': 1, '}': -1}.get(self.plain[i], 0)
            i += 1
        return self.plain[match.start():i]

    def test_no_per_row_animation_and_no_endless_animation_except_skeleton(self):
        for prelude, body, _parent in rules(self.css):
            if prelude.startswith('@'):
                continue
            if re.search(r'\b(tr|td|th|li|tbody)\b', prelude):
                with self.subTest(selector=prelude):
                    self.assertNotIn('animation', body, 'danh sách dài không được hoạt ảnh theo dòng')
            if 'infinite' in body or re.search(r'animation:[^;]*\blinear\b', body):
                self.assertIn('eh-skel', prelude)

    def test_entry_animations_only_under_the_enter_class(self):
        for prelude, body, _parent in rules(self.css):
            if 'animation' in body and any(word in prelude for word in ('.eh-kpi', '.eh-num', '.eh-bar-fill')):
                with self.subTest(selector=prelude):
                    self.assertIn('.eh-enter', prelude, 'hoạt ảnh nặng chỉ chạy ở lần vào trang, không chạy khi đổi kỳ')

    # ================================================================ Đợt U – sửa sau nghiệm thu: hệ màu mới
    NAVBAR_BG, NAVBAR_LINE, NAVBAR_HOVER = '#ffede6', '#f3cfc3', '#ffdccf'

    def navbar_block(self):
        return strip_comments(self.css[self.css.index(NAV_BEGIN):self.css.index(NAV_END)]).lower()

    def declarations(self, text, selector):
        """Khai báo TRỰC TIẾP trong khối `selector { ... }` đầu tiên của `text` (bỏ phần lồng bên trong)."""
        plain = strip_comments(text)
        start = plain.find(selector + ' {')
        if start < 0:                                         # selector đứng trong một danh sách chọn chung
            for grouped, declared in flat_rules(plain):
                if selector in [piece.strip() for piece in grouped.split(',')]:
                    return declared
        self.assertGreaterEqual(start, 0, 'không thấy khối %s' % selector)
        i = plain.index('{', start) + 1
        depth, out = 1, []
        while depth and i < len(plain):
            ch = plain[i]
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
            elif depth == 1:
                out.append(ch)
            i += 1
        return ''.join(out).lower()

    def test_title_bar_and_menu_tokens(self):
        self.assertEqual(self.token('eh-title-bg'), '#fff4ef')
        self.assertEqual(self.token('eh-title-line'), '#f3cfc3')
        self.assertEqual(self.token('eh-title-ink'), 'var(--eh-purple)')
        self.assertEqual(self.token('eh-nav-bg'), self.NAVBAR_BG)
        self.assertEqual(self.token('eh-nav-hover'), self.NAVBAR_HOVER)

    def test_block_title_bar_is_peach_with_dark_purple_text_and_a_3px_orange_edge(self):
        body = self.declarations(self.plain, '.eh .eh-block-title')
        self.assertIn('background: var(--eh-title-bg)', body)
        self.assertIn('border: 1px solid var(--eh-title-line)', body)
        self.assertIn('border-left: 3px solid var(--eh-orange)', body)
        self.assertIn('color: var(--eh-title-ink)', body)

    def test_personal_page_title_bars_and_header_are_no_longer_purple_blocks(self):
        scss = (ROOT / 'static' / 'src' / 'scss' / 'personal_page.scss').read_text(encoding='utf-8')
        header = self.declarations(scss, '.o_eduhr_header')
        self.assertRegex(header, r'background(-color)?:\s*var\(--eh-bg\)')
        self.assertNotRegex(header, r'background[^;]*(purple|#451d3f)')
        self.assertIn('border-bottom: 1px solid', header)
        self.assertNotIn('color: #fff', header)
        title = self.declarations(scss, '.o_eduhr_card-title')
        self.assertRegex(title, r'background(-color)?:\s*var\(--eh-title-bg\)')
        self.assertIn('border-left: 3px solid var(--eh-orange)', title)
        self.assertIn('color: var(--eh-title-ink)', title)
        self.assertNotIn('color: #fff', title)

    def test_no_large_purple_surfaces_anywhere(self):
        """Mảng tím đậm chỉ còn ở nút phụ, mục/tab/chip đang chọn, viên mục menu và ảnh đại diện tròn nhỏ."""
        allowed = ('.eh-btn-secondary', '.btn-secondary', '.btn-outline', '[aria-pressed="true"]', '.eh-bar-fill',
                   '.o_eduhr_tab.active', '.o_eduhr_mode.active', '.o_eduhr_mode:hover', '.o_main_navbar',
                   '.eh-tab-active', '.btn.active', '.edu_hr_chart_avatar', '.edu_hr_chart_action:hover', '.edu_hr_chart_board:hover')
        sources = [('theme', self.css)]
        for path in (ROOT / 'static' / 'src' / 'scss').glob('*.scss'):
            sources.append((path.name, path.read_text(encoding='utf-8')))
        purple = r'background(-color)?\s*:\s*(var\(--(eh-(purple(?!-tint)|secondary)[a-z-]*|chart-navy|chart-blue)\)|#451d3f|#5a2a53)'
        for label, text in sources:
            for selector, declarations in flat_rules(text):
                if re.search(purple, declarations):
                    with self.subTest(file=label, selector=selector):
                        self.assertTrue(any(a in selector for a in allowed),
                                        'mảng tím đậm không được dùng cho khối lớn: %s' % selector)

    def test_header_strip_mode_buttons_are_outlined_purple(self):
        scss = (ROOT / 'static' / 'src' / 'scss' / 'personal_page.scss').read_text(encoding='utf-8')
        mode = self.declarations(scss, '.o_eduhr_mode')
        self.assertIn('border: 1px solid var(--eh-purple)', mode)
        self.assertIn('color: var(--eh-purple)', mode)

    def test_left_navigation_tabs_are_white_with_a_purple_pill_when_active(self):
        scss = (ROOT / 'static' / 'src' / 'scss' / 'personal_page.scss').read_text(encoding='utf-8')
        tab = self.declarations(scss, '.o_eduhr_tab')
        self.assertRegex(tab, r'background(-color)?:\s*var\(--eh-bg\)')
        self.assertIn('color: var(--eh-purple)', tab)
        self.assertRegex(scss, r'&\.active\s*\{[^}]*background-color:\s*var\(--eh-purple\);[^}]*color:\s*#fff')

    def test_navbar_is_peach_with_a_hairline_and_a_soft_shadow(self):
        block = self.navbar_block()
        main = self.declarations(block, '.o_main_navbar')
        self.assertIn('background: %s' % self.NAVBAR_BG, main)
        self.assertIn('border-bottom: 1px solid %s' % self.NAVBAR_LINE, main)
        self.assertIn('box-shadow:', main)
        self.assertNotRegex(main, r'(?<![-\w])background\s*:\s*#451d3f')
        self.assertIn('--navbar-entry-backgroundcolor--hover: %s' % self.NAVBAR_HOVER, main)
        self.assertRegex(main, r'--navbar-entry-color: #451d3f')

    def test_navbar_selected_entry_is_a_dark_purple_pill_with_white_text(self):
        """Odoo 19 đánh dấu mục menu đang mở bằng `.show` / aria-expanded (mục lá không có lớp `.active`)."""
        block = self.navbar_block()
        match = re.search(r'([^{}]*\.show[^{}]*)\{([^}]*)\}', block)
        self.assertTrue(match, 'thiếu quy tắc cho mục đang mở (.show)')
        self.assertIn('aria-expanded="true"', match.group(1))
        self.assertRegex(match.group(2), r'background:\s*#451d3f')
        self.assertRegex(match.group(2), r'color:\s*#ffffff')
        self.assertIn('border-radius', match.group(2))
        self.assertNotIn('#ff4f00', block, 'gạch chân cam của bản cũ đã bỏ; mục chọn là viên tím')

    def test_navbar_dropdown_is_white_with_dark_text_and_a_very_light_peach_hover(self):
        block = self.navbar_block()
        self.assertRegex(block, r'\.o-dropdown--menu[^{]*\{[^}]*background:\s*#ffffff')
        self.assertRegex(block, r'\.dropdown-item:hover[^{]*\{[^}]*background:\s*#fff4ef')

    def test_navbar_colours_do_not_leak_to_the_page_below(self):
        """Phần ngoài `.eh` chỉ có thanh menu; mọi quy tắc của khối menu nhắm vào thanh hoặc menu thả xuống của nó."""
        for prelude, _body, parent in rules(self.navbar_block()):
            if prelude.startswith('@') or parent == 'at':
                continue
            for selector in [piece.strip() for piece in prelude.split(',')]:
                self.assertRegex(selector, r'^\.o_main_navbar\b|^\.o-dropdown--menu\b|^\.o_navbar_apps_menu\b')

    def test_menu_and_title_bar_use_the_new_tokens_not_literals_in_the_page_styles(self):
        for name in ('scss/personal_page.scss', 'scss/organization_chart.scss'):
            text = (ROOT / 'static' / 'src' / name).read_text(encoding='utf-8').lower()
            for literal in (self.NAVBAR_BG, self.NAVBAR_LINE, '#fff4ef', self.NAVBAR_HOVER):
                self.assertNotIn(literal, text, '%s: màu phải lấy từ biến trong edu_hr_theme.css' % name)

    # ================================================================ Đợt U – quy tắc nút mới (cam nhiều hơn)
    def buttons_block(self):
        return strip_comments(self.css[self.css.index(BTN_BEGIN):self.css.index(BTN_END)]).lower()

    def test_buttons_block_is_one_marked_block_before_the_navbar_block(self):
        self.assertEqual(self.css.count(BTN_BEGIN), 1)
        self.assertEqual(self.css.count(BTN_END), 1)
        self.assertLess(self.css.index(BTN_BEGIN), self.css.index(BTN_END))
        self.assertLess(self.css.index(BTN_END), self.css.index(NAV_BEGIN), 'hai khối gỡ độc lập, không lồng nhau')
        block = self.buttons_block()
        for needle in ('.btn.btn-primary', '#ff4f00', '#ff6a2b', '#ff7a3d', '#1a1a1a', '#451d3f'):
            self.assertIn(needle, block)

    def test_buttons_block_overrides_only_the_odoo_primary_button(self):
        """Phạm vi toàn hệ thống nằm gọn ở nút chính `.btn-primary`: không đụng nút nguy hiểm, nút phụ, nút liên kết."""
        for prelude, _body, parent in rules(self.buttons_block()):
            if prelude.startswith('@') or parent == 'at':
                continue
            for selector in [piece.strip() for piece in prelude.split(',')]:
                with self.subTest(selector=selector):
                    self.assertRegex(selector, r'^\.btn\.btn-primary\b', 'khối BUTTONS chỉ nhắm .btn.btn-primary')
        for word in ('danger', 'secondary', 'warning', 'success', 'btn-link', 'btn-outline'):
            self.assertNotIn(word, self.buttons_block())

    def test_odoo_primary_button_uses_orange_with_dark_text_in_every_state(self):
        """Odoo đặt $variable-prefix = '' nên biến nút là --btn-*, không phải --bs-btn-*."""
        block = self.buttons_block()
        body = self.declarations(block, '.btn.btn-primary')
        for expected in ('--btn-color: #1a1a1a', '--btn-bg: #ff4f00', '--btn-border-color: #ff4f00',
                         '--btn-hover-color: #1a1a1a', '--btn-hover-bg: #ff6a2b', '--btn-hover-border-color: #ff6a2b',
                         '--btn-active-color: #1a1a1a', '--btn-active-bg: #ff7a3d', '--btn-active-border-color: #ff7a3d'):
            self.assertIn(expected, body)
        for state in ('disabled-bg', 'disabled-color', 'disabled-border-color'):
            self.assertIn('--btn-%s:' % state, body)
        self.assertNotIn('--btn-disabled-bg: #ff4f00', body, 'nút vô hiệu hóa phải xám, không còn cam')
        self.assertIn('--btn-disabled-opacity: 1', body)

    def test_no_bootstrap_prefixed_button_variables_anywhere(self):
        self.assertNotIn('--bs-btn', self.plain, 'sai tiền tố: Odoo 19 dùng --btn-*')

    def test_eh_bridge_for_odoo_buttons_uses_the_real_variable_names(self):
        primary = self.declarations(self.plain, '.eh .btn-primary')
        for expected in ('--btn-bg: var(--eh-primary)', '--btn-color: var(--eh-on-primary)',
                         '--btn-hover-bg: var(--eh-primary-hover)', '--btn-active-bg: var(--eh-primary-press)',
                         '--btn-disabled-bg: var(--eh-disabled-bg)'):
            self.assertIn(expected, primary)

    def test_secondary_buttons_are_white_with_purple_border_and_text(self):
        for selector in ('.eh .eh-btn-secondary', '.eh .btn-secondary', '.eh .btn-outline-secondary', '.eh .btn-outline-primary'):
            with self.subTest(selector=selector):
                body = self.declarations(self.plain, selector)
                self.assertTrue('background: var(--eh-bg)' in body or '--btn-bg: var(--eh-bg)' in body)
                self.assertTrue('border-color: var(--eh-purple)' in body or '--btn-border-color: var(--eh-purple)' in body)
                self.assertTrue(re.search(r'(?<![-\w])color: var\(--eh-purple\)|--btn-color: var\(--eh-purple\)', body))

    def test_selected_button_is_a_purple_pill(self):
        body = self.declarations(self.plain, '.eh .btn.active')
        self.assertIn('var(--eh-purple)', body)
        self.assertIn('var(--eh-on-secondary)', body)

    def test_danger_buttons_stay_red(self):
        body = self.declarations(self.plain, '.eh .eh-btn-danger')
        self.assertIn('var(--eh-stop)', body)
        for prelude, body_, _parent in rules(self.css):
            if 'danger' in prelude and '.eh-btn-danger' not in prelude:
                with self.subTest(selector=prelude):
                    self.assertNotRegex(body_, r'eh-(orange|primary|purple|secondary)',
                                        'nút nguy hiểm phải giữ đỏ, không đổi sang cam/tím')

    def test_disabled_buttons_are_grey(self):
        self.assertEqual(self.token('eh-disabled-bg'), '#ebebee')
        body = self.declarations(self.plain, '.eh .eh-btn[disabled]')
        self.assertIn('var(--eh-disabled-bg)', body)
        self.assertIn('var(--eh-disabled-ink)', body)
        self.assertNotRegex(body, r'opacity\s*:\s*0?\.\d')

    def test_focus_ring_is_dark_purple_and_keeps_3_to_1_against_every_background(self):
        self.assertEqual(self.token('eh-focus'), '#451d3f')
        eh_btn = self.declarations(self.plain, '.eh .eh-btn:focus-visible')
        self.assertIn('outline: 3px solid var(--eh-focus)', eh_btn)
        odoo_btn = self.declarations(self.plain, '.eh .btn:focus-visible')
        self.assertIn('outline: 3px solid var(--eh-focus)', odoo_btn)
        global_btn = self.declarations(self.buttons_block(), '.btn.btn-primary:focus-visible')
        self.assertIn('outline: 3px solid #451d3f', global_btn)
        ring = '#451d3f'
        for label, background in {'trắng': '#ffffff', 'thanh hồng đào': '#fff4ef', 'thanh menu': '#ffede6',
                                  'menu hover': '#ffdccf', 'cam nút chính': '#ff4f00', 'cam rê chuột': '#ff6a2b',
                                  'tím nhạt': '#f1ebf0', 'xám vô hiệu': '#ebebee'}.items():
            with self.subTest(background=label):
                self.assertGreaterEqual(contrast(ring, background), 3.0, 'vòng focus mất trên nền %s' % label)

    def test_orange_primary_button_class_still_uses_the_tokens(self):
        body = self.declarations(self.plain, '.eh .eh-btn-primary')
        self.assertIn('background: var(--eh-primary)', body)
        self.assertIn('color: var(--eh-on-primary)', body)
        self.assertEqual(self.token('eh-on-primary'), '#1a1a1a')

    def test_templates_keep_danger_red_and_do_not_use_outline_primary_for_actions(self):
        """Nút xác nhận = cam (`btn-primary`); chọn mục = viên tím (`btn-outline-secondary active`); xóa = đỏ."""
        texts = {path.name: path.read_text(encoding='utf-8') for path in (ROOT / 'static' / 'src' / 'xml').glob('*.xml')}
        for name, text in texts.items():
            with self.subTest(template=name):
                self.assertNotIn('btn-outline-primary', text, 'hành động xác nhận phải là nút cam; chọn mục là viên tím')
        scoped = texts['scoped_profiles.xml']
        self.assertIn('btn-outline-danger', scoped)
        self.assertRegex(scoped, r'class="btn btn-primary"[^>]*t-esc="statusTargetLabel"')
