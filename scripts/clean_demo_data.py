"""Dọn dữ liệu minh họa của edu_hr (đợt 2.21, runbook doc 25 bước 7) trên `odoo_education` hoặc DB thử `edu_hr_test*`.

CHẠY TRONG `odoo-bin shell`, không chạy trực tiếp bằng python. Gọi qua `cmd /c` để PowerShell 5.1 không làm hỏng tiếng Việt
khi chuyển nội dung tệp vào stdin (lệnh đầy đủ ở doc 25). Ví dụ trên DB thử (một dòng):

  cmd /c "set EDU_CLEAN_MODE=dry-run&& "<python.exe>" -X utf8 "<server>\\odoo-bin" shell -c "<server>\\odoo.conf"
         --addons-path=<addons> -d <DB> --logfile=<tệp log tạm> < scripts\\clean_demo_data.py"

Tham số (biến môi trường):
  EDU_CLEAN_MODE            dry-run (mặc định): làm đủ mọi bước trong một savepoint, in số đếm, tự kiểm, rồi HOÀN TÁC.
                            execute: như trên nhưng giữ thay đổi và commit.
  EDU_CLEAN_KEEP            mã nhân sự được giữ (mặc định 0007).
  EDU_CLEAN_CONFIRM         bắt buộc bằng đúng tên DB khi execute.
  EDU_CLEAN_RESEARCH_FORCE  1 = được xóa bản ghi NCKH đã duyệt hoặc thuộc năm học đã khóa. Mặc định không: gặp loại này thì
                            dừng trước khi xóa bất cứ gì (Thiện chốt G7: chỉ bật khi chạy thử cho thấy có, và báo trước).
  EDU_CLEAN_DEBUG           1 = in thêm nội dung lỗi (có thể chứa tên/mã); mặc định chỉ in loại lỗi.

Chốt an toàn: chỉ nhận DB `odoo_education` hoặc tên bắt đầu `edu_hr_test`; phải có đúng 1 hồ sơ mã EDU_CLEAN_KEEP; chỉ in SỐ ĐẾM
(không in tên, email, mã). Mã thoát: 0 đạt; 2 sai tham số/chốt an toàn; 3 tự kiểm sau dọn không đạt (đã hoàn tác);
4 có NCKH bị khóa mà không bật FORCE (chưa xóa gì); 5 lỗi khi dọn (đã hoàn tác).

Giữ lại: hồ sơ mã EDU_CLEAN_KEEP (cùng `hr.version` và các quá trình khác của hồ sơ đó, G6b), hồ sơ KHÔNG có mã nhân sự (G6a), mọi
danh mục (đơn vị, chức vụ, VTVL, bậc, tỷ lệ bậc, biên chế, năm học, nhóm/loại hoạt động NCKH, bộ tiêu chí, kỳ KPI, ánh xạ
OpenEduCat), tài khoản hệ thống/quản trị và tài khoản của hồ sơ được giữ. `op.faculty` của hồ sơ bị xóa còn nguyên, chỉ trống liên kết
nhân sự (G6c); liên hệ mà `op.*` đang dùng (xóa liên hệ sẽ kéo theo xóa giảng viên OpenEduCat) không bị xóa.
Xóa: KPI (phiếu, dòng, giờ NCKH chụp) -> NCKH (người tham gia, bản ghi, tổng hợp) -> vai -> quyền phạm vi -> Bổ nhiệm -> điều chuyển
-> nghỉ việc -> kiêm nhiệm -> quá trình/xếp bậc/nhật ký trạng thái của hồ sơ bị xóa -> hồ sơ -> tài khoản (không xóa được thì lưu trữ
và đổi login, G6e) -> liên hệ (không xóa được thì lưu trữ, G6d) -> gỡ chức vụ trên hồ sơ được giữ -> nhật ký kiểm toán (ghi 1 dòng
mốc). KPI đứng TRƯỚC NCKH vì giờ NCKH chụp vào phiếu KPI giữ khóa ngoại `restrict` tới người tham gia.
"""
import os
import sys
import traceback

