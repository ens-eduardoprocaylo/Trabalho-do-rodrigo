"""Configura o webhook HTTPS do bot Telegram. Exemplo:
python configurar_webhook.py https://seusite.exemplo
"""
import json
import os
import sys
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import Request, urlopen

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / '.env')

def main():
    if len(sys.argv) != 2 or not sys.argv[1].startswith('https://'):
        raise SystemExit('Uso: python configurar_webhook.py https://seu-dominio.com')
    token = os.environ.get('TELEGRAM_BOT_TOKEN', '')
    secret = os.environ.get('TELEGRAM_WEBHOOK_SECRET', '')
    if not token or not secret or secret == 'substitua_por_um_segredo_para_webhook':
        raise SystemExit('Configure TELEGRAM_BOT_TOKEN e TELEGRAM_WEBHOOK_SECRET no arquivo .env.')
    webhook = urljoin(sys.argv[1].rstrip('/') + '/', 'telegram/webhook')
    req = Request(f'https://api.telegram.org/bot{token}/setWebhook',
                  data=json.dumps({'url': webhook, 'secret_token': secret,
                                   'allowed_updates': ['message']}).encode(),
                  headers={'Content-Type': 'application/json'}, method='POST')
    with urlopen(req, timeout=20) as res:
        response = json.load(res)
    print('Webhook:', webhook)
    print('Resultado:', response)

if __name__ == '__main__':
    main()
