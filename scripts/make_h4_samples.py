"""Tạo tệp mẫu THẬT (Đợt H4) cho kiểm tải lên/tải xuống: .pdf .jpg .png .doc .docx .xls .xlsx, nội dung tiếng Việt giả.

Chạy một lần bằng Python của Odoo (có pywin32, reportlab, Pillow) trên máy có Microsoft Office:
  & "C:\\Program Files\\Odoo 19.0.20261102\\python\\python.exe" -X utf8 scripts\\make_h4_samples.py
Kết quả nằm ở dev_addons\\edu_hr\\static\\tests\\samples\\ (nhỏ, vài chục KB; KHÔNG chứa dữ liệu thật).
.doc/.docx/.xls/.xlsx do Word/Excel thật ghi ra (không tự dựng cấu trúc), để kiểm nhận dạng theo NỘI DUNG của máy chủ.
"""
import os

import pythoncom
import win32com.client
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'dev_addons', 'edu_hr', 'static', 'tests', 'samples')
OUT = os.path.abspath(OUT)
FONT = r'C:\Windows\Fonts\arial.ttf'
LINES = [
    'QUYẾT ĐỊNH MẪU (dữ liệu giả để kiểm thử)',
    'Số: 123/QĐ-MAU',
    'Về việc khen thưởng cá nhân Nguyễn Thị Hương Ơ',
    'Hiệu trưởng trường Đại học Mẫu quyết định: Đặng Văn Đức, Thừa Thiên Huế.',
]
os.makedirs(OUT, exist_ok=True)


def path(name):
    target = os.path.join(OUT, name)
    if os.path.exists(target):
        os.remove(target)
    return target


def make_pdf():
    pdfmetrics.registerFont(TTFont('Arial', FONT))
    pdf = canvas.Canvas(path('quyet-dinh-mau.pdf'), pagesize=A4)
    pdf.setFont('Arial', 14)
    y = 780
    for line in LINES:
        pdf.drawString(60, y, line)
        y -= 28
    pdf.save()


def make_images():
    for name, fmt in (('anh-mau.png', 'PNG'), ('anh-mau.jpg', 'JPEG')):
        image = Image.new('RGB', (640, 240), (255, 244, 239))
        draw = ImageDraw.Draw(image)
        font = ImageFont.truetype(FONT, 22)
        for index, line in enumerate(LINES):
            draw.text((20, 20 + index * 40), line, fill=(69, 29, 63), font=font)
        image.save(path(name), fmt)


def make_word():
    word = win32com.client.DispatchEx('Word.Application')
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        document = word.Documents.Add()
        document.Content.Text = '\r'.join(LINES)
        document.SaveAs2(path('van-ban-mau.docx'), FileFormat=12)      # wdFormatXMLDocument
        document.SaveAs2(path('van-ban-mau.doc'), FileFormat=0)        # wdFormatDocument (Word 97-2003)
        document.Close(False)
    finally:
        word.Quit()


def make_excel():
    excel = win32com.client.DispatchEx('Excel.Application')
    excel.Visible = False
    excel.DisplayAlerts = False
    try:
        book = excel.Workbooks.Add()
        sheet = book.Worksheets(1)
        sheet.Name = 'Danh sách'
        for index, line in enumerate(LINES, start=1):
            sheet.Cells(index, 1).Value = line
            sheet.Cells(index, 2).Value = index * 1000
        book.SaveAs(path('bang-mau.xlsx'), FileFormat=51)                # xlOpenXMLWorkbook
        book.SaveAs(path('bang-mau.xls'), FileFormat=56)                 # xlExcel8 (Excel 97-2003)
        book.Close(False)
    finally:
        excel.Quit()


if __name__ == '__main__':
    pythoncom.CoInitialize()
    make_pdf()
    make_images()
    make_word()
    make_excel()
    for name in sorted(os.listdir(OUT)):
        print('%-22s %6d byte' % (name, os.path.getsize(os.path.join(OUT, name))))
