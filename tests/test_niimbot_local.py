import sys
from pathlib import Path
import tempfile
import unittest
import time
from unittest.mock import patch
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools/niimbot_local'))
from driver import SafePrinter
from bridge import PrintLedger, Runtime, check_host, check_origin
from niimprint.packet import NiimbotPacket


class FakeTransport:
    def __init__(self, chunks): self.chunks=list(chunks); self.sent=[]
    def read(self, length): return self.chunks.pop(0) if self.chunks else b''
    def write(self, data): self.sent.append(data)


class TestLocalPrinter(unittest.TestCase):
    def test_partial_packet_returns_then_completes(self):
        frame=NiimbotPacket(0x48,b'\x10\x00').to_bytes()
        transport=FakeTransport([frame[:5],frame[5:]])
        printer=SafePrinter(transport)
        self.assertEqual(printer._recv(),[])
        self.assertEqual(printer._recv()[0].data,b'\x10\x00')

    def test_identification_never_starts_printing(self):
        transport=FakeTransport([NiimbotPacket(0x48,b'\x10\x00').to_bytes()])
        self.assertEqual(SafePrinter(transport).identify(),4096)
        self.assertEqual([frame[2] for frame in transport.sent],[0x40])

    def test_wrong_model_is_rejected(self):
        transport=FakeTransport([NiimbotPacket(0x48,b'\x10\x01').to_bytes()])
        with self.assertRaises(RuntimeError): SafePrinter(transport).identify()

    def test_missing_ack_never_starts_a_print_job(self):
        transport=FakeTransport([])
        with self.assertRaises(RuntimeError): SafePrinter(transport).print_row(Image.new('RGB',(384,160),'white'))
        self.assertEqual([frame[2] for frame in transport.sent],[0x21])

    def test_duplicate_and_unknown_jobs_are_not_resent_even_after_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'jobs.json'
            ledger=PrintLedger(path,'http://erp.test')
            calls=[]
            def failed(): calls.append(1); raise RuntimeError('disconnected')
            with self.assertRaises(RuntimeError): ledger.execute(7,failed)
            with self.assertRaises(RuntimeError): ledger.execute(7,failed)
            with self.assertRaises(RuntimeError): PrintLedger(path,'http://erp.test').execute(7,failed)
            self.assertEqual(calls,[1])

    def test_host_and_origin_guards(self):
        self.assertTrue(check_host('localhost:8765',8765))
        self.assertTrue(check_host('127.0.0.1:8765',8765))
        self.assertFalse(check_host('evil.test:8765',8765))
        self.assertFalse(check_host('localhost.evil.test:8765',8765))
        self.assertTrue(check_origin('http://localhost:8765',8765))
        self.assertFalse(check_origin('https://evil.test',8765))
        self.assertFalse(check_origin(None,8765))

    def test_proxy_preserves_canonical_odoo_host(self):
        class Response:
            status=200
            def getheaders(self):return []
            def read(self,length):return b'ok'
        class Connection:
            sent=None
            timeout=None
            def __init__(self,*args,**kwargs):Connection.timeout=kwargs.get('timeout')
            def request(self,method,path,body=None,headers=None):Connection.sent=headers
            def getresponse(self):return Response()
            def close(self):pass
        with tempfile.TemporaryDirectory() as directory:
            runtime=Runtime('http://erp.test:8000',directory)
            with patch('http.client.HTTPConnection',Connection):
                runtime.request('GET','/web/login',{'Host':'localhost:8765','Origin':'http://localhost:8765'})
            self.assertEqual(Connection.sent['Host'],'erp.test:8000')
            self.assertEqual(Connection.sent['Origin'],'http://erp.test:8000')
            self.assertGreaterEqual(Connection.timeout,180)
            with self.assertRaises(ValueError):runtime.request('GET','http://evil.test')

    def test_async_submit_is_idempotent_and_reports_completion(self):
        class Connection:
            printer=True
            calls=0
            def print_rows(self,rows,progress):
                self.calls+=1
                for index,row in enumerate(rows):time.sleep(.02);progress(index+1)
        with tempfile.TemporaryDirectory() as directory:
            runtime=Runtime('http://erp.test',directory)
            runtime.connection=Connection()
            runtime.fetch_job=lambda identifier,cookie:[b'row1',b'row2']
            first=runtime.submit(7,'session_id=test-only')
            self.assertTrue(first['queued'])
            runtime.submit(7,'session_id=test-only')
            deadline=time.monotonic()+2
            while runtime.progress(7)['state']=='sending' and time.monotonic()<deadline:time.sleep(.01)
            result=runtime.progress(7)
            self.assertTrue(result['confirmed'])
            self.assertEqual(result['rows'],2)
            self.assertEqual(runtime.connection.calls,1)

    def test_async_failure_stays_unknown_without_retry(self):
        class Connection:
            printer=True
            def print_rows(self,rows,progress):raise RuntimeError('disconnected')
        with tempfile.TemporaryDirectory() as directory:
            runtime=Runtime('http://erp.test',directory);runtime.connection=Connection()
            runtime.fetch_job=lambda identifier,cookie:[b'row1']
            runtime.submit(8,'session_id=test-only')
            deadline=time.monotonic()+2
            while runtime.progress(8)['state']=='sending' and time.monotonic()<deadline:time.sleep(.01)
            result=runtime.progress(8)
            self.assertEqual(result['state'],'unknown')
            self.assertFalse(result['confirmed'])
            runtime.submit(8,'session_id=test-only')


if __name__=='__main__': unittest.main()
