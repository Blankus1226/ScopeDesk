"""Offline reports from a pair of F7 records. No instrument or model access."""
import csv
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
import math
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from PIL import Image
from lab import FIELDS

HEAD = ('测量项', '单位', '基准值', '当前值', '差值', '相对误差')
NOTE = '差值 = 当前值 − 基准值。相对误差以基准读数为参考，取差值与基准值之比的绝对值。'
LIMIT = '缺少读数或基准为零时，对应误差留空。运行中原屏与测量可能来自不同帧。'


@dataclass(frozen=True)
class Record:
    stamp: str
    channel: str
    values: tuple
    setup: str
    png: bytes

    @property
    def label(self):
        return f'{self.channel}    {self.stamp.replace("T", " ")}    {self.setup}'


def read_record(folder):
    with (folder / '测量.csv').open(encoding='utf-8-sig', newline='') as f:
        row = next(csv.DictReader(f), None)
    if not row or not re.fullmatch('CH[1-4]', row.get('通道') or ''):
        raise ValueError('请选择含测量.csv 的 F7 实验记录')
    stamp = datetime.fromisoformat(row['测量时间']).isoformat(timespec='milliseconds')
    def number(key):
        value = row[key]
        if value == '':
            return None
        x = float(value)
        if not math.isfinite(x):
            raise ValueError('测量表含无效数字')
        return x
    values = tuple(number(f'{name} ({unit})') for name, unit in FIELDS.values())
    setup = (f"{number('时基 (s/格)'):g} s/格    {number('量程 (V/格)'):g} V/格    "
             + row.get('耦合', '') + '    ' + row.get('频率与周期来源', ''))
    png = (folder / '屏幕.png').read_bytes()
    with Image.open(BytesIO(png)) as im:
        if im.format != 'PNG' or im.size != (1024, 600):
            raise ValueError('原屏应为 1024 × 600 的 PNG')
        im.verify()
    return Record(stamp, row['通道'], values, setup, png)


@dataclass(frozen=True)
class Report:
    name: str
    conditions: str
    notes: str
    current: Record
    baseline: Record | None = None

    def __post_init__(self):
        if not self.name.strip() or len(self.name) > 30:
            raise ValueError('实验名称须为 1–30 字')
        if len(self.conditions) > 70 or len(self.notes) > 100:
            raise ValueError('实验条件最多 70 字，备注最多 100 字')
        if self.baseline:
            if self.current.channel != self.baseline.channel:
                raise ValueError('请选同一通道的两组记录')
            if self.current.stamp == self.baseline.stamp:
                raise ValueError('请选两组不同的记录')

    def rows(self):
        for i, (name, unit) in enumerate(FIELDS.values()):
            x = self.current.values[i]
            ref = self.baseline.values[i] if self.baseline else None
            diff = x - ref if x is not None and ref is not None else None
            error = abs(diff / ref) if diff is not None and ref else None
            yield name, unit, ref, x, diff, error

    def table(self):
        yield HEAD
        for row in self.rows():
            yield (*row[:2], *('—' if v is None else f'{v:.7g}' for v in row[2:5]),
                   '—' if row[5] is None else f'{row[5]:.2%}')

    def screens(self):
        if self.baseline:
            yield '基准', self.baseline
        yield '当前', self.current

    def details(self):
        return ('实验条件    ' + (self.conditions or '未填写'), '备注    ' + (self.notes or '未填写'))


def word(report, path):
    from docx import Document
    from docx.shared import Mm, Pt, RGBColor
    from docx.oxml.ns import qn
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.left_margin = section.right_margin = Mm(18)
    section.top_margin = section.bottom_margin = Mm(14)
    style = doc.styles['Normal']
    style.font.name = 'Calibri'
    style.element.rPr.rFonts.set(qn('w:eastAsia'), 'Microsoft YaHei')
    style.font.size = Pt(10)
    style.paragraph_format.space_after = Pt(3)
    style.paragraph_format.line_spacing = 1.05
    def heading(text):
        run = doc.add_paragraph().add_run(text)
        run.bold = True
        run.font.color.rgb = RGBColor.from_string('00695C')
        return run
    heading('ScopeDesk    /    实验报告     ·     ' + report.current.channel)
    heading(report.name).font.size = Pt(16)
    for text in report.details():
        doc.add_paragraph(text)
    table = doc.add_table(rows=0, cols=len(HEAD))
    table.style = 'Light Shading Accent 1'
    for row in report.table():
        for cell, text in zip(table.add_row().cells, row):
            cell.text = text
    for text in (NOTE, LIMIT):
        doc.add_paragraph(text).runs[0].font.size = Pt(9)
    for title, record in report.screens():
        heading(title + '    ' + record.label)
        paragraph = doc.add_paragraph()
        paragraph.alignment = 1
        paragraph.add_run().add_picture(BytesIO(record.png), width=Mm(104 if report.baseline else 162))
    doc.save(path)


