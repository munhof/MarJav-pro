import io
import math
import secrets
import base64
from odoo import api, fields, models, Command
from odoo.exceptions import AccessError, UserError, ValidationError
from ..barcodes import validate_ean13, barcode_bars
from ..design import validate_design, render_brand_row, load_logo

DESIGN_FIELDS = ('logo_image', 'logo_width_mm', 'logo_height_mm', 'date_font_mm',
                 'barcode_height_mm', 'spacing_mm', 'show_barcode_text', 'product_font_mm')


class LabelBatch(models.Model):
    _name = 'marjav.label.batch'
    _description = 'Etiquetas NIIMBOT MarJav'
    _order = 'id desc'
    _check_company_auto = True

    name = fields.Char(default='Etiquetas NIIMBOT', required=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company, required=True)
    line_ids = fields.One2many('marjav.label.line', 'batch_id', copy=True)
    order_ids = fields.Many2many('sale.order', string='Pedidos de origen', readonly=True, check_company=True)
    columns = fields.Selection([('2', 'Dos de 22 mm'), ('1', 'Una de ancho completo')], default='2', required=True)
    gap_mm = fields.Float('Separación central (mm)', default=2)
    state = fields.Selection([('draft', 'Preparación'), ('ready', 'Lista para imprimir'),
                              ('sending', 'Envío iniciado'), ('sent', 'Confirmada por dispositivo'),
                              ('unknown', 'Resultado desconocido')], default='draft', readonly=True)
    snapshot = fields.Json(readonly=True, copy=False)
    print_token = fields.Char(readonly=True, copy=False)
    label_count = fields.Integer(compute='_compute_counts')
    row_count = fields.Integer(compute='_compute_counts')
    reprint_of_id = fields.Many2one('marjav.label.batch', readonly=True, copy=False)
    printed_at = fields.Datetime(readonly=True, copy=False)
    logo_image = fields.Image('Logo', max_width=512, max_height=512, attachment=False,
                              default=lambda self: self.env.company.with_context(bin_size=False).logo)
    label_date = fields.Date('Fecha de impresión / embolsado', default=fields.Date.context_today, required=True,
                            help='Comienza con la fecha de hoy. Ajustala si corresponde a otro día de embolsado. No es vencimiento.')
    expiry_date = fields.Date('Vencimiento común', help='Ingresar una fecha real. Cada línea puede indicar otro vencimiento. No se calcula automáticamente.')
    product_font_mm = fields.Float('Tamaño del nombre (mm)', default=2, required=True)
    logo_width_mm = fields.Float('Ancho máximo del logo (mm)', default=6, required=True)
    logo_height_mm = fields.Float('Alto del logo (mm)', default=6, required=True)
    date_font_mm = fields.Float('Tamaño de fecha (mm)', default=1.5, required=True)
    barcode_height_mm = fields.Float('Alto de barras (mm)', default=6, required=True)
    spacing_mm = fields.Float('Espacio vertical (mm)', default=0.5, required=True)
    show_barcode_text = fields.Boolean('Mostrar número debajo de las barras', default=True)
    preview_image = fields.Binary('Vista previa', compute='_compute_preview')
    preview_html = fields.Html('Vista previa del diseño', compute='_compute_preview', sanitize=False)
    design_error = fields.Char('Revisar diseño', compute='_compute_preview')

    def _design_values(self):
        self.ensure_one()
        logo = self.with_context(bin_size=False).logo_image
        return {'logo': logo.decode('ascii') if isinstance(logo, bytes) else logo or False,
                'date': fields.Date.to_string(self.expiry_date),
                'ean13_style': 'standard',
                'template': 'reference', 'date_kind': 'expiry',
                **{name: self[name] for name in DESIGN_FIELDS if name != 'logo_image'}}

    @api.constrains('logo_image', 'logo_width_mm', 'logo_height_mm', 'date_font_mm', 'barcode_height_mm',
                    'spacing_mm', 'show_barcode_text', 'expiry_date', 'columns', 'product_font_mm')
    def _check_design(self):
        for batch in self:
            try:
                values = batch._design_values()
                validate_design(values, 22 if batch.columns == '2' else 46)
                load_logo(values['logo'])
            except ValueError as exc: raise ValidationError(str(exc)) from exc

    @api.depends('logo_image', 'logo_width_mm', 'logo_height_mm', 'date_font_mm', 'barcode_height_mm',
                 'spacing_mm', 'show_barcode_text', 'expiry_date', 'product_font_mm', 'columns', 'gap_mm', 'snapshot', 'state',
                 'line_ids.product_id.barcode', 'line_ids.product_id.name', 'line_ids.expiry_date', 'line_ids.proposed_barcode', 'line_ids.quantity')
    def _compute_preview(self):
        for batch in self:
            batch.preview_image = False
            batch.preview_html = False
            batch.design_error = False
            try:
                if batch.snapshot:
                    png = batch.render_row(0)
                else:
                    labels = []
                    for line in batch.line_ids:
                        if not line.product_id: continue
                        code = validate_ean13(line.proposed_barcode or line.product_id.barcode)
                        labels.extend([{'barcode': code, 'bars': barcode_bars(code), 'name': line.product_id.name,
                                        'date': fields.Date.to_string(line.expiry_date or batch.expiry_date)}]
                                      * min(max(1, line.quantity), int(batch.columns) - len(labels)))
                        if len(labels) == int(batch.columns): break
                    if not labels:
                        batch.design_error = 'Seleccioná un producto con código EAN-13 para ver el diseño.'
                        continue
                    png = render_brand_row(labels, batch._layout_values())
                encoded = base64.b64encode(png)
                batch.preview_image = encoded
                batch.preview_html = '<img alt="Primera fila de etiquetas" style="width:100%;max-width:768px;height:auto;image-rendering:pixelated;border:1px solid #aaa" src="data:image/png;base64,' + encoded.decode('ascii') + '"/>'
            except (ValueError, UserError) as exc:
                batch.design_error = str(exc)

    def _layout_values(self):
        self.ensure_one()
        return {'paper_width_mm': 50, 'height_mm': 20, 'cell_width_mm': 22 if self.columns == '2' else 46,
                'columns': int(self.columns), 'gap_mm': self.gap_mm if self.columns == '2' else 0,
                'dpi': 203, 'width_px': 384, 'height_px': 160, 'design': self._design_values()}

    def action_save_design_defaults(self):
        self.ensure_one()
        self.check_access('write')
        if not self.env.user.has_group('base.group_system'): raise AccessError('Requiere administración.')
        self._check_design()
        for name in DESIGN_FIELDS + ('columns', 'gap_mm'):
            value = self.with_context(bin_size=False)[name]
            if isinstance(value, bytes): value = value.decode('ascii')
            self.env['ir.default'].set(self._name, name, value, company_id=self.company_id.id)
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'title': 'Diseño guardado', 'message': 'Se usará en nuevos trabajos. El vencimiento se ingresa en cada trabajo o producto.',
            'type': 'success', 'sticky': False}}

    def action_edit_design(self):
        self.ensure_one()
        self.check_access('read')
        if self.state == 'sending': raise UserError('Comprobá primero el resultado del envío.')
        values = {name: self.with_context(bin_size=False)[name] for name in DESIGN_FIELDS}
        values.update({'name': self.name + ' — editar diseño', 'company_id': self.company_id.id,
            'columns': self.columns, 'gap_mm': self.gap_mm, 'label_date': self.label_date, 'expiry_date': self.expiry_date,
            'order_ids': [Command.set(self.order_ids.ids)],
            'line_ids': [Command.create({'product_id': line.product_id.id, 'quantity': line.quantity,
                                        'source_quantity': line.source_quantity, 'expiry_date': line.expiry_date}) for line in self.line_ids]})
        return self.create(values).get_formview_action()

    @api.depends('line_ids.quantity', 'columns', 'snapshot')
    def _compute_counts(self):
        for batch in self:
            batch.label_count = sum(max(0, line.quantity) for line in batch.line_ids)
            batch.row_count = math.ceil(batch.label_count / int(batch.columns))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if any(key in vals for key in ('snapshot', 'print_token', 'printed_at')) or vals.get('state', 'draft') != 'draft':
                raise UserError('El trabajo debe comenzar en preparación.')
            if vals.get('company_id', self.env.company.id) not in self.env.companies.ids:
                raise UserError('Empresa fuera del contexto autorizado.')
        return super().create(vals_list)

    def write(self, vals):
        if 'company_id' in vals and vals['company_id'] not in self.env.companies.ids:
            raise UserError('Empresa no autorizada.')
        if {'state', 'snapshot', 'print_token', 'printed_at'} & vals.keys():
            raise UserError('El estado de impresión se cambia mediante sus acciones.')
        if any(batch.state != 'draft' for batch in self) and set(vals) - {'name'}:
            raise UserError('El contenido preparado es inmutable. Crear una reimpresión o un trabajo nuevo.')
        return super().write(vals)

    @api.model
    def from_products(self, products):
        products.check_access('read')
        if products._name == 'product.template': products = products.product_variant_ids
        if not products or products._name != 'product.product': raise UserError('Seleccionar productos.')
        return self.create({'line_ids': [Command.create({'product_id': product.id, 'quantity': 1}) for product in products]})

    @api.model
    def from_orders(self, orders):
        orders.check_access('read')
        if not orders or len(orders.company_id) != 1: raise UserError('Seleccionar pedidos de una sola empresa.')
        if orders.filtered(lambda order: order.state == 'cancel'): raise UserError('No se imprimen pedidos cancelados.')
        unit = self.env.ref('uom.product_uom_unit')
        lines = []
        for line in orders.order_line:
            if line.display_type or not line.product_id or line.product_id.type == 'service' or line.product_uom_qty <= 0: continue
            qty = line.product_uom_qty
            counted = line.product_id.uom_id._has_common_reference(unit)
            product_qty = line.product_uom_id._compute_quantity(qty, line.product_id.uom_id, round=False)
            quantity = int(round(product_qty)) if counted and abs(product_qty - round(product_qty)) < 1e-8 else 0
            lines.append(Command.create({'product_id': line.product_id.id, 'quantity': quantity,
                                         'source_quantity': f'{qty:g} {line.product_uom_id.name}'}))
        if not lines: raise UserError('El pedido no contiene productos físicos con cantidad positiva.')
        return self.create({'name': 'Etiquetas — ' + ', '.join(orders.mapped('name')),
                            'company_id': orders.company_id.id,
                            'order_ids': [Command.set(orders.ids)], 'line_ids': lines})

    def action_prepare(self):
        self.ensure_one()
        self.check_access('write')
        self.lock_for_update()
        if self.state != 'draft': return self.action_preview()
        if not self.line_ids or not 1 <= sum(self.line_ids.mapped('quantity')) <= 1000:
            raise UserError('Indicar entre 1 y 1000 etiquetas en total.')
        if not 0 <= self.gap_mm <= 6: raise UserError('La separación debe estar entre 0 y 6 mm.')
        self.order_ids.check_access('read')
        assigning = self.line_ids.filtered('proposed_barcode').product_id
        if assigning:
            assigning.check_access('write')
            assigning.lock_for_update()
            assigning.invalidate_recordset(['barcode'])
        labels, proposed = [], {}
        for line in self.line_ids:
            line.product_id.check_access('read')
            if line.quantity <= 0: raise UserError('Confirmar una cantidad entera de etiquetas para cada línea, especialmente en kg.')
            code = line.proposed_barcode or line.product_id.barcode
            try: validate_ean13(code)
            except ValueError as exc: raise UserError(f'{line.product_id.display_name}: {exc}') from exc
            if line.product_id.barcode and code != line.product_id.barcode:
                raise UserError('El producto ya tiene otro código; revisar su ficha antes de reemplazarlo.')
            if code in proposed and proposed[code] != line.product_id.id:
                raise UserError('El mismo código no puede asignarse a dos productos.')
            other = self.env['product.product'].with_context(active_test=False).search([
                ('barcode', '=', code), ('id', '!=', line.product_id.id),
                ('company_id', 'in', [False, self.company_id.id])], limit=1)
            if other: raise UserError('El código ya pertenece a otro producto.')
            proposed[code] = line.product_id.id
            expiry = line.expiry_date or self.expiry_date
            if not expiry: raise UserError(f'Indicá el vencimiento de {line.product_id.display_name}.')
            labels.append({'product_id': line.product_id.id, 'name': line.product_id.name,
                           'barcode': code, 'quantity': line.quantity, 'bars': barcode_bars(code),
                           'date': fields.Date.to_string(expiry)})
        for line, label in zip(self.line_ids, labels):
            if not line.product_id.barcode: line.product_id.write({'barcode': label['barcode']})
        self._check_design()
        snapshot = {'schema_version': 3, 'labels': labels, 'layout': self._layout_values()}
        super(LabelBatch, self).write({'snapshot': snapshot, 'state': 'ready'})
        return self.action_preview()

    def action_preview(self):
        self.ensure_one()
        if not self.snapshot: raise UserError('Preparar el trabajo primero.')
        return {'type': 'ir.actions.act_url', 'url': f'/marjav/labels/{self.id}', 'target': 'new'}

    def _rows(self):
        self.ensure_one()
        if not self.snapshot: raise UserError('El trabajo no está preparado.')
        expanded = [dict(label) for label in self.snapshot['labels'] for _ in range(label['quantity'])]
        cols = self.snapshot['layout']['columns']
        rows = [expanded[i:i + cols] for i in range(0, len(expanded), cols)]
        if rows and len(rows[-1]) < cols: rows[-1] += [None] * (cols - len(rows[-1]))
        return rows

    def render_row(self, index):
        from PIL import Image, ImageDraw, ImageFont
        from pathlib import Path
        rows = self._rows()
        if index < 0 or index >= len(rows): raise UserError('Fila inexistente.')
        if 'design' in self.snapshot['layout']:
            return render_brand_row(rows[index], self.snapshot['layout'])
        layout = self.snapshot['layout']; scale = 203 / 25.4
        image = Image.new('RGB', (384, 160), 'white'); draw = ImageDraw.Draw(image)
        font_path = Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
        font = ImageFont.truetype(str(font_path), 12) if font_path.exists() else ImageFont.load_default()
        cell_width = round(layout['cell_width_mm'] * scale)
        total = layout['columns'] * layout['cell_width_mm'] + (layout['columns'] - 1) * layout['gap_mm']
        for column, label in enumerate(rows[index]):
            if label is None: continue
            x = round(((50 - total) / 2 + column * (layout['cell_width_mm'] + layout['gap_mm'])) * scale - 8)
            left = x
            x = max(0, left)
            width = min(384, left + cell_width) - x
            words = label['name'].split(); lines = []; current = ''
            for word in words:
                candidate = (current + ' ' + word).strip()
                if draw.textlength(candidate, font=font) <= width - 8: current = candidate
                else:
                    if current: lines.append(current)
                    current = word
            if current: lines.append(current)
            for n, text in enumerate(lines[:2]):
                while draw.textlength(text, font=font) > width - 8: text = text[:-1]
                draw.text((x + (width - draw.textlength(text, font=font)) / 2, 7 + 15*n), text, fill='black', font=font)
            module = max(1, (width - 8) // 113)
            origin = x + (width - 113*module)//2
            for start, length in label['bars']:
                draw.rectangle((origin + start*module, 46, origin + (start+length)*module-1, 127), fill='black')
            text = label['barcode']
            draw.text((x + (width-draw.textlength(text,font=font))/2, 136), text, fill='black', font=font)
        buffer = io.BytesIO(); image.save(buffer, 'PNG', dpi=(203,203))
        return buffer.getvalue()

    def begin_print(self):
        self.ensure_one(); self.check_access('write'); self.lock_for_update(); self.invalidate_recordset()
        if self.state != 'ready': raise UserError('El trabajo ya se inició. No se reenvía automáticamente.')
        token = secrets.token_urlsafe(32)
        super(LabelBatch, self).write({'state': 'sending', 'print_token': token})
        return token

    def finish_print(self, token, result):
        self.ensure_one(); self.check_access('write'); self.lock_for_update(); self.invalidate_recordset()
        if not self.print_token or not secrets.compare_digest(self.print_token, token or ''):
            raise UserError('La confirmación no pertenece a este envío.')
        if self.state == 'sent': return self.state
        if self.state != 'sending' or result not in ('sent', 'unknown'): raise UserError('Confirmación inválida.')
        super(LabelBatch, self).write({'state': result, 'printed_at': fields.Datetime.now() if result == 'sent' else False})
        return self.state

    def action_mark_unknown(self):
        for batch in self:
            batch.check_access('write'); batch.lock_for_update(); batch.invalidate_recordset()
            if batch.state != 'sending': raise UserError('Solo para envíos cuyo resultado no se conoce.')
            super(LabelBatch, batch).write({'state': 'unknown'})

    def action_reprint(self):
        self.ensure_one(); self.check_access('read')
        if self.state not in ('sent', 'unknown'): raise UserError('Comprobar el resultado del envío antes de reimprimir.')
        copy = self.create({'name': self.name + ' — reimpresión', 'company_id': self.company_id.id,
                            'columns': self.columns, 'gap_mm': self.gap_mm, 'reprint_of_id': self.id,
                            'label_date': self.label_date,
                            'expiry_date': self.expiry_date,
                            **{name: self.with_context(bin_size=False)[name] for name in DESIGN_FIELDS},
                            'line_ids': [Command.create({'product_id': line.product_id.id, 'quantity': line.quantity,
                                                       'expiry_date': line.expiry_date}) for line in self.line_ids]})
        super(LabelBatch, copy).write({'state': 'ready', 'snapshot': self.snapshot})
        return copy.get_formview_action()


class LabelLine(models.Model):
    _name = 'marjav.label.line'
    _description = 'Producto y cantidad de etiquetas'
    _check_company_auto = True
    batch_id = fields.Many2one('marjav.label.batch', required=True, ondelete='cascade')
    company_id = fields.Many2one(related='batch_id.company_id', store=True)
    product_id = fields.Many2one('product.product', required=True, check_company=True)
    quantity = fields.Integer('Etiquetas', default=1, required=True)
    source_quantity = fields.Char('Cantidad del pedido', readonly=True)
    barcode = fields.Char(related='product_id.barcode', readonly=True)
    proposed_barcode = fields.Char('Asignar EAN-13 si falta')
    expiry_date = fields.Date('Vencimiento del producto', help='Reemplaza el vencimiento común para esta línea.')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            batch = self.env['marjav.label.batch'].browse(vals['batch_id'])
            if batch.state != 'draft': raise UserError('El trabajo preparado es inmutable.')
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('batch_id') and self.env['marjav.label.batch'].browse(vals['batch_id']).state != 'draft':
            raise UserError('El trabajo preparado es inmutable.')
        if self.filtered(lambda line: line.batch_id.state != 'draft'): raise UserError('El trabajo preparado es inmutable.')
        return super().write(vals)

    def unlink(self):
        if self.filtered(lambda line: line.batch_id.state != 'draft'): raise UserError('El trabajo preparado es inmutable.')
        return super().unlink()


class SaleOrder(models.Model):
    _inherit = 'sale.order'
    def action_marjav_labels(self):
        return self.env['marjav.label.batch'].from_orders(self).get_formview_action()
