import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app

class EventoCheckTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.app = create_app({'TESTING': True,
                               'SECRET_KEY': 'segredo-teste',
                               'ADMIN_PASSWORD': 'senha-de-teste',
                               'DATABASE_PATH': os.path.join(self.folder.name, 'teste.sqlite3'),
                               'TELEGRAM_BOT_TOKEN': 'teste:abc',
                               'TELEGRAM_BOT_USERNAME': 'meubot',
                               'TELEGRAM_WEBHOOK_SECRET': 'segredo-webhook'})
        self.client = self.app.test_client()
        self.client.get('/admin/login')
        with self.client.session_transaction() as sess:
            self.csrf = sess['_csrf']
        login = self.client.post('/admin/login', data={'senha': 'senha-de-teste', '_csrf': self.csrf})
        self.assertEqual(login.status_code, 302)
        with self.client.session_transaction() as sess:
            self.csrf = sess['_csrf']
        self.client.post('/admin/eventos', data={
            '_csrf': self.csrf, 'titulo': 'Evento de Testes', 'local': 'Auditório A',
            'data_inicio': '2026-12-15T19:00', 'vagas': '2'})

    def tearDown(self):
        self.folder.cleanup()

    def register(self, name, email):
        return self.client.post('/api/eventos/1/inscricoes', json={'nome': name, 'email': email},
                                headers={'X-CSRF-Token': self.csrf})

    def test_registration_and_unique(self):
        resp = self.register('Ana Silva', 'ana@example.com')
        self.assertEqual(resp.status_code, 201)
        self.assertTrue(resp.get_json()['token'].startswith('EVCHK:'))
        duplicate = self.register('Ana Silva', 'ana@example.com')
        self.assertEqual(duplicate.status_code, 409)

    def test_capacity(self):
        self.assertEqual(self.register('Ana', 'ana@example.com').status_code, 201)
        self.assertEqual(self.register('Bia', 'bia@example.com').status_code, 201)
        self.assertEqual(self.register('Caio', 'caio@example.com').status_code, 409)

    def test_csrf(self):
        resp = self.client.post('/api/admin/checkin', json={'evento_id': 1, 'codigo': 'EVCHK:any'})
        self.assertEqual(resp.status_code, 400)

    def test_checkin_duplicate(self):
        token = self.register('Ana Silva', 'ana@example.com').get_json()['token']
        data = {'evento_id': 1, 'codigo': token}
        headers = {'X-CSRF-Token': self.csrf}
        first = self.client.post('/api/admin/checkin', json=data, headers=headers)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.get_json()['mensagem_bot'], 'pendente')
        repeat = self.client.post('/api/admin/checkin', json=data, headers=headers)
        self.assertEqual(repeat.status_code, 409)
        with self.app.app_context():
            from flask import g
            # Query the SQLite database directly for reliable duplicate-count verification.
            import sqlite3
            con = sqlite3.connect(self.app.config['DATABASE_PATH'])
            self.assertEqual(con.execute('SELECT COUNT(*) FROM checkins').fetchone()[0], 1)
            self.assertEqual(con.execute('SELECT COUNT(*) FROM mensagens WHERE tipo="boas_vindas"').fetchone()[0], 1)
            con.close()

    def test_bot_confirmation_after_start(self):
        token = self.register('Ana Silva', 'ana@example.com').get_json()['token'].split(':', 1)[1]
        with patch('urllib.request.urlopen') as mock_urlopen:
            # Internal API import uses urlopen imported from urllib.request in the module.
            import app as module
            class FakeResponse:
                def __enter__(self): return self
                def __exit__(self, *args): pass
                def read(self): return b'{"ok": true}'
            with patch.object(module, 'urlopen', return_value=FakeResponse()):
                resp = self.client.post('/telegram/webhook',
                    json={'message': {'chat': {'id': 12345, 'type': 'private'},
                                      'text': '/start ins_' + token}},
                    headers={'X-Telegram-Bot-Api-Secret-Token': 'segredo-webhook'})
                self.assertEqual(resp.status_code, 200)
            with self.app.app_context():
                import sqlite3
                con = sqlite3.connect(self.app.config['DATABASE_PATH'])
                self.assertEqual(con.execute('SELECT telegram_chat_id FROM inscricoes').fetchone()[0], '12345')
                self.assertEqual(con.execute('SELECT status FROM mensagens WHERE tipo="confirmacao"').fetchone()[0], 'enviada')
                con.close()

    def test_webhook_rejects_no_secret(self):
        resp = self.client.post('/telegram/webhook', json={'message': {}})
        self.assertEqual(resp.status_code, 403)

if __name__ == '__main__':
    unittest.main()
