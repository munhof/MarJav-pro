import importlib.util
import io
import unittest
import zipfile
from pathlib import Path

path = Path(__file__).resolve().parents[1] / 'odoo_addons/marjav_labels/barcodes.py'
spec = importlib.util.spec_from_file_location('label_barcodes', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def workbook(code, formula=False):
    xml = '''<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>
    <row r="1"><c r="A1" t="inlineStr"><is><t>Producto</t></is></c><c r="B1" t="inlineStr"><is><t>Código EAN-13</t></is></c></row>
    <row r="2"><c r="A2" t="inlineStr"><is><t>Fixture</t></is></c><c r="B2" t="inlineStr">%s<is><t>%s</t></is></c></row>
    </sheetData></worksheet>''' % ('<f>1+1</f>' if formula else '', code)
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as archive:
        archive.writestr('xl/worksheets/sheet1.xml', xml)
    return stream.getvalue()


class BarcodeTests(unittest.TestCase):
    def test_valid_code_preserves_leading_zero(self):
        self.assertEqual(module.validate_ean13('0123456789012'), '0123456789012')

    def test_invalid_checksum_is_not_repaired(self):
        with self.assertRaises(ValueError): module.validate_ean13('2000000000108')

    def test_workbook_preserves_string(self):
        self.assertEqual(module.read_workbook(workbook('0123456789012')),
                         [{'name': 'Fixture', 'barcode': '0123456789012'}])

    def test_formula_not_used_as_barcode(self):
        with self.assertRaises(ValueError): module.read_workbook(workbook('0123456789012', True))

    def test_names_match_accents_without_fuzzy_match(self):
        self.assertEqual(module.normalise_name('  Almendrás   SECAS '), 'almendras secas')
        self.assertNotEqual(module.normalise_name('Mix dulce'), module.normalise_name('Mix dulce 100g'))


if __name__ == '__main__': unittest.main()