ALLOWED_DB = 'odoo_education'
TEST_PREFIX = 'edu_hr_test'
KEEP_DEFAULT = '0007'
MILESTONE = 'Dọn dữ liệu minh họa'
EXIT_OK, EXIT_ARGS, EXIT_CHECK, EXIT_RESEARCH, EXIT_ERROR = 0, 2, 3, 4, 5

# Bảng nghiệp vụ phải RỖNG sau dọn (mô hình nào chưa cài thì bỏ qua).
BUSINESS = [
    ('edu.hr.kpi.line.research', 'KPI - giờ NCKH đã chụp'),
    ('edu.hr.kpi.sheet.line', 'KPI - dòng phiếu'),
    ('edu.hr.kpi.sheet', 'KPI - phiếu'),
    ('edu.hr.research.participant', 'NCKH - người tham gia'),
    ('edu.hr.research.record', 'NCKH - bản ghi'),
    ('edu.hr.research.summary', 'NCKH - dòng tổng hợp'),
    ('edu.hr.role.assignment', 'Vai trò nhân sự'),
    ('edu.hr.scope.grant', 'Quyền theo phạm vi'),
    ('edu.hr.appointment', 'Bổ nhiệm'),
    ('edu.hr.transfer', 'Điều chuyển'),
    ('edu.hr.departure', 'Quyết định nghỉ việc'),
    ('edu.hr.concurrent.post', 'Kiêm nhiệm'),
]
# Quá trình theo hồ sơ: chỉ xóa dòng của hồ sơ bị xóa (dòng của hồ sơ được giữ ở lại, G6b).
PROCESS = [
    ('edu.hr.salary.history', 'Diễn biến lương'),
    ('edu.hr.personal.history', 'Lịch sử bản thân'),
    ('edu.hr.work.history', 'Quá trình công tác trước'),
    ('edu.hr.training', 'Đào tạo'),
    ('edu.hr.refresher', 'Bồi dưỡng'),
    ('edu.hr.reward', 'Khen thưởng'),
    ('edu.hr.discipline', 'Kỷ luật'),
    ('edu.hr.grade.decision', 'Xếp bậc'),
    ('edu.hr.status.log', 'Nhật ký trạng thái'),
]
# Danh mục và cấu hình phải GIỮ NGUYÊN số bản ghi (kể cả bản lưu trữ).
KEPT = [
    'res.company', 'hr.department', 'hr.job', 'edu.hr.unit.type', 'edu.hr.display.group', 'edu.hr.position', 'edu.hr.vtvl',
    'edu.hr.grade', 'edu.hr.grade.quota', 'edu.hr.vtvl.headcount', 'edu.hr.quota.import.history', 'edu.hr.ethnicity',
    'edu.hr.religion', 'edu.hr.degree', 'edu.hr.academic.rank', 'edu.hr.lecturer.type', 'edu.hr.academic.year',
    'edu.hr.academic.year.log', 'edu.hr.research.group', 'edu.hr.research.activity', 'edu.hr.kpi.template',
    'edu.hr.kpi.criterion', 'edu.hr.kpi.rating', 'edu.hr.kpi.period', 'edu.hr.dept.map', 'op.faculty',
]


class _Rollback(Exception):
    """Hoàn tác savepoint: chạy thử, hoặc tự kiểm không đạt."""


