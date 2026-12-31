import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from pi_status_display import control, dashboard
from pi_status_display.config import load_config
from pi_status_display.settings import TILES, check_patch, linux_user
from pi_status_display.status import service_states

class ControlTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'host.json'
        self.path.write_text('{"extra":42,"display":{"vendor":"x"}}')
        self.enterContext(patch.object(control,'CONFIG',self.path))
        self.states = self.enterContext(patch.object(control,'service_states',return_value={control.UNIT:False}))
        self.restart = self.enterContext(patch.object(control,'restart'))

    def test_persistence_without_dashboard_or_spi(self):
        self.assertNotIn('available',control.apply(dict(op='status')))
        values = dict(label='Büro', interval=12, percent=25, username='Anna', rotation=270, tiles=['username']*4)
        control.apply(dict(op='save', settings=values))
        cfg = load_config(self.path)
        self.assertEqual((cfg.display.rotation,cfg.display.brightness,cfg.refresh_seconds),(270,.25,12))
        stored = json.loads(self.path.read_bytes())
        self.assertEqual((stored['extra'],stored['display']['vendor']), (42,'x'))
        self.assertEqual(control.apply(dict(op='read'))['settings'],dict(values,services=[]))
        self.restart.assert_not_called()

    def test_failures_restore_bytes(self):
        before = self.path.read_bytes()
        with patch.object(control.os,'replace',side_effect=OSError), self.assertRaises(OSError):
            control.apply(dict(op='save',settings=dict(label='B')))
        with patch.object(control,'service_states',return_value={control.UNIT:True}):
            self.restart.side_effect=[OSError(),None]
            with self.assertRaises(ValueError):
                control.apply(dict(op='save',settings=dict(percent=0)))
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(list(self.path.parent.iterdir()),[self.path])

    def test_invalid_requests(self):
        for bad in [dict(percent=True),dict(percent=101),dict(interval=0),dict(interval=3601),
                    dict(rotation=180),dict(label='x'*33),dict(tiles=['unknown']*4),
                    dict(path='/etc/passwd'),dict(services=['--help']),dict(services=['a;shutdown'])]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check_patch(bad)
        with self.assertRaises(ValueError):
            control.apply({'op':'restart','unit':'ssh.service'})

    def test_socket_entry(self):
        # Exercise the process streams systemd attaches to the accepted Unix connection.
        server,client=socket.socketpair()
        with server,client,subprocess.Popen([sys.executable,'-m','pi_status_display.control'],
                                           stdin=server,stdout=server) as proc:
            client.sendall(b'{}\n')
            self.assertIn('error',json.loads(client.recv(8192)))
            self.assertEqual(proc.wait(timeout=5),0)

    def test_service_states(self):
        for code,state in [(0,True),(3,False),(4,None)]:
            with patch('subprocess.run',return_value=subprocess.CompletedProcess([],code)) as run:
                self.assertIs(service_states(['user:alice:ssh.service'])['user:alice:ssh.service'],state)
                self.assertIn('--machine=alice@.host',run.call_args.args[0])

    def test_auto_username(self):
        from types import SimpleNamespace
        users=[SimpleNamespace(pw_name=n,pw_uid=i,pw_shell='/bin/bash') for i,n in [(0,'root'),(1001,'andy')]]
        with patch('pwd.getpwall',return_value=users),patch.dict(os.environ,DISPLAY_OWNER='root'):
            self.assertEqual(linux_user(),'andy')

    def test_port_conflict(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            result=subprocess.run([sys.executable,'scripts/check_port.py',str(sock.getsockname()[1])],capture_output=True)
            self.assertNotEqual(result.returncode,0)
            self.assertIn(b'belegt',result.stderr)

    def test_browser(self):
        server=dashboard.ThreadingHTTPServer(('127.0.0.1',0),dashboard.Handler)
        thread=threading.Thread(target=server.serve_forever)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        conn=http.client.HTTPConnection(*server.server_address)
        self.addCleanup(conn.close)
        for method,path,headers,expected in [('GET','/',{},200),('GET','/',{'Host':'evil.example'},403),
                ('GET','/etc/passwd',{},404),('POST','/api',{'Origin':'http://evil.example'},403)]:
            conn.request(method,path,headers=headers)
            response=conn.getresponse()
            self.assertEqual(response.status,expected)
            response.read()
