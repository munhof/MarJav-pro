from odoo.tests import HttpCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestCatalog(HttpCase):
    def test_catalog_requires_session(self):
        response = self.url_open('/marjav/api/catalog', allow_redirects=False)
        self.assertIn(response.status_code, (302, 303, 401, 403))

    def test_catalog_uses_limited_authenticated_response(self):
        new_test_user(self.env(context=dict(self.env.context, no_reset_password=True)), login='bridge_test', groups='base.group_system',
                      password='test-only-password')
        product = self.env['product.template'].with_context(tracking_disable=True).create({
            'name': 'Fixture catalog', 'default_code': 'FIXTURE-SKU',
            'standard_price': 123.45,
        })
        self.authenticate('bridge_test', 'test-only-password')
        response = self.url_open('/marjav/api/catalog')
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload['schema_version'], 1)
        self.assertIn('products', payload)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        matched = [item for item in payload['products']
                   if item['id'] == product.product_variant_id.id]
        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0]['default_code'], 'FIXTURE-SKU')
        self.assertNotIn('standard_price', matched[0])

    def test_non_admin_session_cannot_read_catalog(self):
        user = new_test_user(self.env(context=dict(self.env.context, no_reset_password=True)),
                             login='bridge_reader', groups='base.group_user',
                             password='test-only-password')
        self.assertFalse(user.has_group('base.group_system'))
        self.authenticate('bridge_reader', 'test-only-password')
        response = self.url_open('/marjav/api/catalog')
        self.assertEqual(response.status_code, 403)