class Cleaner:

    def __init__(self, env, keep_code, force_research, debug, out):
        self.env = env(su=True)
        self.keep_code = keep_code
        self.force_research = force_research
        self.debug = debug
        self.out = out
        self.counts = []                     # (mã bước, nhãn, số)
        self.deleted = {}                    # mô hình -> id đã xóa (để kiểm tin nhắn/tệp mồ côi)
        self.failures = []
        self.archived_users = env['res.users']

    # ------------------------------------------------------------------ tiện ích
    def has(self, model):
        return model in self.env.registry

    def model(self, name):
        return self.env[name].with_context(active_test=False)

    def count_all(self, name):
        return self.model(name).search_count([]) if self.has(name) else None

    def note(self, code, label, number):
        self.counts.append((code, label, number))
        self.out('[%s] %s: %s' % (code, label, number))

    def remove(self, records, code, label, **context):
        """Xóa qua ORM (tin nhắn, người theo dõi, tệp đi kèm bị xóa theo) và ghi nhận id để tự kiểm."""
        records = records.with_context(**context) if context else records
        ids = records.ids
        if ids:
            self.deleted.setdefault(records._name, set()).update(ids)
            records.unlink()
        self.note(code, label, len(ids))
        return len(ids)

    # ------------------------------------------------------------------ chốt trước khi dọn
    def keep_employee(self):
        return self.model('hr.employee').search([('staff_code', '=', self.keep_code)])

    def blocked_research(self):
        """(bản ghi NCKH đã duyệt hoặc thuộc năm đã khóa, dòng tổng hợp thuộc năm đã khóa)."""
        if not self.has('edu.hr.research.record'):
            return (), ()
        records = self.model('edu.hr.research.record').search(
            ['|', ('state', '=', 'approved'), ('year_id.state', '=', 'locked')])
        summaries = self.model('edu.hr.research.summary').search([('year_id.state', '=', 'locked')])
        return records, summaries

    def snapshot(self):
        kept = {name: self.count_all(name) for name in KEPT if self.has(name)}
        kept['hr.employee (không mã)'] = self.model('hr.employee').search_count([('staff_code', '=', False)])
        kept['ir.cron (đang bật)'] = self.env['ir.cron'].search_count([('active', '=', True)])
        return kept

    # ------------------------------------------------------------------ các bước
    def run(self):
        env = self.env
        keep = self.keep_employee()
        doomed = self.model('hr.employee').search([('staff_code', '!=', False), ('id', 'not in', keep.ids)])
        before = self.snapshot()
        env.cr.execute('SELECT coalesce(max(id), 0) FROM mail_mail')
        self.mail_max = env.cr.fetchone()[0]

        # B01 KPI (trước NCKH: giờ NCKH chụp vào phiếu giữ khóa ngoại restrict tới người tham gia)
        if self.has('edu.hr.kpi.sheet'):
            self.remove(self.model('edu.hr.kpi.line.research').search([]), 'B01a', 'KPI - giờ NCKH đã chụp')
            self.remove(self.model('edu.hr.kpi.sheet.line').search([]), 'B01b', 'KPI - dòng phiếu', _force_unlink=True)
            self.remove(self.model('edu.hr.kpi.sheet').search([]), 'B01c', 'KPI - phiếu', _force_unlink=True)

        # B02 NCKH
        if self.has('edu.hr.research.record'):
            self.clean_research()

        # B03 Vai (chỉ superuser xóa được; env của script là superuser)
        if self.has('edu.hr.role.assignment'):
            self.remove(self.model('edu.hr.role.assignment').search([]), 'B03', 'Vai trò nhân sự')
        # B04 Quyền phạm vi (tự gỡ nhóm menu của tài khoản)
        self.remove(self.model('edu.hr.scope.grant').search([]), 'B04', 'Quyền theo phạm vi')

        from odoo.addons.edu_hr.models.process import system_operation
        with system_operation(env):
            # B05 Bổ nhiệm (cả dòng sinh từ vai, chỉ mã máy chủ xóa được)
            self.remove(self.model('edu.hr.appointment').search([]), 'B05', 'Bổ nhiệm')
            # B06 Điều chuyển (cả quyết định đã áp dụng: bỏ qua chặn xóa bằng _force_unlink)
            self.remove(self.model('edu.hr.transfer').search([]), 'B06', 'Điều chuyển', _force_unlink=True)
            # B07 Nghỉ việc (trước tài khoản: confirmed_by là khóa ngoại restrict)
            self.remove(self.model('edu.hr.departure').search([]), 'B07', 'Quyết định nghỉ việc', _force_unlink=True)
            # B08 Kiêm nhiệm (dòng đang chạy được thu hồi vai Chuyên viên theo Q2 trước khi xóa)
            self.remove(self.model('edu.hr.concurrent.post').search([]), 'B08', 'Kiêm nhiệm')
            # B09 Quá trình của hồ sơ bị xóa
            for name, label in PROCESS:
                if self.has(name):
                    self.remove(self.model(name).search([('employee_id', 'in', doomed.ids)]), 'B09', label,
                                _force_unlink=True)
            self.sweep_other_rows(doomed)

            # B10 Hồ sơ
            users = doomed.user_id
            partners = doomed.work_contact_id
            faculty = self.model('op.faculty').search_count([('emp_id', 'in', doomed.ids)]) if self.has('op.faculty') else 0
            self.remove(doomed, 'B10', 'Hồ sơ nhân sự có mã (trừ hồ sơ được giữ)', _force_unlink=True)
            self.note('B10b', 'Giảng viên OpenEduCat để trống liên kết nhân sự', faculty)

            # B11 Tài khoản, B12 Liên hệ
            removed_users = self.clean_users(users, keep)
            self.clean_partners(partners | removed_users, keep)
            # Chỉ báo: tài khoản nội bộ không gắn hồ sơ nào thì không phải "của hồ sơ bị xóa", script không đụng tới.
            loose = (self.model('res.users').search([('share', '=', False), ('active', '=', True)])
                     - self.protected_users(keep)).filtered(lambda user: not user.employee_ids)
            self.note('B11c', 'Tài khoản nội bộ không gắn hồ sơ nào (giữ nguyên, kiểm tay nếu là tài khoản mẫu)', len(loose))

            # B13 Hồ sơ được giữ: gỡ chức vụ nếu không còn vai (vai đã xóa hết)
            cleared = 0
            if 'position_id' in keep._fields and keep.position_id:
                vals = {'position_id': False}
                if 'position_title' in keep._fields:
                    vals['position_title'] = False
                keep.write(vals)
                cleared = 1
            self.note('B13', 'Hồ sơ được giữ: gỡ chức vụ không còn vai', cleared)

        # B14 Nhật ký kiểm toán: xóa hết, ghi 1 dòng mốc (chỉ số đếm)
        self.remove(self.model('edu.hr.audit.log').search([]), 'B14', 'Nhật ký kiểm toán')
        from odoo.addons.edu_hr.dates import bangkok_today
        today = bangkok_today(env)                 # giờ Bangkok như mọi chỗ khác của edu_hr, không theo múi giờ tiến trình
        summary = '; '.join('%s %s' % (code, number) for code, _label, number in self.counts if number)
        env['edu.hr.audit.log'].create({
            'action': 'write', 'source': 'cleanup', 'field_name': 'cleanup', 'field_label': MILESTONE,
            'old_value': False, 'new_value': '%s ngày %s. Số bản ghi đã xóa theo bước: %s.' % (
                MILESTONE, today.strftime('%d/%m/%Y'), summary or 'không có'),
            'effective_date': today, 'user_id': env.uid,
        })

        # B15 Tự kiểm
        self.check(keep, before)

    def clean_research(self):
        from odoo.addons.edu_hr_research.models.research_gate import research_operation
        from odoo.addons.edu_hr_research.models.research_participant import EduHrResearchParticipant
        from odoo.addons.edu_hr_research.models.research_record import EduHrResearchRecord
        blocked, _summaries = self.blocked_research()
        Record, Participant = self.model('edu.hr.research.record'), self.model('edu.hr.research.participant')
        with research_operation(self.env):
            # Người tham gia chỉ xóa được qua ORM khi bản ghi còn Nháp/Trả lại và năm chưa khóa (research_participant.unlink).
            # Còn lại (đã gửi duyệt, đã duyệt, năm khóa) xóa bằng unlink gốc: bản ghi "đã gửi" xóa được qua ORM nên không cần
            # FORCE; chỉ bản ghi đã duyệt/năm khóa mới bị chặn ở chốt trước (blocked).
            open_parts = Participant.search([('record_id.state', 'in', ('draft', 'returned')),
                                             ('record_id.year_id.state', '!=', 'locked')])
            other_parts = Participant.search([('id', 'not in', open_parts.ids)])
            self.remove(open_parts, 'B02a', 'NCKH - người tham gia')
            if other_parts:
                self.deleted.setdefault(other_parts._name, set()).update(other_parts.ids)
                super(EduHrResearchParticipant, other_parts).unlink()
            self.note('B02d', 'NCKH - người tham gia của bản ghi đã gửi/đã duyệt/năm khóa', len(other_parts))
            self.remove(Record.search([('id', 'not in', blocked.ids)]), 'B02b', 'NCKH - bản ghi')
            if blocked:
                self.deleted.setdefault(blocked._name, set()).update(blocked.ids)
                super(EduHrResearchRecord, blocked).unlink()
            self.note('B02e', 'NCKH - bản ghi đã duyệt/năm khóa (FORCE)', len(blocked))
            self.remove(self.model('edu.hr.research.summary').search([]), 'B02c', 'NCKH - dòng tổng hợp',
                        _force_unlink=True)

    def sweep_other_rows(self, doomed):
        """Mô hình edu.hr.* khác (cài sau này) có nhân sự bị xóa: xóa qua ORM, không để khóa ngoại làm thay."""
        handled = {name for name, _label in BUSINESS + PROCESS} | {'edu.hr.audit.log'}
        total = 0
        for name in sorted(self.env.registry):
            if not name.startswith('edu.hr.') or name in handled:
                continue
            Model = self.env[name]
            if Model._abstract or Model._transient or not Model._auto:
                continue
            field = Model._fields.get('employee_id')
            if not field or field.type != 'many2one' or field.comodel_name != 'hr.employee' or not field.store:
                continue
            total += self.remove(self.model(name).search([('employee_id', 'in', doomed.ids)]), 'B09x', name,
                                 _force_unlink=True)
        self.note('B09z', 'Dòng của hồ sơ bị xóa ở mô hình edu.hr.* khác', total)

    def protected_users(self, keep):
        env = self.env
        Users = self.model('res.users')
        data = env['ir.model.data'].search([('model', '=', 'res.users')])
        ids = set(data.mapped('res_id')) | {env.uid, env.ref('base.user_root').id, env.ref('base.user_admin').id}
        ids |= set(keep.user_id.ids)
        template = env['ir.config_parameter'].get_param('base.template_portal_user_id')
        if template and template.isdigit():
            ids.add(int(template))
        admins = Users.search([]).filtered(lambda user: user._is_admin() or user._is_system())
        return Users.browse(ids) | admins

    def clean_users(self, users, keep):
        """Xóa tài khoản của hồ sơ bị xóa (trừ tài khoản được bảo vệ); trả về liên hệ của chúng để bước sau dọn."""
        users = users.with_context(active_test=False).exists() - self.protected_users(keep)
        partners = users.partner_id
        deleted, archived = self.env['res.users'], self.env['res.users']
        for user in users.with_context(active_test=True):
            try:
                with self.env.cr.savepoint():
                    user.unlink()
                deleted |= user
            except Exception:  # noqa: BLE001 - còn khóa ngoại: lưu trữ và đổi login (G6e)
                user.write({'active': False})
                # Đổi login bằng SQL: ghi `login`/`email` qua ORM làm Odoo tạo thư "Security Update" gửi cho người dùng
                # (mail/models/res_users.py, không có khóa ngữ cảnh để tắt) - script không được tạo thư nào.
                self.env.cr.execute('UPDATE res_users SET login = %s WHERE id = %s',
                                    ('xoa-%d@invalid.invalid' % user.id, user.id))
                user.invalidate_recordset(['login'])
                archived |= user
        if deleted:
            self.deleted.setdefault('res.users', set()).update(deleted.ids)
        self.archived_users = archived
        self.note('B11a', 'Tài khoản đã xóa', len(deleted))
        self.note('B11b', 'Tài khoản không xóa được: lưu trữ + đổi login', len(archived))
        return partners

    def clean_partners(self, partners, keep):
        env = self.env
        Users = self.model('res.users')
        protected = env['res.company'].search([]).partner_id | (Users.search([]) - self.archived_users).partner_id
        protected |= self.model('hr.employee').search([]).work_contact_id
        protected |= self.op_cascade_partners(partners)
        candidates = partners.exists().with_context(active_test=False) - protected
        deleted, archived = env['res.partner'], env['res.partner']
        # Ngữ cảnh chuẩn: với active_test=False, kiểm tra của Odoo coi tài khoản đã lưu trữ là "đang hoạt động".
        for partner in candidates.with_context(active_test=True):
            try:
                with env.cr.savepoint():
                    partner.unlink()
                deleted |= partner
            except Exception:  # noqa: BLE001 - còn khóa ngoại: lưu trữ (G6d)
                partner.write({'active': False})
                archived |= partner
        if deleted:
            self.deleted.setdefault('res.partner', set()).update(deleted.ids)
        self.note('B12a', 'Liên hệ đã xóa', len(deleted))
        self.note('B12b', 'Liên hệ không xóa được: lưu trữ', len(archived))
        self.note('B12c', 'Liên hệ giữ lại vì OpenEduCat đang dùng', len(partners & self.op_cascade_partners(partners)))

    def op_cascade_partners(self, partners):
        """Liên hệ mà mô hình op.* trỏ tới bằng khóa ngoại ON DELETE CASCADE: xóa liên hệ sẽ xóa luôn bản ghi OpenEduCat."""
        found = self.env['res.partner']
        if not partners:
            return found
        for name in self.env.registry:
            if not name.startswith('op.'):
                continue
            Model = self.env[name]
            if Model._abstract or Model._transient or not Model._auto:
                continue
            for field in Model._fields.values():
                if (field.type == 'many2one' and field.comodel_name == 'res.partner' and field.store
                        and field.ondelete == 'cascade'):
                    found |= self.model(name).search([(field.name, 'in', partners.ids)]).mapped(field.name)
        return found

    # ------------------------------------------------------------------ tự kiểm
    def check(self, keep, before):
        env = self.env
        env.flush_all()
        problems = self.failures
        for name, label in BUSINESS:
            if self.has(name):
                left = self.count_all(name)
                if left:
                    problems.append('[C1] %s còn %s dòng' % (label, left))
        coded = self.model('hr.employee').search([('staff_code', '!=', False)])
        if coded != keep:
            problems.append('[C2] còn %s hồ sơ có mã (mong đợi đúng 1 hồ sơ được giữ)' % len(coded))
        env.cr.execute('SELECT count(*) FROM hr_version WHERE employee_id IS NULL')
        orphan_versions = env.cr.fetchone()[0]
        if orphan_versions:
            problems.append('[C3] %s hr_version mồ côi' % orphan_versions)
        after = self.snapshot()
        for key, value in before.items():
            if after.get(key) != value:
                problems.append('[C4] %s: trước %s, sau %s' % (key, value, after.get(key)))
        if not env.ref('base.user_admin').active:
            problems.append('[C5] tài khoản Admin không còn hoạt động')
        if self.count_all('edu.hr.audit.log') != 1:
            problems.append('[C8] nhật ký kiểm toán còn %s dòng (mong đợi 1 dòng mốc)' % self.count_all('edu.hr.audit.log'))
        orphans = 0
        for name, ids in self.deleted.items():
            ids = tuple(ids)
            for table, column in (('mail_message', 'model'), ('ir_attachment', 'res_model'), ('mail_followers', 'res_model'),
                                  ('mail_activity', 'res_model')):
                env.cr.execute('SELECT count(*) FROM %s WHERE %s = %%s AND res_id IN %%s' % (table, column), (name, ids))
                orphans += env.cr.fetchone()[0]
        if orphans:
            problems.append('[C7] %s tin nhắn/tệp/người theo dõi/hoạt động của bản ghi đã xóa còn lại' % orphans)
        env.cr.execute('SELECT count(*) FROM mail_mail WHERE id > %s', (self.mail_max,))
        new_mails = env.cr.fetchone()[0]
        if new_mails:
            problems.append('[C9] script đã tạo %s thư trong hàng đợi gửi (không được gửi thư)' % new_mails)
        for item in problems:
            self.out('KHÔNG ĐẠT ' + item)
        self.out('[B15] Tự kiểm sau dọn: %s' % ('ĐẠT' if not problems else 'KHÔNG ĐẠT (%s mục)' % len(problems)))


