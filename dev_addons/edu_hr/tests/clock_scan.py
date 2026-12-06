"""Bộ quét AST tìm mọi cách đọc đồng hồ thật trong mã Python (dùng bởi test_clock_scan.py; không phải test)."""
import ast
import re

# Đuôi của chuỗi thuộc tính (hai thành phần cuối) cho biết cách đọc ngày/giờ hiện tại.
DAY_TAILS = {
    ('Date', 'today'), ('Date', 'context_today'), ('date', 'today'),
    ('datetime', 'now'), ('datetime', 'today'), ('datetime', 'utcnow'),
    ('time', 'time'), ('time', 'localtime'), ('time', 'gmtime'), ('time', 'strftime'),
    ('time', 'ctime'), ('time', 'asctime'),
}
# Dấu thời gian của Odoo: được dùng trong mã sản phẩm (ghi vết), không được dùng trong test.
TIMESTAMP_TAILS = {('Datetime', 'now'), ('Datetime', 'today')}
TIME_IMPORTS = {'time', 'localtime', 'gmtime', 'strftime', 'ctime', 'asctime'}
SQL_CLOCK = re.compile(
    r'\b(CURRENT_DATE|CURRENT_TIMESTAMP|CURRENT_TIME|LOCALTIMESTAMP|LOCALTIME|'
    r'NOW\s*\(\s*\)|CLOCK_TIMESTAMP\s*\(\s*\)|STATEMENT_TIMESTAMP\s*\(\s*\)|TRANSACTION_TIMESTAMP\s*\(\s*\))',
    re.IGNORECASE)


def _chain(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return list(reversed(parts))


def _docstring_ids(tree):
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                ids.add(id(body[0].value))
    return ids


def scan_source(source, include_timestamps=False):
    """Trả về danh sách (mã hiệu, số dòng). Mã hiệu: 'Date.today', 'time.time', 'sql:NOW()', 'from time import time'..."""
    tree = ast.parse(source)
    tails = DAY_TAILS | (TIMESTAMP_TAILS if include_timestamps else set())
    docstrings = _docstring_ids(tree)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            parts = _chain(node)
            if len(parts) >= 2 and tuple(parts[-2:]) in tails:
                found.append(('.'.join(parts[-2:]), node.lineno))
        elif isinstance(node, ast.ImportFrom) and node.module == 'time':
            found.extend(('from time import %s' % alias.name, node.lineno)
                         for alias in node.names if alias.name in TIME_IMPORTS)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
            for match in SQL_CLOCK.finditer(node.value):
                found.append(('sql:' + re.sub(r'\s+', '', match.group(1)).upper(), node.lineno))
    return sorted(set(found))
