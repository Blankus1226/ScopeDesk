import io
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree

from docx import Document
from PIL import Image
from lab import save_record, Reading
from reports import FORMATS, Report, export, read_record
from tests.test_lab import Fake


def sample(folder, index):
    device = Fake()
    device.data['FREQ'] = 1000 + index * 50
    device.data['RMS'] = None
    device.data['PER'] = 1 / device.data['FREQ']
    reading = Reading('CH1', device.data, device.st, datetime(2027, 1, 1, 9) + timedelta(minutes=index))
    image = io.BytesIO()
    Image.new('RGB', (1024, 600), ('navy', 'teal')[index]).save(image, 'PNG')
    return save_record(folder, reading, image.getvalue())


class Reports(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.before, self.after = [read_record(sample(self.folder, i)) for i in (0, 1)]

    def test_comparison(self):
        report = Report('示波器实验', '10 倍探头', '=1+1', self.after, self.before)
        rows = list(report.rows())
        self.assertAlmostEqual(rows[0][-1], .05)
        self.assertIsNone(rows[3][-1])
        self.assertIsNone(rows[-1][-1])
        out = export(report, self.folder, FORMATS)
        doc = Document(out / '实验报告.docx')
        self.assertEqual(len(doc.inline_shapes), 2)
        self.assertEqual(doc.tables[0].cell(1, 5).text, '5.00%')
        with ZipFile(out / '实验报告.xlsx') as xls:
            self.assertEqual(len([n for n in xls.namelist() if n.startswith('xl/media/')]), 2)
            sheet = ElementTree.fromstring(xls.read('xl/worksheets/sheet1.xml'))
            self.assertEqual(sheet.find(".//{*}c[@r='F6']/{*}v").text, '0.05')
            self.assertIsNone(sheet.find(".//{*}c[@r='A3']/{*}f"))
        self.assertTrue((out / '实验报告.pdf').read_bytes().startswith(b'%PDF-'))

    def test_single(self):
        report = Report('单组', '', '', self.after)
        self.assertTrue(all(row[-1] is None for row in report.rows()))
        out = export(report, self.folder, ['Word'])
        self.assertEqual(len(list(out.iterdir())), 1)
        self.assertEqual(len(Document(out / '实验报告.docx').inline_shapes), 1)

    def test_reject(self):
        from dataclasses import replace
        for other in [self.after, replace(self.before, channel='CH2')]:
            with self.assertRaises(ValueError):
                Report('对照', '', '', self.after, other)
        with self.assertRaises(ValueError):
            export(Report('单组', '', '', self.after), self.folder, [])
