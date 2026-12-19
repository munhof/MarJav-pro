import io
import zipfile
from odoo import http
from odoo.http import request
from werkzeug.exceptions import NotFound, Forbidden
from ..relay import PrintRelay, RelayUnavailable


class PrintLabels(http.Controller):
    def _job(self, identifier, operation='read'):
        batch = request.env['marjav.label.batch'].browse(identifier).exists()
        if not batch: raise NotFound()
        batch.check_access(operation)
        return batch

    @http.route('/marjav/labels/<int:identifier>', type='http', auth='user', methods=['GET'], readonly=True)
    def page(self, identifier):
        batch = self._job(identifier)
        if not batch.snapshot: raise NotFound()
        return request.render('marjav_labels.print_page', {'batch': batch})

    @http.route('/marjav/labels/<int:identifier>/data', type='http', auth='user', methods=['GET'], readonly=True)
    def data(self, identifier):
        batch = self._job(identifier)
        response = request.make_json_response({'id': batch.id, 'name': batch.name, 'state': batch.state,
            'row_count': len(batch._rows()), 'label_count': sum(label['quantity'] for label in batch.snapshot['labels']),
            'layout': batch.snapshot['layout']})
        response.headers['Cache-Control'] = 'no-store'
        return response

    @http.route('/marjav/labels/<int:identifier>/row/<int:index>.png', type='http', auth='user', methods=['GET'], readonly=True)
    def image(self, identifier, index):
        return request.make_response(self._job(identifier).render_row(index),
                                     [('Content-Type', 'image/png'), ('Cache-Control', 'no-store')])

    @http.route('/marjav/labels/<int:identifier>/download', type='http', auth='user', methods=['GET'], readonly=True)
    def download(self, identifier):
        batch = self._job(identifier); stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w', zipfile.ZIP_STORED) as archive:
            for index in range(len(batch._rows())):
                archive.writestr(f'etiquetas-{batch.id}-{index+1:04}.png', batch.render_row(index))
        return request.make_response(stream.getvalue(), [('Content-Type', 'application/zip'),
            ('Content-Disposition', f'attachment; filename="etiquetas-{batch.id}.zip"'), ('Cache-Control', 'no-store')])

    @http.route('/marjav/labels/<int:identifier>/begin', type='http', auth='user', methods=['POST'], csrf=True)
    def begin(self, identifier, **post):
        return request.make_json_response({'token': self._job(identifier, 'write').begin_print()})

    @http.route('/marjav/labels/<int:identifier>/finish', type='http', auth='user', methods=['POST'], csrf=True)
    def finish(self, identifier, token='', result='', **post):
        state = self._job(identifier, 'write').finish_print(token, result)
        return request.make_json_response({'state': state})


class PcPrintRelay(http.Controller):
    def _client(self):
        if not request.env.user.has_group('base.group_user'):raise Forbidden()
        config=request.env['ir.config_parameter'].sudo()
        return PrintRelay(config.get_param('marjav_labels.relay_port','8767'),
                          config.get_param('marjav_labels.print_service_port','8765'))

    @http.route('/marjav-local/status',type='http',auth='user',methods=['GET'],readonly=True)
    def status(self):
        client=self._client()
        try:result=client.status()
        except RelayUnavailable as exc:result={'bridge':False,'mode':'odoo-relay','error':str(exc)}
        response=request.make_json_response(result)
        response.headers['Cache-Control']='no-store'
        return response

    @http.route('/marjav-local/<string:action>',type='http',auth='user',methods=['POST'],csrf=True)
    def command(self,action,**post):
        client=self._client()
        if action not in ('connect','disconnect','print','progress'):raise NotFound()
        values={}
        if action=='connect':values['address']=post.get('address','')
        if action in ('print','progress'):
            try:identifier=int(post.get('job_id',''))
            except (ValueError,TypeError):return request.make_json_response({'error':'Trabajo inválido.'},status=400)
            batch=PrintLabels()._job(identifier,'write' if action=='print' else 'read')
            if action=='print' and batch.state!='sending':
                return request.make_json_response({'error':'El trabajo debe iniciarse antes de enviarlo.'},status=400)
            values['job_id']=identifier
        try:
            result=client.command(action,values,cookie=request.httprequest.headers.get('Cookie',''))
            return request.make_json_response(result)
        except (RelayUnavailable,ValueError) as exc:
            return request.make_json_response({'error':str(exc)},status=503)
