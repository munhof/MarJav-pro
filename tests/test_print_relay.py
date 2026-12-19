import importlib.util
from pathlib import Path
import unittest

path=Path(__file__).resolve().parents[1]/'odoo_addons/marjav_labels/relay.py'
spec=importlib.util.spec_from_file_location('print_relay',path)
relay=importlib.util.module_from_spec(spec);spec.loader.exec_module(relay)


class TestPrintRelay(unittest.TestCase):
    def test_status_never_exposes_pc_token(self):
        client=relay.PrintRelay()
        client._request=lambda *args,**kwargs:{'bridge':True,'token':'private-pc-token','connected':True,
            'transport':'RFCOMM','devices':[{'name':'B1-FIXTURE','address':'AA:BB:CC:DD:EE:FF'}]}
        result=client.status()
        self.assertNotIn('token',result)
        self.assertEqual(result['mode'],'odoo-relay')
        self.assertTrue(result['connected'])

    def test_print_submits_without_waiting_for_physical_job(self):
        client=relay.PrintRelay();calls=[]
        def request(method,path,**kwargs):
            calls.append((method,path,kwargs))
            if method=='GET':return {'bridge':True,'token':'private-pc-token'}
            return {'queued':True,'job_id':5}
        client._request=request
        result=client.command('print',{'job_id':5},cookie='session_id=test-only')
        self.assertTrue(result['queued'])
        self.assertEqual(calls[-1][1],'/marjav-local/submit')
        self.assertEqual(calls[-1][2]['cookie'],'session_id=test-only')
        self.assertEqual(calls[-1][2]['token'],'private-pc-token')

    def test_connect_and_progress_do_not_forward_session_cookie(self):
        client=relay.PrintRelay();calls=[]
        def request(method,path,**kwargs):
            calls.append(kwargs)
            return {'bridge':True,'token':'private-pc-token'} if method=='GET' else {'connected':True}
        client._request=request
        client.command('connect',{'address':'AA:BB:CC:DD:EE:FF'},cookie='session_id=test-only')
        self.assertFalse(calls[-1].get('cookie'))
        with self.assertRaises(ValueError):client.command('http://evil.test',{})


if __name__=='__main__':unittest.main()
