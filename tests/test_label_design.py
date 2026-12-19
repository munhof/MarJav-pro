import base64
import importlib.util
import io
from pathlib import Path
import unittest
from PIL import Image, ImageChops, ImageDraw
from unittest.mock import patch

path = Path(__file__).resolve().parents[1] / 'odoo_addons/marjav_labels/design.py'
spec = importlib.util.spec_from_file_location('label_design', path)
design = importlib.util.module_from_spec(spec)
spec.loader.exec_module(design)


class TestLabelDesign(unittest.TestCase):
    def setUp(self):
        logo = io.BytesIO()
        Image.new('RGB', (64, 16), 'black').save(logo, 'PNG')
        self.layout = {'columns': 2, 'cell_width_mm': 22, 'gap_mm': 2,
            'design': {'logo': base64.b64encode(logo.getvalue()).decode(), 'date': '2026-11-10',
                'logo_width_mm': 16, 'logo_height_mm': 4, 'date_font_mm': 1.5,
                'barcode_height_mm': 8, 'spacing_mm': 0.5, 'show_barcode_text': True}}
        self.label = {'barcode': '4006381333931', 'bars': [[11, 1], [13, 1], [15, 2], [103, 1]]}

    def image(self, layout):
        return Image.open(io.BytesIO(design.render_brand_row([self.label, None], layout))).convert('RGB')

    def test_logo_date_barcode_vertical_and_blank_second_cell(self):
        image = self.image(self.layout)
        self.assertEqual(image.size, (384, 160))
        self.assertIsNone(ImageChops.difference(image.crop((192, 0, 384, 160)), Image.new('RGB', (192,160), 'white')).getbbox())
        for box in ((16, 10, 168, 44), (16, 48, 168, 63), (16, 66, 168, 130)):
            self.assertLess(image.crop(box).convert('L').getextrema()[0], 255)

    def test_date_change_affects_middle_without_changing_barcode(self):
        before = self.image(self.layout)
        self.layout['design']['date'] = '2026-11-11'
        after = self.image(self.layout)
        self.assertIsNotNone(ImageChops.difference(before, after).getbbox())
        self.assertIsNone(ImageChops.difference(before.crop((0,65,384,160)), after.crop((0,65,384,160))).getbbox())

    def test_reject_overflow_and_nonfinite_sizes(self):
        for value in (18, float('nan'), float('inf')):
            self.layout['design']['barcode_height_mm'] = value
            with self.assertRaises(ValueError): self.image(self.layout)

    def test_invalid_logo_is_reported(self):
        self.layout['design']['logo'] = base64.b64encode(b'not an image').decode()
        with self.assertRaises(ValueError): self.image(self.layout)

    def test_standard_ean13_uses_first_digit_and_two_six_digit_groups(self):
        self.layout['design']['ean13_style'] = 'standard'
        texts = []
        original = ImageDraw.ImageDraw.text
        def record(draw, xy, text, *args, **kwargs):
            texts.append(text)
            return original(draw, xy, text, *args, **kwargs)
        with patch.object(ImageDraw.ImageDraw, 'text', record):
            image = self.image(self.layout)
        for text in ('4', '006381', '333931'): self.assertIn(text, texts)
        self.assertNotIn(self.label['barcode'], texts)
        self.assertEqual(image.crop((8,130,184,134)).convert('L').getextrema()[0], 0)
        self.assertEqual(image.crop((150,80,180,100)).convert('L').getextrema()[0], 0)

    def test_reference_layout_prints_product_and_expiry_prefix(self):
        self.layout['design'].update(template='reference',date_kind='expiry',date='2027-08-04',product_font_mm=2)
        self.label['name']='Fixture almonds'
        texts=[]
        original=ImageDraw.ImageDraw.text
        def record(draw,xy,text,*args,**kwargs):
            texts.append(text)
            return original(draw,xy,text,*args,**kwargs)
        with patch.object(ImageDraw.ImageDraw,'text',record): self.image(self.layout)
        self.assertIn('venc 04/08/27',texts)
        self.assertTrue(any('Fixture' in text for text in texts))


if __name__ == '__main__': unittest.main()
