from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestMigration(TransactionCase):
    """All fixture transactions are rolled back in a separate test database."""

    def bundle(self):
        return {'schema_version': 1, 'source_sha256': 'a' * 64,
                'source': {'productos': [{'id': 'fixture-p', 'nombre': 'Fixture',
                                          'costo': 125.50, 'esUnidad': False}],
                           'clientes': [], 'familias': [], 'listas': [],
                           'ventas': [{'id': 'fixture-history', 'total': 100}]}}

    def test_preview_is_idempotent_and_creates_no_business_data(self):
        products = self.env['product.template'].search_count([])
        partners = self.env['res.partner'].search_count([])
        batch = self.env['marjav.migration.batch'].load_bundle(self.bundle())
        again = self.env['marjav.migration.batch'].load_bundle(self.bundle())
        self.assertEqual(batch, again)
        self.assertEqual(len(batch.line_ids), 1)
        self.assertEqual(batch.line_ids.decision, 'pending')
        self.assertEqual(batch.line_ids.product_role, 'raw')
        self.assertEqual(batch.line_ids.confirmed_cost, 125.50)
        self.assertFalse(batch.line_ids.cost_confirmed)
        self.assertEqual(self.env['product.template'].search_count([]), products)
        self.assertEqual(self.env['res.partner'].search_count([]), partners)
        self.assertEqual(batch.source_data['ventas'][0]['total'], 100)

    def test_explicit_product_mapping_and_cost_required(self):
        batch = self.env['marjav.migration.batch'].load_bundle(self.bundle())
        line = batch.line_ids
        line.decision = 'approved'
        with self.assertRaises(ValidationError), self.cr.savepoint():
            batch.action_apply()
        line.write({'product_role': 'raw', 'cost_confirmed': True,
                    'confirmed_cost': 125.50})
        batch.action_apply()
        product = self.env['product.template'].browse(line.target_id)
        self.assertEqual(product.uom_id, self.env.ref('uom.product_uom_kgm'))
        self.assertEqual(product.standard_price, 125.50)
        self.assertFalse(product.sale_ok)
        self.assertEqual(product.list_price, 0)
        self.assertTrue(self.env['ir.model.data'].search_count([
            ('module', '=', 'marjav_legacy'), ('model', '=', 'product.template'),
            ('res_id', '=', product.id)]))
        first = product.id
        with self.assertRaises(UserError):
            batch.action_apply()
        self.assertEqual(line.target_id, first)

    def test_non_admin_cannot_load_or_apply(self):
        public = self.env.ref('base.public_user')
        with self.assertRaises(AccessError):
            self.env['marjav.migration.batch'].with_user(public).load_bundle(self.bundle())

    def test_source_collision_is_rejected(self):
        self.env['marjav.migration.batch'].load_bundle(self.bundle())
        changed = self.bundle()
        changed['source']['productos'][0]['costo'] = 999
        with self.assertRaises(ValidationError):
            self.env['marjav.migration.batch'].load_bundle(changed)

    def test_pricelists_require_presentation_mapping(self):
        data = self.bundle()
        data['source']['listas'] = [{'id': 'fixture-list', 'nombre': 'Fixture list'}]
        batch = self.env['marjav.migration.batch'].load_bundle(data)
        batch.line_ids.filtered(lambda row: row.kind == 'pricelist').decision = 'approved'
        with self.assertRaises(ValidationError), self.cr.savepoint():
            batch.action_apply()

    def test_separate_real_cost_is_suggested_without_approving(self):
        data = self.bundle()
        data['source']['productos'][0].update(esUnidad=True, costo=500, costoReal=300)
        batch = self.env['marjav.migration.batch'].load_bundle(data)
        self.assertEqual(batch.line_ids.confirmed_cost, 300)
        self.assertEqual(batch.line_ids.product_role, 'unit')
        self.assertFalse(batch.line_ids.cost_confirmed)
        self.assertEqual(batch.line_ids.decision, 'pending')

    def test_client_is_customer_without_importing_legacy_debt(self):
        data = self.bundle()
        data['source']['clientes'] = [{'id': 'fixture-c', 'nombre': 'Fixture customer',
                                       'telefono': '000', 'domicilio': 'Fixture address',
                                       'deuda': 200}]
        before = self.env['account.move'].search([]).ids
        batch = self.env['marjav.migration.batch'].load_bundle(data)
        line = batch.line_ids.filtered(lambda row: row.kind == 'contact')
        line.decision = 'approved'
        batch.action_apply()
        partner = self.env['res.partner'].browse(line.target_id)
        self.assertGreater(partner.customer_rank, 0)
        self.assertEqual(partner.supplier_rank, 0)
        self.assertEqual(partner.phone, '000')
        self.assertEqual(partner.street, 'Fixture address')
        self.assertEqual(self.env['account.move'].search([]).ids, before)
        self.assertEqual(batch.source_data['clientes'][0]['deuda'], 200)
