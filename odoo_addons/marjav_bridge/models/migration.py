"""Explicit review of legacy masters. Never converts history to transactions."""

import hashlib
import json
import math
import re

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


class MigrationBatch(models.Model):
    _name = 'marjav.migration.batch'
    _description = 'Revisión de migración MarJav'
    _order = 'id desc'

    name = fields.Char(required=True, readonly=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    source_sha256 = fields.Char(required=True, readonly=True, index=True)
    source_data = fields.Json(required=True, readonly=True, copy=False)
    summary_text = fields.Text(compute='_compute_summary_text')
    line_ids = fields.One2many('marjav.migration.line', 'batch_id', copy=False)
    state = fields.Selection([('review', 'En revisión'), ('partial', 'Aplicación parcial'),
                              ('done', 'Maestros revisados')], default='review', readonly=True)
    _source_unique = models.Constraint('unique(company_id, source_sha256)',
                                       'Este respaldo ya fue cargado en la empresa.')

    @api.depends('source_data')
    def _compute_summary_text(self):
        for batch in self:
            counts = {key: len(value) for key, value in (batch.source_data or {}).items()
                      if isinstance(value, (list, dict))}
            batch.summary_text = json.dumps(counts, ensure_ascii=False, indent=2)

    @api.model
    def _check_admin(self):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError('La revisión de migración está limitada a administradores.')

    @api.model
    def load_bundle(self, bundle):
        self._check_admin()
        if bundle.get('schema_version') != 1:
            raise ValidationError('Versión de respaldo no admitida.')
        digest = bundle.get('source_sha256', '')
        source = bundle.get('source')
        if not re.fullmatch('[0-9a-f]{64}', digest) or not isinstance(source, dict):
            raise ValidationError('Respaldo inválido.')
        existing = self.search([('source_sha256', '=', digest),
                                ('company_id', '=', self.env.company.id)], limit=1)
        if existing:
            if existing.source_data != source:
                raise ValidationError('El contenido no coincide con el respaldo ya registrado.')
            return existing
        rows = []
        for key, kind in [('familias', 'category'), ('productos', 'product'),
                          ('clientes', 'contact'), ('listas', 'pricelist')]:
            seen = set()
            for item in source.get(key, []):
                identifier = item if kind == 'category' else item.get('id')
                if not isinstance(identifier, (str, int)) or not str(identifier).strip():
                    raise ValidationError('Identificador de origen ausente.')
                identifier = str(identifier)
                if identifier in seen:
                    raise ValidationError('Identificador de origen duplicado.')
                seen.add(identifier)
                payload = {'nombre': item} if kind == 'category' else item
                if not isinstance(payload.get('nombre'), str) or not payload['nombre'].strip():
                    raise ValidationError('Maestro sin nombre.')
                values = {'kind': kind, 'source_id': identifier,
                          'name': payload['nombre'], 'payload': payload}
                if kind == 'product':
                    if payload.get('esUnidad') is True:
                        values['product_role'] = 'unit'
                    elif payload.get('esUnidad') is False:
                        values['product_role'] = 'raw'
                    cost = payload.get('costoReal', payload.get('costo'))
                    if isinstance(cost, (int, float)) and not isinstance(cost, bool) and math.isfinite(cost) and cost >= 0:
                        values['confirmed_cost'] = cost
                    # Suggested from explicit legacy fields, never confirmed.
                    values['cost_confirmed'] = False
                rows.append(fields.Command.create(values))
        return self.create({'name': 'Firebase — ' + digest[:12], 'source_sha256': digest,
                            'source_data': source, 'line_ids': rows})

    def action_apply(self):
        self.ensure_one()
        self._check_admin()
        self.check_access('write')
        # Supported ORM row lock serializes retries/double clicks. No SQL writes.
        self.lock_for_update()
        self.line_ids.invalidate_recordset()
        selected = self.line_ids.filtered(lambda line: line.decision == 'approved' and not line.target_id)
        if not selected:
            raise UserError('No hay maestros aprobados pendientes de aplicar.')
        for line in selected:
            line._validate_mapping()
        for line in selected.sorted(lambda line: (line.kind != 'category', line.id)):
            line._apply_master()
        remaining = self.line_ids.filtered(lambda line: line.decision != 'skip' and not line.target_id)
        self.state = 'partial' if remaining else 'done'
        return True

    def action_apply_full_state(self, source_update_time=None):
        """Apply full Firebase state (masters, pricelists, consignment, history, ledger)."""
        self.ensure_one()
        self._check_admin()
        self.check_access('write')
        self.lock_for_update()
        ledger = self.env['marjav.ledger.config'].with_company(self.company_id)
        ledger.sync_pwa_state(self.company_id, self.source_data, source_update_time=source_update_time)
        model_map = {
            'category': 'product.category',
            'product': 'product.template',
            'contact': 'res.partner',
        }
        for line in self.line_ids:
            if line.target_id:
                continue
            if line.kind == 'pricelist':
                pl = self.env['marjav.pricelist'].with_company(self.company_id).search([
                    ('company_id', '=', self.company_id.id),
                    ('legacy_id', '=', line.source_id),
                ], limit=1)
                if pl:
                    line.write({'decision': 'approved', 'target_model': 'marjav.pricelist', 'target_id': pl.id})
            elif line.kind in model_map:
                rec = ledger._find_legacy_record(self.company_id, line.kind, line.source_id, model_map[line.kind])
                if rec:
                    line.write({'decision': 'approved', 'target_model': model_map[line.kind], 'target_id': rec.id})
        self.state = 'done'
        return True

    def write(self, values):
        if {'source_data', 'source_sha256', 'company_id'} & values.keys():
            raise ValidationError('El origen y la empresa de un respaldo son inmutables.')
        return super().write(values)


class MigrationLine(models.Model):
    _name = 'marjav.migration.line'
    _description = 'Maestro legado pendiente de revisión'
    _order = 'kind, id'

    batch_id = fields.Many2one('marjav.migration.batch', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='batch_id.company_id', store=True)
    name = fields.Char(required=True, readonly=True)
    kind = fields.Selection([('category', 'Categoría'), ('product', 'Producto'),
                             ('contact', 'Contacto'), ('pricelist', 'Lista de precios')],
                            required=True, readonly=True)
    source_id = fields.Char(required=True, readonly=True)
    payload = fields.Json(readonly=True, required=True)
    source_text = fields.Text(compute='_compute_source_text')
    decision = fields.Selection([('pending', 'Pendiente'), ('approved', 'Aprobado'),
                                 ('skip', 'Conservar solo como origen')], default='pending', required=True)
    product_role = fields.Selection([('raw', 'Materia prima por kg'),
                                     ('unit', 'Producto contado por unidades')],
                                    string='Unidad confirmada')
    confirmed_cost = fields.Float(string='Costo confirmado por unidad de inventario', digits='Product Price')
    cost_confirmed = fields.Boolean(string='Confirmo costo y unidad de inventario')
    target_model = fields.Char(readonly=True, copy=False)
    target_id = fields.Integer(readonly=True, copy=False)
    _source_unique = models.Constraint('unique(batch_id, kind, source_id)',
                                       'El maestro ya está incluido en este respaldo.')

    @api.depends('payload')
    def _compute_source_text(self):
        for line in self:
            line.source_text = json.dumps(line.payload, ensure_ascii=False, indent=2)

    def _validate_mapping(self):
        self.ensure_one()
        if self.kind == 'pricelist':
            raise ValidationError('Las listas requieren mapear presentaciones y precios antes de importar.')
        if self.kind == 'product' and (
            not self.product_role or not self.cost_confirmed
            or not math.isfinite(self.confirmed_cost) or self.confirmed_cost < 0
        ):
            raise ValidationError('Confirmar explícitamente unidad y costo de cada producto.')

    def _apply_master(self):
        self.ensure_one()
        company = self.batch_id.company_id
        digest = hashlib.sha256(f'{company.id}:{self.kind}:{self.source_id}'.encode()).hexdigest()
        xml_name = 'legacy_' + self.kind + '_' + digest
        external = self.env['ir.model.data'].search([
            ('module', '=', 'marjav_legacy'), ('name', '=', xml_name),
        ], limit=1)
        if external:
            target = self.env[external.model].browse(external.res_id).exists()
            if not target:
                raise ValidationError('La correspondencia apunta a un registro eliminado.')
            # Never overwrite a master from a later snapshot without review.
            raise ValidationError('Este maestro ya tiene correspondencia en otro respaldo.')
        if self.kind == 'category':
            model, values = 'product.category', {'name': self.name}
        elif self.kind == 'contact':
            model, values = 'res.partner', {
                'name': self.name, 'phone': self.payload.get('telefono') or False,
                'street': self.payload.get('domicilio') or False, 'company_id': company.id,
                'customer_rank': 1,
            }
        else:
            model = 'product.template'
            unit = 'uom.product_uom_kgm' if self.product_role == 'raw' else 'uom.product_uom_unit'
            values = {'name': self.name, 'description': self.payload.get('descripcion') or False,
                      'type': 'consu', 'is_storable': True, 'company_id': company.id,
                      'sale_ok': False, 'list_price': 0.0,
                      'uom_id': self.env.ref(unit).id, 'standard_price': self.confirmed_cost,
                      'default_code': 'MJ-' + digest[:16].upper(),
                      'taxes_id': [fields.Command.clear()],
                      'supplier_taxes_id': [fields.Command.clear()]}
            category = self.batch_id.line_ids.filtered(lambda row: row.kind == 'category'
                and row.name == self.payload.get('familia') and row.target_id)
            if category:
                values['categ_id'] = category[:1].target_id
        target = self.env[model].with_company(company).with_context(
            tracking_disable=True, mail_notrack=True, mail_create_nosubscribe=True,
        ).create(values)
        self.env['ir.model.data'].create({'module': 'marjav_legacy', 'name': xml_name,
                                        'model': model, 'res_id': target.id, 'noupdate': True})
        self.write({'target_model': model, 'target_id': target.id})

    def write(self, values):
        if any(line.target_id for line in self):
            raise ValidationError('Un maestro aplicado se corrige en su registro, conservando la auditoría.')
        if {'payload', 'source_id', 'kind', 'batch_id', 'name'} & values.keys():
            raise ValidationError('La información de origen es inmutable.')
        return super().write(values)
