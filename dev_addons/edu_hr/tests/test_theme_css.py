"""Đợt U (U3 + U4): hệ màu và hoạt ảnh nằm ở MỘT file CSS, bọc trong lớp riêng `.eh` (ngoài khối thanh menu),
tương phản đạt chuẩn, chuyển động đúng thông số, tôn trọng `prefers-reduced-motion`. Kiểm bằng cách đọc file thật."""
import ast
import re
from pathlib import Path

from odoo.tests import TransactionCase, tagged

ROOT = Path(__file__).resolve().parent.parent
THEME = ROOT / 'static' / 'src' / 'css' / 'edu_hr_theme.css'
NAV_BEGIN, NAV_END = '/* NAVBAR:BEGIN */', '/* NAVBAR:END */'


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
        for needle in ('#451d3f', '#ff4f00', '#5a2a53', '3px', '.o_main_navbar'):
            self.assertIn(needle, block)

    def test_every_rule_outside_the_navbar_block_is_scoped_to_eh(self):
        before = self.css[:self.css.index(NAV_BEGIN)]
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
        eh_part = strip_comments(self.css[:self.css.index(NAV_BEGIN)]).replace(self.reduced_motion_block(), '')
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
