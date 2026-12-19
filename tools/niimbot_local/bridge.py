"""Loopback-only Odoo proxy and manual B1 RFCOMM printing companion."""
import argparse
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import secrets
import threading
from urllib.parse import urlsplit
from PIL import Image
from driver import PrinterConnection, paired_devices

HOP = {'connection','keep-alive','transfer-encoding','te','trailer','upgrade','proxy-authorization','proxy-authenticate'}


def check_host(host, port): return host in (f'localhost:{port}', f'127.0.0.1:{port}')
def check_origin(origin, port): return origin in (f'http://localhost:{port}',f'http://127.0.0.1:{port}')


class PrintLedger:
    def __init__(self, path, namespace):
        self.path = Path(path); self.namespace = namespace; self.lock = threading.Lock()
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.jobs = json.loads(self.path.read_text()) if self.path.exists() else {}
    def _save(self):
        temporary = self.path.with_suffix('.tmp')
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd,'w') as stream:
            json.dump(self.jobs, stream); stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, self.path)
    def status(self, identifier):
        if type(identifier) is not int or identifier <= 0: raise ValueError('Trabajo inválido.')
        key=hashlib.sha256(f'{self.namespace}|{identifier}'.encode()).hexdigest()
        return dict(self.jobs.get(key,{}))
    def execute(self, identifier, action, row_count=None):
        if type(identifier) is not int or identifier <= 0: raise ValueError('Trabajo inválido.')
        key = hashlib.sha256(f'{self.namespace}|{identifier}'.encode()).hexdigest()
        if not self.lock.acquire(blocking=False): raise RuntimeError('La impresora está ocupada.')
        try:
            if key in self.jobs: raise RuntimeError('Este trabajo ya se inició. Revisá el papel y creá una reimpresión en Odoo si hace falta.')
            self.jobs[key] = {'state':'sending', 'job_id':identifier, 'rows':row_count}
            self._save()
            try:
                action()
            except Exception:
                self.jobs[key]['state'] = 'unknown'; self._save(); raise
            self.jobs[key]['state'] = 'sent'; self._save()
        finally:
            self.lock.release()


