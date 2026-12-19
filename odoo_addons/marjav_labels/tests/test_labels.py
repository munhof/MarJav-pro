from odoo import Command
from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestLabels(TransactionCase):
    def setUp(self):
        super().setUp()
        self.env['ir.default'].set('marjav.label.batch','expiry_date','2027-08-04',company_id=self.env.company.id)
        self.unit = self.env['product.product'].with_context(tracking_disable=True).create({
            'name': 'Fixture label unit', 'barcode': '4006381333931',
            'uom_id': self.env.ref('uom.product_uom_unit').id,
        })

    def test_odd_double_row_has_blank_last_cell(self):
        batch = self.env['marjav.label.batch'].from_products(self.unit)
        batch.line_ids.quantity = 3
        batch.action_prepare()
        self.assertEqual(batch.row_count, 2)
        self.assertEqual(batch.label_count, 3)
        self.assertIsNone(batch._rows()[1][1])
        png = batch.render_row(1)
        self.assertTrue(png.startswith(b'\x89PNG'))
        self.assertEqual(batch.snapshot['layout']['width_px'], 384)
        self.assertEqual(batch.snapshot['layout']['height_px'], 160)

    def test_weight_order_requires_label_count(self):
        weight = self.env['product.product'].with_context(tracking_disable=True).create({
            'name': 'Fixture weight', 'barcode': '5901234123457',
            'uom_id': self.env.ref('uom.product_uom_kgm').id,
        })
        partner = self.env['res.partner'].with_context(tracking_disable=True).create({'name': 'Fixture buyer'})
        order = self.env['sale.order'].with_context(tracking_disable=True).create({
            'partner_id': partner.id, 'order_line': [
                Command.create({'product_id': self.unit.id, 'product_uom_qty': 3, 'price_unit': 0}),
                Command.create({'product_id': weight.id, 'product_uom_qty': 1.5, 'price_unit': 0}),
            ]})
        batch = self.env['marjav.label.batch'].from_orders(order)
        self.assertEqual(batch.line_ids.filtered(lambda line: line.product_id == self.unit).quantity, 3)
        self.assertEqual(batch.line_ids.filtered(lambda line: line.product_id == weight).quantity, 0)
        with self.assertRaises(UserError): batch.action_prepare()

    def test_missing_barcode_never_creates_code(self):
        product = self.env['product.product'].with_context(tracking_disable=True).create({'name': 'Fixture no code'})
        batch = self.env['marjav.label.batch'].from_products(product)
        with self.assertRaises(UserError): batch.action_prepare()
        self.assertFalse(product.barcode)

    def test_dozen_order_uses_product_units(self):
        partner = self.env['res.partner'].with_context(tracking_disable=True).create({'name': 'Fixture dozen buyer'})
        order = self.env['sale.order'].with_context(tracking_disable=True).create({
            'partner_id': partner.id, 'order_line': [Command.create({
                'product_id': self.unit.id, 'product_uom_qty': 2,
                'product_uom_id': self.env.ref('uom.product_uom_dozen').id, 'price_unit': 0,
            })]})
        batch = self.env['marjav.label.batch'].from_orders(order)
        self.assertEqual(batch.line_ids.quantity, 24)

    def test_unknown_print_is_not_retried(self):
        batch = self.env['marjav.label.batch'].from_products(self.unit)
        batch.action_prepare()
        token = batch.begin_print()
        with self.assertRaises(UserError): batch.begin_print()
        batch.finish_print(token, 'unknown')
        self.assertEqual(batch.state, 'unknown')
        with self.assertRaises(UserError): batch.begin_print()
        action = batch.action_reprint()
        copy = self.env['marjav.label.batch'].browse(action['res_id'])
        self.assertEqual(copy.reprint_of_id, batch)
        self.assertEqual(copy.state, 'ready')

    def test_snapshot_immutable_after_preparation(self):
        batch = self.env['marjav.label.batch'].from_products(self.unit)
        batch.action_prepare()
        with self.assertRaises(UserError): batch.line_ids.quantity = 2
        with self.assertRaises(UserError): batch.write({'state': 'sent'})

    def test_import_is_idempotent_and_ambiguous_names_are_pending(self):
        product = self.env['product.product'].with_context(tracking_disable=True).create({'name': 'Fixture import'})
        for i in range(2):
            self.env['product.product'].with_context(tracking_disable=True).create({'name': 'Fixture ambiguous'})
        rows = [{'name': product.name, 'barcode': '5901234123457'},
                {'name': 'Fixture ambiguous', 'barcode': '0123456789012'}]
        batch = self.env['marjav.barcode.import'].load_rows(rows, 'a'*64, 'fixture.xlsx')
        batch.action_apply()
        self.assertEqual(product.barcode, '5901234123457')
        self.assertEqual(len(batch.line_ids.filtered('applied')), 1)
        ambiguous = batch.line_ids.filtered(lambda line: line.source_name == 'Fixture ambiguous')
        self.assertFalse(ambiguous.product_id)
        batch.action_apply()
        self.assertEqual(len(batch.line_ids.filtered('applied')), 1)

    def test_editor_preview_updates_without_preparing(self):
        batch = self.env['marjav.label.batch'].from_products(self.unit)
        batch.write({'expiry_date': '2027-08-04'})
        before = batch.preview_image
        self.assertTrue(before)
        batch.expiry_date = '2027-08-05'
        self.assertNotEqual(before, batch.preview_image)
        self.assertEqual(batch.state, 'draft')
        self.assertFalse(batch.snapshot)
        self.assertEqual(self.unit.barcode, '4006381333931')

    def test_editor_design_is_frozen_in_reprint(self):
        batch = self.env['marjav.label.batch'].from_products(self.unit)
        batch.write({'expiry_date': '2027-08-04', 'logo_height_mm': 3, 'barcode_height_mm': 9})
        batch.action_prepare()
        self.assertEqual(batch.snapshot['layout']['design']['date'], '2027-08-04')
        original = batch.render_row(0)
        with self.assertRaises(UserError): batch.expiry_date = '2027-09-10'
        token = batch.begin_print()
        batch.finish_print(token, 'unknown')
        copy = self.env['marjav.label.batch'].browse(batch.action_reprint()['res_id'])
        self.assertEqual(copy.render_row(0), original)
        self.assertEqual(copy.label_date, batch.label_date)
        self.assertEqual(copy.logo_height_mm, batch.logo_height_mm)
        self.assertEqual(copy.expiry_date, batch.expiry_date)

    def test_editor_rejects_height_overflow(self):
        batch = self.env['marjav.label.batch'].from_products(self.unit)
        with self.assertRaises(ValidationError): batch.barcode_height_mm = 18

    def test_editor_defaults_do_not_reuse_old_packaging_date(self):
        from odoo import fields
        batch = self.env['marjav.label.batch'].from_products(self.unit)
        batch.write({'label_date': '2026-10-02', 'logo_height_mm': 3})
        batch.action_save_design_defaults()
        next_batch = self.env['marjav.label.batch'].from_products(self.unit)
        self.assertEqual(next_batch.logo_height_mm, 3)
        self.assertEqual(next_batch.label_date, fields.Date.context_today(next_batch))

    def test_editor_wide_defaults_keep_paper_layout(self):
        batch = self.env['marjav.label.batch'].from_products(self.unit)
        batch.write({'columns': '1', 'logo_width_mm': 35, 'gap_mm': 3})
        batch.action_save_design_defaults()
        next_batch = self.env['marjav.label.batch'].from_products(self.unit)
        self.assertEqual(next_batch.columns, '1')
        self.assertEqual(next_batch.logo_width_mm, 35)
        self.assertEqual(next_batch.gap_mm, 3)

    def test_expiry_is_required_and_never_invented(self):
        batch = self.env['marjav.label.batch'].from_products(self.unit)
        batch.write({'expiry_date': False})
        with self.assertRaisesRegex(UserError, 'vencimiento'): batch.action_prepare()

    def test_product_expiry_override_is_frozen(self):
        batch = self.env['marjav.label.batch'].from_products(self.unit)
        batch.write({'expiry_date': '2027-08-04'})
        batch.line_ids.expiry_date = '2027-09-10'
        batch.action_prepare()
        self.assertEqual(batch.snapshot['labels'][0]['date'], '2027-09-10')

    def test_saved_design_does_not_save_expiry_date(self):
        batch = self.env['marjav.label.batch'].from_products(self.unit)
        batch.expiry_date = '2027-09-10'
        self.env['ir.default'].search([('field_id.model','=','marjav.label.batch'),('field_id.name','=','expiry_date')]).unlink()
        batch.action_save_design_defaults()
        next_batch = self.env['marjav.label.batch'].from_products(self.unit)
        self.assertFalse(next_batch.expiry_date)
