"""Authenticated PWA state API and app host for MarJav."""

import json
import mimetypes
from pathlib import Path

from werkzeug.utils import redirect

from odoo import http
from odoo.http import request

ALLOWED_APP_ASSETS = {
    'index.html',
    'modulo1-importar-precios.js',
    'modulo1-listas.js',
    'modulo4-gastos.js',
    'manifest.json',
    'sw.js',
    'icon-192.png',
    'icon-512.png',
}

APP_STATIC_DIR = Path(__file__).resolve().parent.parent / 'static' / 'app'


class MarJavPwaController(http.Controller):
    @http.route('/marjav/api/state', type='http', auth='user', methods=['GET'], readonly=True)
    def get_state(self):
        ledger = request.env['marjav.ledger.config'].with_company(request.env.company)
        state = ledger.export_pwa_state(request.env.company)
        response = request.make_json_response({
            'ok': True,
            'csrf_token': request.csrf_token(),
            'user': request.env.user.name,
            'company': request.env.company.name,
            'state': state,
        })
        response.headers['Cache-Control'] = 'no-store'
        return response

    @http.route('/marjav/api/state', type='http', auth='user', methods=['POST'], csrf=False)
    def save_state(self):
        token = request.httprequest.headers.get('X-CSRF-Token', '')
        if not request.validate_csrf(token):
            return request.make_json_response({'ok': False, 'error': 'Token CSRF inválido.'}, status=403)
        try:
            payload = json.loads(request.httprequest.get_data(as_text=True) or '{}')
        except ValueError:
            return request.make_json_response({'ok': False, 'error': 'JSON inválido.'}, status=400)
        state_data = payload.get('state') if isinstance(payload, dict) and 'state' in payload else payload
        if not isinstance(state_data, dict):
            return request.make_json_response({'ok': False, 'error': 'Estado inválido.'}, status=400)
        ledger = request.env['marjav.ledger.config'].with_company(request.env.company)
        ledger.sync_pwa_state(request.env.company, state_data)
        response = request.make_json_response({'ok': True})
        response.headers['Cache-Control'] = 'no-store'
        return response

    @http.route('/marjav/app', type='http', auth='user', methods=['GET'], readonly=True)
    def app_root_redirect(self):
        return redirect('/marjav/app/')

    @http.route(['/marjav/app/', '/marjav/app/index.html'], type='http', auth='user', methods=['GET'], readonly=True)
    def serve_app_index(self):
        return self._serve_asset_file('index.html')

    @http.route('/marjav/app/<string:asset>', type='http', auth='public', methods=['GET'], readonly=True)
    def serve_app_asset(self, asset):
        if asset not in ALLOWED_APP_ASSETS:
            return request.not_found()
        if asset == 'index.html' and request.env.user._is_public():
            return redirect('/web/login?redirect=/marjav/app/')
        return self._serve_asset_file(asset)

    def _serve_asset_file(self, asset):
        file_path = APP_STATIC_DIR / asset
        if not file_path.is_file():
            return request.not_found()
        content = file_path.read_bytes()
        mime_type, _ = mimetypes.guess_type(asset)
        headers = [('Content-Type', mime_type or 'application/octet-stream')]
        if asset in ('index.html', 'sw.js') or asset.endswith('.js'):
            headers.append(('Cache-Control', 'no-store'))
        return request.make_response(content, headers=headers)
