"""Diagnóstico do bot EventoCheck sem expor as credenciais.

Execute com o processo do bot fechado para detectar conflitos de polling.
Não altera o webhook e não consome mensagens pendentes: getUpdates com
um offset negativo não é usado; a consulta de polling aqui é omitida para
não confirmar mensagens acidentalmente.
"""
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

PASTA = Path(__file__).resolve().parent
ARQUIVO_ENV = PASTA / '.env'


def ler_env(caminho):
    valores = {}
    for linha in caminho.read_text(encoding='utf-8-sig').splitlines():
        linha = linha.strip()
        if not linha or linha.startswith('#') or '=' not in linha:
            continue
        chave, valor = linha.split('=', 1)
        valores[chave.strip()] = valor.strip().strip('"').strip("'")
    return valores


def chamar_api(token, metodo):
    req = Request(
        f'https://api.telegram.org/bot{token}/{metodo}',
        data=b'{}', headers={'Content-Type': 'application/json'}, method='POST'
    )
    try:
        with urlopen(req, timeout=12) as res:
            conteudo = json.load(res)
    except HTTPError as exc:
        try:
            erro = json.loads(exc.read().decode('utf-8'))
            desc = erro.get('description', 'erro HTTP')
        except (ValueError, UnicodeDecodeError):
            desc = 'erro HTTP'
        raise RuntimeError(f'HTTP {exc.code}: {desc}') from None
    except (URLError, OSError, TimeoutError):
        raise RuntimeError('Sem conexão com a API do Telegram; confira sua internet.') from None
    if not conteudo.get('ok'):
        raise RuntimeError(str(conteudo.get('description', 'Telegram recusou a solicitação.')))
    return conteudo['result']


def main():
    print('=== DIAGNOSTICO EVENTOCHECK BOT ===\n')
    if not ARQUIVO_ENV.exists():
        print('[ERRO] Arquivo .env não encontrado na pasta do projeto.')
        print('Abra o arquivo .env.example e crie/configure o .env nesta pasta.')
        return
    env = ler_env(ARQUIVO_ENV)
    token = env.get('TELEGRAM_BOT_TOKEN', '').strip()
    username = env.get('TELEGRAM_BOT_USERNAME', '').strip().lstrip('@')
    secret = env.get('TELEGRAM_WEBHOOK_SECRET', '').strip()
    if not token or token in ('COLE_SEU_TOKEN_AQUI', 'seu_token_do_botfather'):
        print('[ERRO] TELEGRAM_BOT_TOKEN vazio ou com texto de exemplo.')
        return
    if not username or username in ('SeuBotAqui', 'EventoCheck_ProjetoBot'):
        print('[AVISO] Confira o TELEGRAM_BOT_USERNAME: deve ser o usuário real do seu bot, sem @.')
    if not secret:
        print('[ERRO] TELEGRAM_WEBHOOK_SECRET está vazio.')
        print('Use um valor aleatório não vazio mesmo no modo local; o projeto o usa para validar o processamento interno.')
        return
    print('[OK] .env e segredo interno encontrados (valores não exibidos).')
    try:
        bot = chamar_api(token, 'getMe')
        print(f'[OK] Token válido. Bot encontrado: @{bot["username"]}')
        if username.lower() != bot['username'].lower():
            print('[ERRO] O TELEGRAM_BOT_USERNAME não corresponde ao bot identificado pelo token.')
            print(f'Corrija no .env para: TELEGRAM_BOT_USERNAME={bot["username"]}')
            return
        print('[OK] Nome de usuário confere com o token.')
        info = chamar_api(token, 'getWebhookInfo')
        if info.get('url'):
            print('[ERRO] Existe um webhook remoto ativo: getUpdates local não vai funcionar.')
            print('Se você quer usar somente o modo local, execute na pasta:')
            print('  .venv\\Scripts\\python.exe bot_local.py --remover-webhook')
            print('Isso altera a configuração do bot e desativa o webhook remoto.')
        else:
            print('[OK] Sem webhook remoto configurado: modo local permitido.')
        print(f"[INFO] Atualizações pendentes no Telegram: {info.get('pending_update_count', 0)}")
        if info.get('last_error_message') and info.get('url'):
            print('[INFO] O Telegram relatou erro na entrega do webhook.')
        print('\nSe tudo estiver OK: abra iniciar_bot_windows.bat e deixe a janela aberta.')
        print('Envie /start numa conversa privada com o bot correto.')
        print('Se não responder, copie o texto de erro mostrado no terminal (sem o token).')
    except RuntimeError as exc:
        print('[ERRO]', exc)
        print('Confira o token e a conexão. Não compartilhe o token com outras pessoas.')


if __name__ == '__main__':
    main()
