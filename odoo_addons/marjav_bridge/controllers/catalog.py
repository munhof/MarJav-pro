from odoo import http
from odoo.exceptions import AccessError
from odoo.http import request


class MarJavCatalog(http.Controller):
    @http.route('/marjav/api/catalog', type='http', auth='user', methods=['GET'], readonly=True)
    def catalog(self, offset=0):
        if not request.env.user.has_group('base.group_system'):
            raise AccessError('Conector en revisión: acceso limitado a administradores.')
        offset = max(0, int(offset))
        domain = [('company_id', 'in', [False] + request.env.companies.ids)]
        products = request.env['product.product'].search_read(domain,
            ['name', 'default_code', 'barcode', 'uom_id', 'product_tmpl_id'],
            offset=offset, limit=100, order='id')
        response = request.make_json_response({
            'schema_version': 1, 'company': request.env.company.name,
            'products': products, 'offset': offset,
            'next_offset': offset + 100 if len(products) == 100 else None,
        })
        response.headers['Cache-Control'] = 'no-store'
        return response
