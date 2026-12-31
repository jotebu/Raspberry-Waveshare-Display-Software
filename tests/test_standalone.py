import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

class StandaloneTest(unittest.TestCase):
    def test_dashboard_and_persistence_without_systemd_or_spi(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp)/'host.json'
            for attempt in range(2):
                with subprocess.Popen([sys.executable,'-m','pi_status_display.standalone','--config',
                                       str(config),'--port','0'], stdout=subprocess.PIPE,
                                      text=True, env=dict(os.environ, PATH=tmp)) as proc:
                    try:
                        port = int(proc.stdout.readline().strip().split()[-1])
                        conn = http.client.HTTPConnection('127.0.0.1',port,timeout=10)
                        try:
                            conn.request('GET','/')
                            response = conn.getresponse()
                            self.assertEqual(response.status,200)
                            self.assertIn(b'Linux-Statusanzeige',response.read())
                            def api(op, **fields):
                                conn.request('POST','/api',json.dumps(dict(op=op,**fields)),
                                             {'Content-Type':'application/json','Origin':f'http://127.0.0.1:{port}'})
                                result=conn.getresponse()
                                self.assertEqual(result.status,200)
                                return json.loads(result.read())
                            if attempt == 0:
                                self.assertTrue(api('save',settings={'label':'Linux-PC'})['ok'])
                            self.assertEqual(api('read')['settings']['label'],'Linux-PC')
                            self.assertEqual(api('services')['services'],[])
                            self.assertTrue(api('preview')['png'].startswith('iVBOR'))
                        finally:
                            conn.close()
                    finally:
                        proc.terminate()
                        proc.wait(timeout=10)
