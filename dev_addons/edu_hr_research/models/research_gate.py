"""Cổng thao tác NCKH: chỉ mã máy chủ đã tự kiểm quyền mới mở được (không có đường nào từ máy khách).

Dùng ContextVar gắn với cursor (giống `edu_hr.models.process.system_operation`), không dùng context ORM vì context do
máy khách gửi lên được. Mô hình bản ghi chặn mọi ghi trực tiếp của người không phải Admin kiêm Phụ trách; dịch vụ RPC
(`edu.hr.research.service`) tự kiểm quyền theo vai rồi mới mở cổng này để ghi bằng sudo.
"""
from contextlib import contextmanager
from contextvars import ContextVar

_OPERATION = ContextVar('edu_hr_research_operation', default=None)
_STATE_WRITE = ContextVar('edu_hr_research_state_write', default=None)


@contextmanager
def research_operation(env, adjust=False):
    """Mở cổng ghi. `adjust=True` chỉ khi người gọi đã được xác nhận là người duyệt/Admin (được điều chỉnh giờ)."""
    token = _OPERATION.set((env.cr, bool(adjust)))
    try:
        yield
    finally:
        _OPERATION.reset(token)


def in_research_operation(env):
    state = _OPERATION.get()
    return bool(state) and state[0] is env.cr


def may_adjust_hours(env):
    state = _OPERATION.get()
    return bool(state) and state[0] is env.cr and state[1]


@contextmanager
def state_write(env):
    """Chỉ các hàm chuyển trạng thái được ghi `state`, lý do trả lại, người duyệt."""
    token = _STATE_WRITE.set(env.cr)
    try:
        yield
    finally:
        _STATE_WRITE.reset(token)


def in_state_write(env):
    return _STATE_WRITE.get() is env.cr