def excel(report, path):
    from xlsxwriter import Workbook
    with Workbook(path, {'strings_to_formulas': False, 'strings_to_urls': False}) as book:
        sheet = book.add_worksheet('测量对比')
        sheet.hide_gridlines(2)
        sheet.set_column('A:F', 18)
        sheet.set_default_row(22)
        sheet.freeze_panes(5, 2)
        sheet.set_paper(9)
        sheet.fit_to_pages(1, 1)
        sheet.center_horizontally()
        header = book.add_format({'bg_color': '#12344A', 'font_color': 'white', 'bold': True,
                                  'valign': 'vcenter', 'align': 'center'})
        detail = book.add_format({'text_wrap': True, 'valign': 'vcenter', 'bg_color': '#E8F5F2'})
        percent = book.add_format({'num_format': '0.00%', 'font_color': '#00695C'})
        sheet.merge_range(0, 0, 0, 5, 'ScopeDesk    /    ' + report.name, header)
        for i, text in enumerate(report.details(), 1):
            sheet.set_row(i, 40)
            sheet.merge_range(i, 0, i, 5, text, detail)
        sheet.write_row(4, 0, HEAD, header)
        for i, row in enumerate(report.rows(), 5):
            sheet.write_row(i, 0, row[:4])
            n = i + 1
            sheet.write_formula(i, 4, f'=IF(COUNT(C{n}:D{n})=2,D{n}-C{n},"")', None,
                                '' if row[4] is None else row[4])
            sheet.write_formula(i, 5, f'=IF(OR(C{n}=0,COUNT(C{n}:D{n})<2),"",ABS(E{n}/C{n}))',
                                percent, '' if row[5] is None else row[5])
        for i, text in enumerate((NOTE, LIMIT), 12):
            sheet.merge_range(i, 0, i, 5, text, detail)
        for i, (title, record) in enumerate(report.screens()):
            y = 15 + i * 14
            sheet.merge_range(y, 0, y, 5, title + '    ' + record.label, header)
            sheet.insert_image(y+1, 0, title+'.png', {'image_data': BytesIO(record.png),
                               'x_scale': .58, 'y_scale': .58, 'x_offset': 68, 'y_offset': 6})


def pdf(report, path):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    font = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts' / 'msyh.ttc'
    if font.exists():
        face = 'ScopeDeskYaHei'
        if face not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(face, str(font), subfontIndex=0))
    else:
        face = 'STSong-Light'
        pdfmetrics.registerFont(UnicodeCIDFont(face))
    page = Canvas(str(path), pagesize=A4)
    page.setTitle(report.name)
    def text(x, y, value, size=10, color='#193449'):
        page.setFont(face, size)
        page.setFillColor(color)
        page.drawString(x, y, value)

    def bar(y, shade):
        page.setFillColor(shade)
        page.rect(35, y-5, 525, 20, fill=1, stroke=0)

    text(35, 800, 'ScopeDesk    /    实验报告     ·     ' + report.current.channel, 11, '#00776B')
    text(35, 771, report.name, 17)
    y = 747
    for detail in report.details():
        line = ''
        for char in detail:
            if pdfmetrics.stringWidth(line + char, face, 9) > 518:
                text(35, y, line, 9)
                y -= 13
                line = ''
            line += char
        text(35, y, line, 9)
        y -= 13
    y -= 12
    for i, cells in enumerate(report.table()):
        bar(y, '#133A4E' if not i else ('#E8F4F2' if i % 2 else '#F4F7FA'))
        for x, cell in zip((42, 114, 165, 268, 370, 474), cells):
            text(x, y, cell, 9, '#FFFFFF' if not i else '#193449')
        y -= 20
    for note in (NOTE, LIMIT):
        text(35, y, note, 9)
        y -= 14
    count = 2 if report.baseline else 1
    height = min((y-35)/count - 29, 304)
    width = height * 1024 / 600
    for title, record in report.screens():
        text(35, y-9, title + '    ' + record.label, 9, '#00776B')
        page.drawImage(ImageReader(BytesIO(record.png)), (A4[0]-width)/2, y-17-height, width, height)
        y -= height + 29
    page.save()


FORMATS = {'Word': ('docx', word), 'Excel': ('xlsx', excel), 'PDF': ('pdf', pdf)}


def export(report, folder, formats):
    if not formats:
        raise ValueError('请至少选择一种格式')
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / (datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '_' + report.current.channel)
    with TemporaryDirectory(dir=folder) as tmp:
        stage = Path(tmp) / 'report'
        stage.mkdir()
        for key in formats:
            suffix, writer = FORMATS[key]
            writer(report, stage / ('实验报告.' + suffix))
        stage.rename(dest)
    return dest
