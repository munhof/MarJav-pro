"""Phone-side client for the private SSH link to the PC print connector."""
import http.client
import json


class RelayUnavailable(RuntimeError):
    pass


class PrintRelay:
    def __init__(self, relay_port=8767, service_port=8765):
        if not 1 <= int(relay_port) <= 65535 or not 1 <= int(service_port) <= 65535:
            raise ValueError('Configuración de puerto inválida.')
        self.relay_port=int(relay_port);self.service_port=int(service_port)

    def _request(self,method,path,*,values=None,token=None,cookie=None):
        client=http.client.HTTPConnection('127.0.0.1',self.relay_port,timeout=15 if method=='POST' else 6)
        headers={'Host':f'127.0.0.1:{self.service_port}','Origin':f'http://127.0.0.1:{self.service_port}'}
        if token:headers['X-Marjav-Local-Token']=token
        if cookie:headers['Cookie']=cookie
        body=None
        if method=='POST':headers['Content-Type']='application/json';body=json.dumps(values or {}).encode()
        try:
            client.request(method,path,body=body,headers=headers)
            response=client.getresponse();raw=response.read(1_000_001)
            if len(raw)>1_000_000 or 'application/json' not in response.getheader('Content-Type',''):
                raise RelayUnavailable('El conector de impresión no devolvió una respuesta válida.')
            data=json.loads(raw)
            if not isinstance(data,dict):raise RelayUnavailable('Respuesta de impresión inválida.')
            if response.status!=200:raise RelayUnavailable(data.get('error') or 'La PC no confirmó la operación.')
            return data
        except (OSError,http.client.HTTPException,json.JSONDecodeError) as exc:
            raise RelayUnavailable('La PC de impresión no está conectada al servicio. Debe estar encendida y con el enlace de impresión activo.') from exc
        finally:client.close()

    def status(self):
        data=self._request('GET','/marjav-local/status')
        return {'bridge':bool(data.get('bridge')),'mode':'odoo-relay','transport':data.get('transport'),
                'connected':bool(data.get('connected')),'address':data.get('address'),
                'devices':data.get('devices',[])}

    def command(self,action,values,*,cookie=None):
        if action not in ('connect','disconnect','print','progress'):raise ValueError('Acción de impresión inválida.')
        data=self._request('GET','/marjav-local/status')
        token=data.get('token')
        if not data.get('bridge') or not isinstance(token,str) or not token:
            raise RelayUnavailable('El conector de la PC no está disponible.')
        operation='submit' if action=='print' else action
        result=self._request('POST','/marjav-local/'+operation,values=values,token=token,
                             cookie=cookie if action=='print' else None)
        return {key:value for key,value in result.items() if key!='token'}
