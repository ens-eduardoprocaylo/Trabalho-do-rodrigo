import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app
import bot_local


class BotLocalTests(unittest.TestCase):
    def test_local_update_uses_existing_webhook_handler(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app({'TESTING': True, 'DATABASE_PATH': str(Path(tmp)/'test.db'),
                              'TELEGRAM_BOT_TOKEN': '123:fake',
                              'TELEGRAM_BOT_USERNAME': 'TesteBot',
                              'TELEGRAM_WEBHOOK_SECRET': 'segredo-teste',
                              'SECRET_KEY': 'secret'})
            class FakeResponse:
                def __enter__(self): return self
                def __exit__(self, *args): pass
                def read(self): return b'{"ok":true}'
            with patch('app.urlopen', return_value=FakeResponse()):
                bot_local.encaminhar_mensagem(app, {
                    'update_id': 10,
                    'message': {'chat': {'id': 1234, 'type': 'private'}, 'text': '/start'}
                })

    def test_rejects_missing_webhook_secret(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app({'TESTING': True, 'DATABASE_PATH': str(Path(tmp)/'test.db'),
                              'TELEGRAM_WEBHOOK_SECRET': '', 'SECRET_KEY': 'secret'})
            with self.assertRaises(RuntimeError):
                bot_local.encaminhar_mensagem(app, {'message': {'text': '/start'}})


if __name__ == '__main__':
    unittest.main()
