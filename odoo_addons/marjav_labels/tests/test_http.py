import re
from odoo.tests import HttpCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestLabelHttp(HttpCase):
    def test_preview_image_and_csrf_print_lifecycle(self):
        new_test_user(self.env(context=dict(self.env.context, no_reset_password=True)),
                      login='labels_test', groups='base.group_user', password='test-only-password')
        product = self.env['product.product'].with_context(tracking_disable=True).create({
            'name': 'Fixture preview', 'barcode': '4006381333931'})
        batch = self.env['marjav.label.batch'].from_products(product)
        batch.expiry_date = '2027-08-04'
        batch.line_ids.quantity = 3
        batch.action_prepare()
        self.authenticate('labels_test', 'test-only-password')
        response = self.url_open(f'/marjav/labels/{batch.id}')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Conectar B1', response.text)
        self.assertIn('Python local', response.text)
        token = re.search(r'id="csrf"[^>]*value="([^"]+)"', response.text).group(1)
        data = self.url_open(f'/marjav/labels/{batch.id}/data').json()
        self.assertEqual(data['row_count'], 2)
        png = self.url_open(f'/marjav/labels/{batch.id}/row/1.png')
        self.assertEqual(png.headers['Content-Type'], 'image/png')
        self.assertTrue(png.content.startswith(b'\x89PNG'))
        missing = self.url_open(f'/marjav/labels/{batch.id}/begin', data={'result': 'sent'})
        self.assertEqual(missing.status_code, 400)
        begun = self.url_open(f'/marjav/labels/{batch.id}/begin', data={'csrf_token': token}).json()
        finished = self.url_open(f'/marjav/labels/{batch.id}/finish',
                                 data={'csrf_token': token, 'token': begun['token'], 'result': 'unknown'}).json()
        self.assertEqual(finished['state'], 'unknown')