def check_db_name(name):
    return name == ALLOWED_DB or name.startswith(TEST_PREFIX)


def main(env, mode=None, keep=None, confirm=None, force=None, debug=None, commit=True, out=print):
    """Chạy dọn; trả mã thoát. Tham số trống thì đọc biến môi trường (dùng khi chạy trong odoo-bin shell)."""
    mode = (mode if mode is not None else os.environ.get('EDU_CLEAN_MODE', 'dry-run')).strip().lower()
    keep = (keep if keep is not None else os.environ.get('EDU_CLEAN_KEEP', KEEP_DEFAULT)).strip()
    confirm = (confirm if confirm is not None else os.environ.get('EDU_CLEAN_CONFIRM', '')).strip()
    force = force if force is not None else os.environ.get('EDU_CLEAN_RESEARCH_FORCE', '') == '1'
    debug = debug if debug is not None else os.environ.get('EDU_CLEAN_DEBUG', '') == '1'
    dbname = env.cr.dbname
    out('Dọn dữ liệu minh họa: DB %s, chế độ %s.' % (dbname, mode))
    if not check_db_name(dbname):
        out('TỪ CHỐI: chỉ chạy trên %s hoặc DB thử %s*.' % (ALLOWED_DB, TEST_PREFIX))
        return EXIT_ARGS
    if mode not in ('dry-run', 'execute'):
        out('TỪ CHỐI: EDU_CLEAN_MODE phải là dry-run hoặc execute.')
        return EXIT_ARGS
    if mode == 'execute' and confirm != dbname:
        out('TỪ CHỐI: chạy thật phải đặt EDU_CLEAN_CONFIRM đúng bằng tên DB.')
        return EXIT_ARGS
    if not keep:
        out('TỪ CHỐI: EDU_CLEAN_KEEP trống.')
        return EXIT_ARGS
    cleaner = Cleaner(env, keep, force, debug, out)
    found = len(cleaner.keep_employee())
    if found != 1:
        out('TỪ CHỐI: phải có đúng 1 hồ sơ mã EDU_CLEAN_KEEP (thấy %s).' % found)
        return EXIT_ARGS
    records, summaries = cleaner.blocked_research()
    out('[P1] NCKH đã duyệt hoặc thuộc năm đã khóa: %s bản ghi, %s dòng tổng hợp năm khóa.' % (len(records), len(summaries)))
    if (records or summaries) and not force:
        out('DỪNG: có NCKH bị khóa. Báo chủ dự án; chỉ chạy lại với EDU_CLEAN_RESEARCH_FORCE=1 khi được đồng ý. Chưa xóa gì.')
        return EXIT_RESEARCH
    try:
        with env.cr.savepoint():
            cleaner.run()
            if cleaner.failures or mode == 'dry-run':
                raise _Rollback
    except _Rollback:
        env.invalidate_all()
        if cleaner.failures:
            out('ĐÃ HOÀN TÁC: tự kiểm không đạt.')
            return EXIT_CHECK
        out('CHẠY THỬ: đã hoàn tác mọi thay đổi. Số ở trên là số sẽ xóa khi chạy thật.')
        return EXIT_OK
    except Exception as exc:  # noqa: BLE001 - mọi lỗi: hoàn tác, báo bước và loại lỗi
        env.invalidate_all()
        step = cleaner.counts[-1][0] if cleaner.counts else 'P1'
        out('LỖI sau bước %s: %s%s. ĐÃ HOÀN TÁC.' % (step, type(exc).__name__, (': %s' % exc) if debug else ''))
        if debug:
            out(traceback.format_exc())
        return EXIT_ERROR
    if commit:
        env.cr.commit()
    out('ĐÃ DỌN XONG và lưu (commit).')
    return EXIT_OK


if __name__ == '__main__' and 'env' in globals():
    sys.exit(main(env))  # noqa: F821 - `env` do odoo-bin shell cấp
