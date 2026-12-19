import base64
import hashlib
import re
from odoo import api, fields, models, Command
from odoo.exceptions import AccessError, UserError, ValidationError
from ..barcodes import normalise_name, validate_ean13, read_workbook


class BarcodeImport(models.Model):
    _name = 'marjav.barcode.import'
    _description = 'Códigos de barras aportados por MarJav'
    _order = 'id desc'
    name = fields.Char(required=True, readonly=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company, required=True)
    source_sha256 = fields.Char(required=True, readonly=True)
    source_rows = fields.Json(required=True, readonly=True)
    line_ids = fields.One2many('marjav.barcode.import.line', 'batch_id')
    state = fields.Selection([('review', 'Revisión'), ('partial', 'Aplicación parcial'), ('done', 'Aplicado')], compute='_compute_state')
    _source_unique = models.Constraint('unique(company_id, source_sha256)', 'Este archivo ya está cargado.')

    @api.depends('line_ids.applied')
    def _compute_state(self):
        for batch in self:
            count = len(batch.line_ids.filtered('applied'))
            batch.state = 'done' if count == len(batch.line_ids) and count else 'partial' if count else 'review'

    @api.model
    def load_rows(self, rows, digest, filename):
        if not self.env.user.has_group('base.group_system'): raise AccessError('La asociación de códigos requiere administración.')
        if not re.fullmatch('[0-9a-f]{64}', digest): raise UserError('Hash de archivo inválido.')
        old = self.search([('source_sha256', '=', digest), ('company_id', '=', self.env.company.id)], limit=1)
        if old:
            if old.source_rows != rows: raise UserError('El contenido no coincide con el archivo registrado.')
            return old
        products = self.env['product.product'].search([('company_id', 'in', [False, self.env.company.id])], order='create_date,id')
        names = {}
        for product in products: names.setdefault(normalise_name(product.name), self.env['product.product'])
        for product in products: names[normalise_name(product.name)] |= product
        lines, codes = [], set()
        for row in rows:
            try: code = validate_ean13(row['barcode'])
            except (KeyError, ValueError) as exc: raise UserError(str(exc)) from exc
            if code in codes: raise UserError('Código repetido en el archivo.')
            codes.add(code)
            candidates = names.get(normalise_name(row['name']), self.env['product.product'])
            lines.append(Command.create({'source_name': row['name'], 'barcode': code,
                         'candidate_ids': [Command.set(candidates.ids)],
                         'product_id': candidates.id if len(candidates) == 1 else False}))
        if not lines: raise UserError('Archivo sin códigos.')
        return self.create({'name': filename, 'source_sha256': digest, 'source_rows': rows, 'line_ids': lines})

    def action_apply(self):
        self.ensure_one(); self.check_access('write'); self.lock_for_update()
        self.line_ids.invalidate_recordset()
        products = self.line_ids.filtered(lambda line: not line.applied).product_id
        products.check_access('write')
        products.lock_for_update()
        products.invalidate_recordset(['barcode'])
        for line in self.line_ids.filtered(lambda line: not line.applied and line.product_id):
            line.product_id.check_access('write')
            if line.product_id.company_id and line.product_id.company_id != self.company_id:
                raise UserError('El producto pertenece a otra empresa.')
            if line.product_id.barcode and line.product_id.barcode != line.barcode: continue
            conflict = self.env['product.product'].with_context(active_test=False).search([
                ('barcode', '=', line.barcode), ('id', '!=', line.product_id.id),
                ('company_id', 'in', [False, self.company_id.id])], limit=1)
            if conflict: continue
            validate_ean13(line.barcode)
            if not line.product_id.barcode: line.product_id.write({'barcode': line.barcode})
            super(BarcodeImportLine, line).write({'applied': True})
        return True

    def write(self, vals):
        if {'source_sha256', 'source_rows', 'company_id', 'name'} & vals.keys(): raise UserError('El origen es inmutable.')
        return super().write(vals)


class BarcodeImportLine(models.Model):
    _name = 'marjav.barcode.import.line'
    _description = 'Asociación de código y producto'
    _check_company_auto = True
    batch_id = fields.Many2one('marjav.barcode.import', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='batch_id.company_id', store=True)
    source_name = fields.Char(required=True, readonly=True)
    barcode = fields.Char(required=True, readonly=True)
    candidate_ids = fields.Many2many('product.product', readonly=True)
    product_id = fields.Many2one('product.product', check_company=True)
    applied = fields.Boolean(readonly=True)
    candidate_count = fields.Integer(compute='_compute_candidates')
    note = fields.Char(compute='_compute_candidates')

    @api.depends('candidate_ids', 'product_id', 'product_id.barcode', 'applied')
    def _compute_candidates(self):
        for line in self:
            line.candidate_count = len(line.candidate_ids)
            if line.applied: line.note = 'Aplicado'
            elif not line.product_id:
                line.note = 'Elegir entre coincidencias' if line.candidate_ids else 'Sin coincidencia; seleccionar producto existente'
            elif line.product_id.barcode and line.product_id.barcode != line.barcode: line.note = 'Conflicto: ya tiene otro código'
            else: line.note = 'Preparado; al aplicar se verifica también la unicidad'

    def write(self, vals):
        if self.filtered('applied') or set(vals) - {'product_id'}: raise UserError('La asociación aplicada y el origen son inmutables.')
        return super().write(vals)


class BarcodeUpload(models.TransientModel):
    _name = 'marjav.barcode.upload'
    _description = 'Cargar Excel de códigos'
    file_data = fields.Binary('Excel', required=True)
    filename = fields.Char('Archivo', required=True)

    def action_load(self):
        self.ensure_one()
        try:
            raw = base64.b64decode(self.file_data)
            rows = read_workbook(raw)
        except Exception as exc:
            raise UserError('No se pudo leer el Excel: ' + str(exc)) from exc
        batch = self.env['marjav.barcode.import'].load_rows(rows, hashlib.sha256(raw).hexdigest(), self.filename)
        return batch.get_formview_action()
