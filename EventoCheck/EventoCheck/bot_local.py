"""Roda o bot EventoCheck localmente com getUpdates, sem domínio ou webhook.

Abra outra janela para executar o site com iniciar_windows.bat.
Use somente UMA instância deste bot por token Telegram.
"""
import argparse
import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from dotenv import load_dotenv
from app import create_app

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / '.env')


def telegram_request(token, method, payload=None, timeout=35):
    """Faz chamada segura à Bot API; não mostra o token nos erros."""
    url = f'https://api.telegram.org/bot{token}/{method}'
    body = json.dumps(payload or {}).encode('utf-8')
    req = Request(url, data=body,
                  headers={'Content-Type': 'application/json'}, method='POST')
    try:
        with urlopen(req, timeout=timeout) as res:
            result = json.load(res)
    except HTTPError as exc:
        try:
            description = json.loads(exc.read().decode('utf-8')).get('description', 'erro HTTP')
        except (ValueError, UnicodeDecodeError):
            description = 'erro HTTP'
        raise RuntimeError(f'Telegram: {description} (HTTP {exc.code}).') from None
    except (URLError, TimeoutError, OSError) as exc:
        raise RuntimeError('Sem comunicação com o Telegram. Verifique sua internet.') from None
    if not result.get('ok'):
        raise RuntimeError('Telegram recusou a solicitação: ' + str(result.get('description', 'erro desconhecido')))
    return result['result']


def encaminhar_mensagem(app, update):
    """Aproveita o mesmo processamento do webhook usado no servidor."""
    secret = app.config['TELEGRAM_WEBHOOK_SECRET']
    with app.test_client() as client:
        response = client.post('/telegram/webhook', json=update,
                               headers={'X-Telegram-Bot-Api-Secret-Token': secret})
    if response.status_code != 200:
        raise RuntimeError(f'Falha interna ao processar mensagem (HTTP {response.status_code}).')


def main():
    parser = argparse.ArgumentParser(description='Bot EventoCheck para testes locais sem webhook')
    parser.add_argument('--remover-webhook', action='store_true',
                        help='desativa o webhook remoto existente para usar este modo local')
    args = parser.parse_args()

    token = os.getenv('TELEGRAM_BOT_TOKEN', '').strip()
    username = os.getenv('TELEGRAM_BOT_USERNAME', '').strip().lstrip('@')
    if not token or not username:
        raise SystemExit('Configure TELEGRAM_BOT_TOKEN e TELEGRAM_BOT_USERNAME no arquivo .env.')
    secret = os.getenv('TELEGRAM_WEBHOOK_SECRET', '').strip()
    if not secret:
        raise SystemExit('Mantenha a variável TELEGRAM_WEBHOOK_SECRET no arquivo .env.')

    try:
        bot = telegram_request(token, 'getMe')
        if bot['username'].lower() != username.lower():
            raise SystemExit(f'O username no .env não corresponde ao bot @{bot["username"]}. Corrija essa linha.')
        info = telegram_request(token, 'getWebhookInfo')
        if info.get('url'):
            if not args.remover_webhook:
                raise SystemExit('O bot tem um webhook ativo. Para mudar para o modo local, '
                                 'execute: python bot_local.py --remover-webhook')
            telegram_request(token, 'deleteWebhook', {'drop_pending_updates': False})
            print('Webhook remoto removido; agora o bot está em modo local.')
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from None

    app = create_app()
    print(f'Bot @{bot["username"]} conectado!')
    print('Deixe esta janela aberta durante os testes.')
    print('Abra o Telegram e envie /start ao bot, ou inscreva-se no EventoCheck e clique no link recebido.')
    print('Para encerrar, use Ctrl+C.\n')

    # Updates só são confirmados pelo Telegram ao enviar o offset seguinte.
    # Se o processo for interrompido logo após uma resposta, ela poderá se repetir.
    offset = None
    try:
        while True:
            try:
                updates = telegram_request(token, 'getUpdates',
                                           {'offset': offset, 'timeout': 25,
                                            'allowed_updates': ['message']}, timeout=35)
                for update in updates:
                    # Avança apenas após processar o update. Em caso de falha,
                    # o Telegram pode entregá-lo novamente.
                    encaminhar_mensagem(app, update)
                    offset = update['update_id'] + 1
            except RuntimeError as exc:
                print('Aviso:', exc, file=sys.stderr)
                import time
                time.sleep(3)
    except KeyboardInterrupt:
        print('\nBot encerrado.')


if __name__ == '__main__':
    main()