class Runtime:
    def __init__(self, target, state_dir):
        parsed = urlsplit(target)
        if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password or parsed.path not in ('','/') or parsed.query or parsed.fragment:
            raise ValueError('Indicá solo el origen de Odoo, sin credenciales ni rutas.')
        self.target = parsed; self.origin = f'{parsed.scheme}://{parsed.netloc}'
        self.token = secrets.token_urlsafe(32)
        self.connection = PrinterConnection(); self.physical_lock = threading.Lock()
        self.ledger = PrintLedger(Path(state_dir)/'jobs.json', self.origin)
        self.tasks={};self.tasks_lock=threading.Lock()
    def progress(self,identifier):
        if type(identifier) is not int or identifier<=0:raise ValueError('Trabajo inválido.')
        with self.tasks_lock:
            if identifier in self.tasks:return dict(self.tasks[identifier])
        record=self.ledger.status(identifier)
        if not record:raise ValueError('No hay un envío registrado para este trabajo.')
        sent=record.get('state')=='sent'
        return {'job_id':identifier,'state':'sent' if sent else 'unknown','confirmed':sent,
                'rows':record.get('rows') or 0,'completed_rows':record.get('rows') or 0 if sent else 0,
                'error':None if sent else 'El envío anterior quedó sin confirmar. Comprobá el papel antes de reimprimir.'}
    def submit(self,identifier,cookie):
        if type(identifier) is not int or identifier<=0:raise ValueError('Trabajo inválido.')
        with self.tasks_lock:
            existing=dict(self.tasks[identifier]) if identifier in self.tasks else None
        if existing:return {'queued':True,**existing}
        if self.ledger.status(identifier):return {'queued':True,**self.progress(identifier)}
        if not self.physical_lock.acquire(blocking=False):raise RuntimeError('La impresora está ocupada.')
        try:
            if not self.connection.printer:raise RuntimeError('Conectá primero la B1.')
            with self.tasks_lock:
                self.tasks[identifier]={'job_id':identifier,'state':'sending','confirmed':False,'rows':0,'completed_rows':0}
            threading.Thread(target=self._run_task,args=(identifier,cookie),daemon=True).start()
        except Exception:
            self.physical_lock.release();raise
        return {'queued':True,**self.progress(identifier)}
    def _run_task(self,identifier,cookie):
        def update(**values):
            with self.tasks_lock:self.tasks[identifier].update(values)
        try:
            rows=self.fetch_job(identifier,cookie);update(rows=len(rows))
            self.ledger.execute(identifier,lambda:self.connection.print_rows(rows,lambda count:update(completed_rows=count)),
                                row_count=len(rows))
            update(state='sent',confirmed=True)
        except Exception as exc:update(state='unknown',confirmed=False,error=str(exc))
        finally:self.physical_lock.release()
    def request(self, method, path, headers=None, body=None):
        if not path.startswith('/') or path.startswith('//'): raise ValueError('Ruta inválida.')
        cls = http.client.HTTPSConnection if self.target.scheme == 'https' else http.client.HTTPConnection
        client = cls(self.target.hostname, self.target.port, timeout=180)
        outgoing = {key:value for key,value in (headers or {}).items() if key.lower() not in HOP | {'host','origin','referer','accept-encoding'}}
        # Keep Odoo's canonical URL, including invitation links, unchanged.
        outgoing['Host'] = self.target.netloc
        outgoing['Origin'] = self.origin
        outgoing['Accept-Encoding'] = 'identity'
        try:
            client.request(method, path, body=body, headers=outgoing)
            response = client.getresponse()
            data = response.read(32_000_001)
            if len(data)>32_000_000: raise ValueError('Respuesta demasiado grande.')
            return response.status, response.getheaders(), data
        finally: client.close()
    def fetch_job(self, identifier, cookie):
        if type(identifier) is not int or not 0 < identifier < 2**31: raise ValueError('Trabajo inválido.')
        prefix = f'/marjav/labels/{identifier}'
        status, headers, data = self.request('GET',prefix+'/data',{'Cookie':cookie})
        if status != 200 or 'application/json' not in dict((k.lower(),v) for k,v in headers).get('content-type',''):
            raise RuntimeError('Iniciá sesión en Odoo para consultar este trabajo.')
        job = json.loads(data)
        if job.get('state')!='sending' or not 1 <= job.get('row_count',0) <= 1000:
            raise RuntimeError('Odoo no tiene este trabajo iniciado para imprimir.')
        rows=[]
        for index in range(job['row_count']):
            status, headers, raw = self.request('GET',prefix+f'/row/{index}.png',{'Cookie':cookie})
            if status!=200 or len(raw)>300_000 or not raw.startswith(b'\x89PNG'):
                raise RuntimeError('No se pudo obtener una fila válida de Odoo.')
            with Image.open(io.BytesIO(raw)) as image:
                if image.size != (384,160): raise ValueError('Tamaño de etiqueta inesperado.')
                image.verify()
            rows.append(raw)
        return rows


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self,*args): pass  # No sessions, cookies or business data in logs.
    def _json(self, status, data):
        raw=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(raw)))
        self.end_headers();self.wfile.write(raw)
    def _host(self): return check_host(self.headers.get('Host'),self.server.server_port)
    def do_GET(self): self._dispatch()
    def do_POST(self): self._dispatch()
    def do_OPTIONS(self): self._json(403,{'error':'Origen no permitido.'})
    def _dispatch(self):
        if not self._host(): return self._json(403,{'error':'Usá localhost.'})
        local=self.path.startswith('/marjav-local/')
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<=length<=16_000_000: raise ValueError('Solicitud demasiado grande.')
            body=self.rfile.read(length)
            if not local:
                if self.command=='POST' and self.headers.get('Origin') and not check_origin(self.headers['Origin'],self.server.server_port):
                    return self._json(403,{'error':'Origen no permitido.'})
                status,headers,raw=self.server.runtime.request(self.command,self.path,dict(self.headers),body or None)
                self.send_response(status)
                for key,value in headers:
                    if key.lower() in HOP | {'content-length'}: continue
                    if key.lower()=='location' and value.startswith(self.server.runtime.origin+'/'):
                        value=value[len(self.server.runtime.origin):]
                    self.send_header(key,value)
                self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
                return
            runtime=self.server.runtime
            if self.command=='GET' and self.path=='/marjav-local/status':
                return self._json(200,{'bridge':True,'transport':'RFCOMM','token':runtime.token,
                    'connected':bool(runtime.connection.printer),'address':runtime.connection.address,'devices':paired_devices()})
            if self.command!='POST' or not check_origin(self.headers.get('Origin'),self.server.server_port) or not secrets.compare_digest(self.headers.get('X-Marjav-Local-Token',''),runtime.token):
                return self._json(403,{'error':'Abrí Odoo desde la dirección local del conector.'})
            if self.headers.get_content_type()!='application/json': raise ValueError('Se requiere JSON.')
            values=json.loads(body)
            if self.path=='/marjav-local/submit':
                return self._json(200,runtime.submit(values.get('job_id'),self.headers.get('Cookie','')))
            if self.path=='/marjav-local/progress':
                return self._json(200,runtime.progress(values.get('job_id')))
            if not runtime.physical_lock.acquire(blocking=False): return self._json(409,{'error':'La impresora está ocupada.'})
            try:
                if self.path=='/marjav-local/connect':
                    address=values.get('address')
                    if address not in [device['address'] for device in paired_devices()]:
                        raise ValueError('Registrá primero la B1 en los ajustes Bluetooth de Linux.')
                    return self._json(200,runtime.connection.connect(address))
                if self.path=='/marjav-local/disconnect':
                    runtime.connection.disconnect();return self._json(200,{'connected':False})
                if self.path=='/marjav-local/print':
                    if not runtime.connection.printer: raise RuntimeError('Conectá primero la B1.')
                    identifier=values.get('job_id')
                    rows=runtime.fetch_job(identifier,self.headers.get('Cookie',''))
                    runtime.ledger.execute(identifier,lambda:runtime.connection.print_rows(rows,lambda number:None))
                    return self._json(200,{'confirmed':True,'rows':len(rows)})
                return self._json(404,{'error':'Acción desconocida.'})
            finally: runtime.physical_lock.release()
        except Exception as exc:
            self._json(400 if isinstance(exc,ValueError) else 503,{'error':str(exc)})


def main():
    parser=argparse.ArgumentParser(description='Odoo local + NIIMBOT B1 por RFCOMM, sin impresión automática.')
    parser.add_argument('--odoo',default='http://192.168.50.38:8000')
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--state-dir',default=str(Path.home()/'.local/state/marjav-niimbot'))
    args=parser.parse_args()
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    server.runtime=Runtime(args.odoo,args.state_dir)
    print(f'Abrí http://localhost:{args.port} — conexión B1 manual; no se imprime al iniciar.',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.runtime.connection.disconnect();server.server_close()


if __name__=='__main__': main()
