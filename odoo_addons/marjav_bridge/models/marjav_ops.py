"""Operational MarJav models and PWA state synchronization for Odoo 19."""

from datetime import datetime
import hashlib
import math

from odoo import api, fields, models
from odoo.exceptions import ValidationError


def _finite_float(value, default=0.0):
    """Return a finite float or default when value is missing or non-numeric."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return float(value) if math.isfinite(value) else default


class ResPartner(models.Model):
    _inherit = 'res.partner'

    marjav_legacy_id = fields.Char(index=True, copy=False)
    marjav_zona = fields.Char()
    marjav_deuda = fields.Float(digits='Product Price')
    marjav_ultima_visita = fields.Char()
    marjav_ocultos_json = fields.Json(default=list)


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    marjav_legacy_id = fields.Char(index=True, copy=False)
    marjav_costo_real = fields.Float(digits='Product Price')
    marjav_costo_pwa = fields.Float(digits='Product Price')
    marjav_has_costo_real = fields.Boolean()
    marjav_es_unidad = fields.Boolean()


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    marjav_legacy_id = fields.Char(index=True, copy=False)
    marjav_estado = fields.Char(string='Estado MarJav', readonly=True)


class MarjavPricelist(models.Model):
    _name = 'marjav.pricelist'
    _description = 'Lista de precios MarJav'
    _order = 'id'

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    legacy_id = fields.Char(required=True, index=True)
    name = fields.Char(required=True)
    odoo_pricelist_id = fields.Many2one('product.pricelist', ondelete='set null')
    margen = fields.Float(digits=(16, 4))
    sugerido_pct = fields.Float(digits=(16, 4))
    columnas_json = fields.Json(default=list)
    nombres_cols_json = fields.Json(default=dict)
    costos_envase_json = fields.Json(default=dict)
    ocultos_json = fields.Json(default=list)
    celdas_ocultas_json = fields.Json(default=list)

    _company_legacy_unique = models.Constraint(
        'unique(company_id, legacy_id)',
        'La lista ya existe en esta empresa.',
    )


class MarjavManualPrice(models.Model):
    _name = 'marjav.manual.price'
    _description = 'Precio manual MarJav'

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    key = fields.Char(required=True, index=True)
    price = fields.Float(digits='Product Price', required=True)

    _company_key_unique = models.Constraint('unique(company_id, key)', 'Clave de precio duplicada.')


class MarjavManualPres(models.Model):
    _name = 'marjav.manual.pres'
    _description = 'Presentación manual MarJav'

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    key = fields.Char(required=True, index=True)
    label = fields.Char(required=True)

    _company_key_unique = models.Constraint('unique(company_id, key)', 'Clave de presentación duplicada.')


class MarjavConsignmentStock(models.Model):
    _name = 'marjav.consignment.stock'
    _description = 'Stock en consignación por comercio'

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    partner_id = fields.Many2one('res.partner', ondelete='cascade')
    product_id = fields.Many2one('product.template', ondelete='set null')
    legacy_client_id = fields.Char(required=True, index=True)
    legacy_product_id = fields.Char(required=True, index=True)
    quantity = fields.Float(digits='Product Unit of Measure', default=0.0)
    pv = fields.Float(digits='Product Price', default=0.0)

    _company_client_product_unique = models.Constraint(
        'unique(company_id, legacy_client_id, legacy_product_id)',
        'Registro duplicado de stock consignado.',
    )


class MarjavConsignmentPending(models.Model):
    _name = 'marjav.consignment.pending'
    _description = 'Conteo pendiente de consignación'

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    partner_id = fields.Many2one('res.partner', ondelete='cascade')
    legacy_client_id = fields.Char(required=True, index=True)
    fecha = fields.Char()
    total_vendido = fields.Float(digits='Product Price', default=0.0)
    items_json = fields.Json(default=dict)

    _company_client_unique = models.Constraint(
        'unique(company_id, legacy_client_id)',
        'Ya existe un conteo pendiente para este comercio.',
    )


class MarjavSale(models.Model):
    _name = 'marjav.sale'
    _description = 'Venta registrada MarJav'
    _order = 'id'

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    legacy_id = fields.Char(required=True, index=True)
    partner_id = fields.Many2one('res.partner', ondelete='set null')
    cliente_nombre = fields.Char()
    fecha = fields.Char()
    subtotal = fields.Float(digits='Product Price', default=0.0)
    ajuste = fields.Float(digits='Product Price', default=0.0)
    total = fields.Float(digits='Product Price', default=0.0)
    pago = fields.Float(digits='Product Price', default=0.0)
    estado = fields.Char()
    medio_pago = fields.Char()
    items_json = fields.Json(default=list)
    extra_json = fields.Json(default=dict)
    odoo_order_id = fields.Many2one('sale.order', string='Pedido Odoo', readonly=True, ondelete='set null')

    _company_legacy_unique = models.Constraint('unique(company_id, legacy_id)', 'Venta duplicada.')


class MarjavConsignmentHistory(models.Model):
    _name = 'marjav.consignment.history'
    _description = 'Historial de consignación MarJav'
    _order = 'id'

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    legacy_id = fields.Char(required=True, index=True)
    partner_id = fields.Many2one('res.partner', ondelete='set null')
    legacy_client_id = fields.Char(index=True)
    fecha = fields.Char()
    tipo = fields.Char()
    vendido_total = fields.Float(digits='Product Price', default=0.0)
    cobrado = fields.Float(digits='Product Price', default=0.0)
    debe_generado = fields.Float(digits='Product Price', default=0.0)
    planilla_json = fields.Json(default=list)
    extra_json = fields.Json(default=dict)

    _company_legacy_unique = models.Constraint('unique(company_id, legacy_id)', 'Registro de historial duplicado.')


class MarjavExpense(models.Model):
    _name = 'marjav.expense'
    _description = 'Movimiento financiero / gasto MarJav'
    _order = 'id'

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    legacy_id = fields.Char(required=True, index=True)
    fecha = fields.Char()
    tipo = fields.Char()
    categoria = fields.Char()
    descripcion = fields.Char()
    monto = fields.Float(digits='Product Price', default=0.0)
    medio_pago = fields.Char()
    extra_json = fields.Json(default=dict)

    _company_legacy_unique = models.Constraint('unique(company_id, legacy_id)', 'Movimiento duplicado.')


class MarjavLedgerConfig(models.Model):
    _name = 'marjav.ledger.config'
    _description = 'Configuración de caja y sincronización MarJav'

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    saldo_inicial_efectivo = fields.Float(digits='Product Price', default=0.0)
    saldo_inicial_cuenta = fields.Float(digits='Product Price', default=0.0)
    source_update_time = fields.Char()

    _company_unique = models.Constraint('unique(company_id)', 'Configuración de caja única por empresa.')

    @api.model
    def _legacy_xml_name(self, company, kind, source_id):
        digest = hashlib.sha256(f'{company.id}:{kind}:{source_id}'.encode()).hexdigest()
        return 'legacy_' + kind + '_' + digest, digest

    @api.model
    def _find_legacy_record(self, company, kind, source_id, model_name):
        xml_name, _digest = self._legacy_xml_name(company, kind, source_id)
        ext = self.env['ir.model.data'].sudo().search([
            ('module', '=', 'marjav_legacy'),
            ('name', '=', xml_name),
        ], limit=1)
        if ext:
            rec = self.env[ext.model].with_company(company).browse(ext.res_id).exists()
            if rec:
                return rec
        if model_name in ('product.template', 'res.partner'):
            return self.env[model_name].with_company(company).search([
                ('company_id', '=', company.id),
                ('marjav_legacy_id', '=', str(source_id)),
            ], limit=1)
        return self.env[model_name].browse()

    @api.model
    def _ensure_legacy_xml(self, company, kind, source_id, model_name, res_id):
        xml_name, _digest = self._legacy_xml_name(company, kind, source_id)
        ext = self.env['ir.model.data'].sudo().search([
            ('module', '=', 'marjav_legacy'),
            ('name', '=', xml_name),
        ], limit=1)
        if not ext:
            self.env['ir.model.data'].sudo().create({
                'module': 'marjav_legacy',
                'name': xml_name,
                'model': model_name,
                'res_id': res_id,
                'noupdate': True,
            })

    @api.model
    def export_pwa_state(self, company=None):
        """Assemble the full PWA JSON state from Odoo ORM records."""
        company = company or self.env.company
        ctx = {'allowed_company_ids': [company.id]}

        categories = self.env['product.category'].with_context(**ctx).search([], order='id')
        familias = []
        seen_fam = set()
        # Include categories linked from marjav_legacy or used by MarJav products
        legacy_cat_ids = set(self.env['ir.model.data'].sudo().search([
            ('module', '=', 'marjav_legacy'),
            ('model', '=', 'product.category'),
        ]).mapped('res_id'))
        products = self.env['product.template'].with_context(**ctx).search([
            ('company_id', '=', company.id),
            '|', ('marjav_legacy_id', '!=', False), ('default_code', '=like', 'MJ-%'),
        ], order='id')
        prod_cat_ids = set(products.mapped('categ_id').ids)
        for cat in categories:
            if (cat.id in legacy_cat_ids or cat.id in prod_cat_ids) and cat.name not in seen_fam:
                familias.append(cat.name)
                seen_fam.add(cat.name)

        uom_unit_id = self.env.ref('uom.product_uom_unit').id
        productos = []
        for p in products:
            leg_id = p.marjav_legacy_id or str(p.id)
            item = {
                'id': leg_id,
                'nombre': p.name,
                'descripcion': p.description or '',
                'familia': p.categ_id.name if p.categ_id else '',
                'costo': p.marjav_costo_pwa if p.marjav_has_costo_real else p.standard_price,
                'esUnidad': bool(p.marjav_es_unidad or (p.uom_id and p.uom_id.id == uom_unit_id)),
            }
            if p.marjav_has_costo_real:
                item['costoReal'] = p.marjav_costo_real
            productos.append(item)

        partners = self.env['res.partner'].with_context(**ctx).search([
            ('company_id', '=', company.id),
            ('marjav_legacy_id', '!=', False),
        ], order='id')
        clientes = []
        for c in partners:
            clientes.append({
                'id': c.marjav_legacy_id,
                'nombre': c.name,
                'telefono': c.phone or '',
                'domicilio': c.street or '',
                'deuda': c.marjav_deuda or 0.0,
                'zona': c.marjav_zona or '',
                'ultimaVisita': c.marjav_ultima_visita,
                'ocultos': c.marjav_ocultos_json or [],
            })

        listas = []
        for pl in self.env['marjav.pricelist'].with_context(**ctx).search([('company_id', '=', company.id)], order='id'):
            listas.append({
                'id': pl.legacy_id,
                'nombre': pl.name,
                'margen': pl.margen,
                'sugeridoPct': pl.sugerido_pct,
                'columnas': pl.columnas_json or [],
                'nombresCols': pl.nombres_cols_json or {},
                'costosEnvase': pl.costos_envase_json or {},
                'ocultos': pl.ocultos_json or [],
                'celdasOcultas': pl.celdas_ocultas_json or [],
            })

        precios_manuales = {
            r.key: r.price
            for r in self.env['marjav.manual.price'].with_context(**ctx).search([('company_id', '=', company.id)])
        }
        pres_manuales = {
            r.key: r.label
            for r in self.env['marjav.manual.pres'].with_context(**ctx).search([('company_id', '=', company.id)])
        }

        stock_consignacion = {}
        for c in clientes:
            stock_consignacion[c['id']] = {}
        for s in self.env['marjav.consignment.stock'].with_context(**ctx).search([('company_id', '=', company.id)]):
            bucket = stock_consignacion.setdefault(s.legacy_client_id, {})
            bucket[s.legacy_product_id] = {'cant': s.quantity, 'pV': s.pv}

        conteos_pendientes = {}
        for cp in self.env['marjav.consignment.pending'].with_context(**ctx).search([('company_id', '=', company.id)]):
            conteos_pendientes[cp.legacy_client_id] = {
                'fecha': cp.fecha or '',
                'totalVendido': cp.total_vendido,
                'items': cp.items_json or {},
            }

        ventas = []
        for v in self.env['marjav.sale'].with_context(**ctx).search([('company_id', '=', company.id)], order='id'):
            rec = dict(v.extra_json or {})
            rec.update({
                'id': v.legacy_id,
                'cliente': v.cliente_nombre or '',
                'fecha': v.fecha or '',
                'subtotal': v.subtotal,
                'ajuste': v.ajuste,
                'total': v.total,
                'pago': v.pago,
                'estado': v.estado or '',
                'medioPago': v.medio_pago or '',
                'items': v.items_json or [],
            })
            ventas.append(rec)

        historial_consignacion = []
        for h in self.env['marjav.consignment.history'].with_context(**ctx).search([('company_id', '=', company.id)], order='id'):
            rec = dict(h.extra_json or {})
            rec.update({
                'id': h.legacy_id,
                'clienteId': h.legacy_client_id or '',
                'fecha': h.fecha or '',
                'vendidoTotal': h.vendido_total,
                'cobrado': h.cobrado,
                'debeGenerado': h.debe_generado,
                'planilla': h.planilla_json or [],
            })
            if h.tipo:
                rec['tipo'] = h.tipo
            historial_consignacion.append(rec)

        gastos = []
        for g in self.env['marjav.expense'].with_context(**ctx).search([('company_id', '=', company.id)], order='id'):
            rec = dict(g.extra_json or {})
            rec.update({
                'id': g.legacy_id,
                'fecha': g.fecha or '',
                'tipo': g.tipo or '',
                'categoria': g.categoria or '',
                'descripcion': g.descripcion or '',
                'monto': g.monto,
                'medioPago': g.medio_pago or '',
            })
            gastos.append(rec)

        cfg = self.search([('company_id', '=', company.id)], limit=1)
        return {
            'productos': productos,
            'familias': familias,
            'listas': listas,
            'precios_manuales': precios_manuales,
            'pres_manuales': pres_manuales,
            'clientes': clientes,
            'stock_consignacion': stock_consignacion,
            'conteos_pendientes': conteos_pendientes,
            'ventas': ventas,
            'historial_consignacion': historial_consignacion,
            'gastos': gastos,
            'saldoInicialEfectivo': cfg.saldo_inicial_efectivo if cfg else 0.0,
            'saldoInicialCuenta': cfg.saldo_inicial_cuenta if cfg else 0.0,
        }

    @api.model
    def sync_pwa_state(self, company, payload, source_update_time=None):
        """Atomically persist full PWA state into Odoo ORM models."""
        if not isinstance(payload, dict):
            raise ValidationError('El estado enviado debe ser un objeto JSON.')

        company = company or self.env.company
        no_track = {'tracking_disable': True, 'mail_notrack': True, 'mail_create_nosubscribe': True}
        uom_kg = self.env.ref('uom.product_uom_kgm').id
        uom_unit = self.env.ref('uom.product_uom_unit').id

        # 1. Categories (familias)
        cat_by_name = {c.name: c for c in self.env['product.category'].search([])}
        for fam in payload.get('familias') or []:
            if isinstance(fam, str) and fam.strip():
                name = fam.strip()
                if name not in cat_by_name:
                    cat = self.env['product.category'].with_context(**no_track).create({'name': name})
                    cat_by_name[name] = cat
                self._ensure_legacy_xml(company, 'category', name, 'product.category', cat_by_name[name].id)

        # 2. Products (productos)
        prod_by_legacy = {}
        for item in payload.get('productos') or []:
            lid = str(item.get('id', '')).strip()
            name = (item.get('nombre') or '').strip()
            if not lid or not name:
                continue
            es_unidad = bool(item.get('esUnidad'))
            has_real = 'costoReal' in item and item.get('costoReal') is not None
            costo_real = _finite_float(item.get('costoReal'), 0.0) if has_real else 0.0
            costo = _finite_float(item.get('costo'), 0.0)
            std_price = costo_real if has_real else costo
            fam_name = (item.get('familia') or '').strip()
            if fam_name and fam_name not in cat_by_name:
                cat_by_name[fam_name] = self.env['product.category'].with_context(**no_track).create({'name': fam_name})

            rec = self._find_legacy_record(company, 'product', lid, 'product.template')
            vals = {
                'name': name,
                'description': item.get('descripcion') or False,
                'standard_price': std_price,
                'marjav_legacy_id': lid,
                'marjav_es_unidad': es_unidad,
                'marjav_has_costo_real': has_real,
                'marjav_costo_real': costo_real,
                'marjav_costo_pwa': costo if has_real else 0.0,
                'uom_id': uom_unit if es_unidad else uom_kg,
            }
            if fam_name:
                vals['categ_id'] = cat_by_name[fam_name].id
            if rec:
                rec.with_company(company).with_context(**no_track).write(vals)
            else:
                _xml, digest = self._legacy_xml_name(company, 'product', lid)
                vals.update({
                    'type': 'consu',
                    'is_storable': True,
                    'company_id': company.id,
                    'sale_ok': False,
                    'list_price': 0.0,
                    'default_code': 'MJ-' + digest[:16].upper(),
                    'taxes_id': [(5, 0, 0)],
                    'supplier_taxes_id': [(5, 0, 0)],
                })
                rec = self.env['product.template'].with_company(company).with_context(**no_track).create(vals)
            self._ensure_legacy_xml(company, 'product', lid, 'product.template', rec.id)
            prod_by_legacy[lid] = rec

        # 3. Clients (clientes)
        partner_by_legacy = {}
        for item in payload.get('clientes') or []:
            lid = str(item.get('id', '')).strip()
            name = (item.get('nombre') or '').strip()
            if not lid or not name:
                continue
            rec = self._find_legacy_record(company, 'contact', lid, 'res.partner')
            vals = {
                'name': name,
                'phone': item.get('telefono') or False,
                'street': item.get('domicilio') or False,
                'marjav_legacy_id': lid,
                'marjav_zona': item.get('zona') or '',
                'marjav_deuda': _finite_float(item.get('deuda'), 0.0),
                'marjav_ultima_visita': item.get('ultimaVisita') or False,
                'marjav_ocultos_json': item.get('ocultos') or [],
            }
            if rec:
                rec.with_company(company).with_context(**no_track).write(vals)
            else:
                vals.update({'company_id': company.id, 'customer_rank': 1})
                rec = self.env['res.partner'].with_company(company).with_context(**no_track).create(vals)
            self._ensure_legacy_xml(company, 'contact', lid, 'res.partner', rec.id)
            partner_by_legacy[lid] = rec

        # 4. Pricelists (listas) + manual prices/presentations
        Pricelist = self.env['marjav.pricelist'].with_company(company)
        existing_lists = {r.legacy_id: r for r in Pricelist.search([('company_id', '=', company.id)])}
        seen_lists = set()
        currency_ars = self.env.ref('base.ARS', raise_if_not_found=False) or company.currency_id
        for item in payload.get('listas') or []:
            lid = str(item.get('id', '')).strip()
            name = (item.get('nombre') or '').strip()
            if not lid or not name:
                continue
            seen_lists.add(lid)
            vals = {
                'company_id': company.id,
                'legacy_id': lid,
                'name': name,
                'margen': _finite_float(item.get('margen'), 0.0),
                'sugerido_pct': _finite_float(item.get('sugeridoPct'), 0.0),
                'columnas_json': item.get('columnas') or [],
                'nombres_cols_json': item.get('nombresCols') or {},
                'costos_envase_json': item.get('costosEnvase') or {},
                'ocultos_json': item.get('ocultos') or [],
                'celdas_ocultas_json': item.get('celdasOcultas') or [],
            }
            if lid in existing_lists:
                rec = existing_lists[lid]
                rec.write(vals)
                if rec.odoo_pricelist_id and rec.odoo_pricelist_id.name != name:
                    rec.odoo_pricelist_id.write({'name': name})
            else:
                odoo_pl = self.env['product.pricelist'].with_company(company).create({
                    'name': name,
                    'company_id': company.id,
                    'currency_id': currency_ars.id,
                })
                vals['odoo_pricelist_id'] = odoo_pl.id
                Pricelist.create(vals)
        for lid, rec in existing_lists.items():
            if lid not in seen_lists:
                rec.unlink()

        self._sync_kv_model('marjav.manual.price', company, payload.get('precios_manuales') or {}, 'price', lambda v: _finite_float(v, 0.0))
        self._sync_kv_model('marjav.manual.pres', company, payload.get('pres_manuales') or {}, 'label', lambda v: str(v))

        # 5. Consignment stock & pending counts
        Stock = self.env['marjav.consignment.stock'].with_company(company)
        existing_stock = {(r.legacy_client_id, r.legacy_product_id): r for r in Stock.search([('company_id', '=', company.id)])}
        seen_stock = set()
        for cid, products_map in (payload.get('stock_consignacion') or {}).items():
            if not isinstance(products_map, dict):
                continue
            cid_str = str(cid)
            partner = partner_by_legacy.get(cid_str)
            for pid, raw_entry in products_map.items():
                pid_str = str(pid)
                if isinstance(raw_entry, dict):
                    qty = _finite_float(raw_entry.get('cant'), 0.0)
                    pv = _finite_float(raw_entry.get('pV'), 0.0)
                else:
                    qty = _finite_float(raw_entry, 0.0)
                    pv = 0.0
                key = (cid_str, pid_str)
                seen_stock.add(key)
                prod = prod_by_legacy.get(pid_str)
                vals = {
                    'company_id': company.id,
                    'partner_id': partner.id if partner else False,
                    'product_id': prod.id if prod else False,
                    'legacy_client_id': cid_str,
                    'legacy_product_id': pid_str,
                    'quantity': qty,
                    'pv': pv,
                }
                if key in existing_stock:
                    existing_stock[key].write(vals)
                else:
                    Stock.create(vals)
        for key, rec in existing_stock.items():
            if key not in seen_stock:
                rec.unlink()

        Pending = self.env['marjav.consignment.pending'].with_company(company)
        existing_pending = {r.legacy_client_id: r for r in Pending.search([('company_id', '=', company.id)])}
        seen_pending = set()
        for cid, raw_p in (payload.get('conteos_pendientes') or {}).items():
            if not isinstance(raw_p, dict):
                continue
            cid_str = str(cid)
            seen_pending.add(cid_str)
            partner = partner_by_legacy.get(cid_str)
            vals = {
                'company_id': company.id,
                'partner_id': partner.id if partner else False,
                'legacy_client_id': cid_str,
                'fecha': raw_p.get('fecha') or '',
                'total_vendido': _finite_float(raw_p.get('totalVendido'), 0.0),
                'items_json': raw_p.get('items') or {},
            }
            if cid_str in existing_pending:
                existing_pending[cid_str].write(vals)
            else:
                Pending.create(vals)
        for cid_str, rec in existing_pending.items():
            if cid_str not in seen_pending:
                rec.unlink()

        # 6. Sales, consignment history, expenses
        partner_by_name = {p.name.strip().lower(): p for p in partner_by_legacy.values()}
        self._sync_collection(
            'marjav.sale', company, payload.get('ventas') or [],
            lambda item: {
                'partner_id': partner_by_name.get((item.get('cliente') or '').strip().lower()).id
                if partner_by_name.get((item.get('cliente') or '').strip().lower()) else False,
                'cliente_nombre': item.get('cliente') or '',
                'fecha': item.get('fecha') or '',
                'subtotal': _finite_float(item.get('subtotal'), 0.0),
                'ajuste': _finite_float(item.get('ajuste'), 0.0),
                'total': _finite_float(item.get('total'), 0.0),
                'pago': _finite_float(item.get('pago'), 0.0),
                'estado': item.get('estado') or '',
                'medio_pago': item.get('medioPago') or '',
                'items_json': item.get('items') or [],
                'extra_json': {k: v for k, v in item.items() if k not in {
                    'id', 'cliente', 'fecha', 'subtotal', 'ajuste', 'total', 'pago', 'estado', 'medioPago', 'items',
                }},
            },
        )
        self._sync_collection(
            'marjav.consignment.history', company, payload.get('historial_consignacion') or [],
            lambda item: {
                'partner_id': partner_by_legacy.get(str(item.get('clienteId', ''))).id
                if partner_by_legacy.get(str(item.get('clienteId', ''))) else False,
                'legacy_client_id': str(item.get('clienteId') or ''),
                'fecha': item.get('fecha') or '',
                'tipo': item.get('tipo') or '',
                'vendido_total': _finite_float(item.get('vendidoTotal'), 0.0),
                'cobrado': _finite_float(item.get('cobrado'), 0.0),
                'debe_generado': _finite_float(item.get('debeGenerado'), 0.0),
                'planilla_json': item.get('planilla') or [],
                'extra_json': {k: v for k, v in item.items() if k not in {
                    'id', 'clienteId', 'fecha', 'tipo', 'vendidoTotal', 'cobrado', 'debeGenerado', 'planilla',
                }},
            },
        )
        self._sync_collection(
            'marjav.expense', company, payload.get('gastos') or [],
            lambda item: {
                'fecha': item.get('fecha') or '',
                'tipo': item.get('tipo') or '',
                'categoria': item.get('categoria') or '',
                'descripcion': item.get('descripcion') or '',
                'monto': _finite_float(item.get('monto'), 0.0),
                'medio_pago': item.get('medioPago') or '',
                'extra_json': {k: v for k, v in item.items() if k not in {
                    'id', 'fecha', 'tipo', 'categoria', 'descripcion', 'monto', 'medioPago',
                }},
            },
        )

        # 7. Ledger config
        cfg = self.search([('company_id', '=', company.id)], limit=1)
        cfg_vals = {
            'company_id': company.id,
            'saldo_inicial_efectivo': _finite_float(payload.get('saldoInicialEfectivo'), 0.0),
            'saldo_inicial_cuenta': _finite_float(payload.get('saldoInicialCuenta'), 0.0),
        }
        if source_update_time:
            cfg_vals['source_update_time'] = str(source_update_time)
        if cfg:
            cfg.write(cfg_vals)
        else:
            self.create(cfg_vals)

        # 8. Sync sales to native sale.order (draft/read-only history, no pickings/invoices)
        self._sync_sales_to_odoo(company)
        return True

    @api.model
    def _parse_marjav_datetime(self, raw):
        if not raw or not isinstance(raw, str):
            return fields.Datetime.now()
        s = raw.strip()
        for fmt in ('%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d', '%d/%m/%Y %H:%M', '%d/%m/%Y'):
            try:
                return datetime.strptime(s[:len(fmt) + 2].rstrip('Z'), fmt)
            except ValueError:
                continue
        try:
            return datetime.fromisoformat(s.replace('Z', '+00:00')).replace(tzinfo=None)
        except ValueError:
            return fields.Datetime.now()

    @api.model
    def _sync_sales_to_odoo(self, company):
        """Mirror all marjav.sale records into read-only draft sale.order records."""
        company = company or self.env.company
        no_track = {'tracking_disable': True, 'mail_notrack': True, 'mail_create_nosubscribe': True}
        SaleOrder = self.env['sale.order'].with_company(company).with_context(**no_track)
        Partner = self.env['res.partner'].with_company(company).with_context(**no_track)
        Product = self.env['product.product'].with_company(company).with_context(**no_track)

        fallback_partner = Partner.search([
            ('company_id', '=', company.id),
            ('name', '=', 'Cliente ocasional MarJav'),
        ], limit=1)
        if not fallback_partner:
            fallback_partner = Partner.create({
                'name': 'Cliente ocasional MarJav',
                'company_id': company.id,
                'customer_rank': 1,
            })

        fallback_tmpl = self.env['product.template'].with_company(company).with_context(**no_track).search([
            ('company_id', '=', company.id),
            ('default_code', '=', 'MJ-ITEM-HIST'),
        ], limit=1)
        if not fallback_tmpl:
            fallback_tmpl = self.env['product.template'].with_company(company).with_context(**no_track).create({
                'name': 'Ítem MarJav',
                'type': 'service',
                'company_id': company.id,
                'sale_ok': True,
                'purchase_ok': False,
                'list_price': 0.0,
                'default_code': 'MJ-ITEM-HIST',
                'taxes_id': [(5, 0, 0)],
                'supplier_taxes_id': [(5, 0, 0)],
            })
        fallback_prod = fallback_tmpl.product_variant_id

        prod_by_legacy = {}
        prod_by_name = {}
        for prod in Product.search([('company_id', 'in', [False, company.id])]):
            if prod.product_tmpl_id.marjav_legacy_id:
                prod_by_legacy[prod.product_tmpl_id.marjav_legacy_id] = prod
            if prod.name:
                prod_by_name[prod.name.strip().lower()] = prod

        partner_by_name = {
            p.name.strip().lower(): p
            for p in Partner.search([('company_id', '=', company.id), ('name', '!=', False)])
        }

        existing_orders = {
            o.marjav_legacy_id: o
            for o in SaleOrder.search([('company_id', '=', company.id), ('marjav_legacy_id', '!=', False)])
        }

        marjav_sales = self.env['marjav.sale'].with_company(company).search([('company_id', '=', company.id)], order='id')
        seen_ids = set()
        for ms in marjav_sales:
            seen_ids.add(ms.legacy_id)
            partner = ms.partner_id
            if not partner and ms.cliente_nombre:
                key = ms.cliente_nombre.strip().lower()
                partner = partner_by_name.get(key)
                if not partner:
                    partner = Partner.create({'name': ms.cliente_nombre.strip(), 'company_id': company.id, 'customer_rank': 1})
                    partner_by_name[key] = partner
            if not partner:
                partner = fallback_partner

            line_cmds = [(5, 0, 0)]
            for it in (ms.items_json or []):
                if not isinstance(it, dict):
                    continue
                qty = _finite_float(it.get('cant'), 0.0)
                if qty <= 0:
                    qty = 1.0
                unit_price = _finite_float(it.get('unitario'), 0.0)
                if unit_price == 0.0 and it.get('subtotal'):
                    unit_price = _finite_float(it.get('subtotal'), 0.0) / qty
                it_name = (it.get('nombre') or 'Ítem').strip()
                prod = prod_by_legacy.get(str(it.get('id', '')).strip()) or prod_by_name.get(it_name.lower()) or fallback_prod
                line_cmds.append((0, 0, {
                    'product_id': prod.id,
                    'name': it_name,
                    'product_uom_qty': qty,
                    'price_unit': unit_price,
                    'tax_ids': [(5, 0, 0)],
                }))
            if ms.ajuste:
                line_cmds.append((0, 0, {
                    'product_id': fallback_prod.id,
                    'name': 'Ajuste / Descuento / Envío',
                    'product_uom_qty': 1.0,
                    'price_unit': ms.ajuste,
                    'tax_ids': [(5, 0, 0)],
                }))

            order_vals = {
                'company_id': company.id,
                'partner_id': partner.id,
                'date_order': fields.Datetime.to_string(self._parse_marjav_datetime(ms.fecha)),
                'client_order_ref': 'MJ-' + ms.legacy_id,
                'marjav_legacy_id': ms.legacy_id,
                'marjav_estado': ms.estado or '',
                'note': f"Medio de pago: {ms.medio_pago or '-'} | Pago registrado: {ms.pago}",
                'order_line': line_cmds,
            }
            order = ms.odoo_order_id or existing_orders.get(ms.legacy_id)
            if order and order.exists():
                if order.state == 'draft':
                    order.write(order_vals)
            else:
                order = SaleOrder.create(order_vals)
            if ms.odoo_order_id != order:
                ms.odoo_order_id = order.id

        for lid, order in existing_orders.items():
            if lid not in seen_ids and order.state == 'draft':
                order.unlink()
        return True

    @api.model
    def _sync_kv_model(self, model_name, company, mapping, value_field, coerce):
        Model = self.env[model_name].with_company(company)
        existing = {r.key: r for r in Model.search([('company_id', '=', company.id)])}
        seen = set()
        for raw_key, raw_val in mapping.items():
            key = str(raw_key)
            seen.add(key)
            val = coerce(raw_val)
            if key in existing:
                if existing[key][value_field] != val:
                    existing[key].write({value_field: val})
            else:
                Model.create({'company_id': company.id, 'key': key, value_field: val})
        for key, rec in existing.items():
            if key not in seen:
                rec.unlink()

    @api.model
    def _sync_collection(self, model_name, company, items, build_vals):
        Model = self.env[model_name].with_company(company)
        existing = {r.legacy_id: r for r in Model.search([('company_id', '=', company.id)])}
        seen = set()
        for item in items:
            if not isinstance(item, dict):
                continue
            lid = str(item.get('id', '')).strip()
            if not lid:
                continue
            seen.add(lid)
            vals = build_vals(item)
            vals['company_id'] = company.id
            vals['legacy_id'] = lid
            if lid in existing:
                existing[lid].write(vals)
            else:
                Model.create(vals)
        for lid, rec in existing.items():
            if lid not in seen:
                rec.unlink()
