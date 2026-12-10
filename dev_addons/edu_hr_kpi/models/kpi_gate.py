"""Cổng thao tác KPI: chỉ mã máy chủ đã tự kiểm quyền (dịch vụ RPC, nút của Admin) mới mở được.

Dùng ContextVar gắn với cursor (giống `edu_hr_research.models.research_gate`), không dùng context ORM vì context do
máy khách gửi lên được.
* `kpi_operation`: bỏ bước "ai được ghi" (dịch vụ đã kiểm vai). Các quy tắc "khi nào được ghi" (trạng thái phiếu, kỳ
  đã khóa, trường chụp sẵn) vẫn áp dụng cho mọi người.
* `state_write`: chỉ các hàm chuyển trạng thái được đổi `state` và các trường kèm theo.
"""
from contextlib import contextmanager
from contextvars import ContextVar

_OPERATION = ContextVar('edu_hr_kpi_operation', default=None)
_STATE_WRITE = ContextVar('edu_hr_kpi_state_write', default=None)


@contextmanager
def kpi_operation(env):
    token = _OPERATION.set(env.cr)
    try:
        yield
    finally:
        _OPERATION.reset(token)


def in_kpi_operation(env):
    return _OPERATION.get() is env.cr


@contextmanager
def state_write(env):
    token = _STATE_WRITE.set(env.cr)
    try:
        yield
    finally:
        _STATE_WRITE.reset(token)


def in_state_write(env):
    return _STATE_WRITE.get() is env.cr
