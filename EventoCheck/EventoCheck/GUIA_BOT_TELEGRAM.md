# EventoCheck — criar e testar o bot do Telegram (sem hospedagem)

Este caminho usa **getUpdates (long polling)**, a alternativa oficial ao webhook. Funciona no Windows com o site e o bot executando no mesmo computador, sem domínio público ou servidor HTTPS. O bot só responde enquanto `iniciar_bot_windows.bat` estiver aberto.

## 1. Criar no BotFather

1. No Telegram, abra **https://t.me/BotFather** (oficial, com selo de verificação).
2. Envie `/newbot`.
3. Nome sugerido: `EventoCheck`.
4. Nome de usuário sugerido: `EventoCheck_ProjetoBot` (deve ser único; escolha outro se estiver ocupado, terminando em `bot`).
5. O BotFather enviará um **HTTP API token**. Guarde-o como senha. **Nunca envie o token em mensagens nem publique no GitHub.**

## 2. Configurar o EventoCheck

1. Extraia o ZIP e abra a pasta `EventoCheck`.
2. Execute `iniciar_windows.bat` uma vez; ele cria `.venv` e `.env`.
3. No arquivo `.env`, configure:

   ```dotenv
   TELEGRAM_BOT_TOKEN=COLE_SEU_TOKEN_AQUI
   TELEGRAM_BOT_USERNAME=SeuBotAqui
   ```

   No campo `TELEGRAM_BOT_USERNAME`, informe somente o usuário, **sem @**. Não altere `TELEGRAM_WEBHOOK_SECRET` para testar localmente; a configuração de exemplo basta quando o endpoint não está publicado.

4. Defina também `ADMIN_PASSWORD` e `SECRET_KEY` conforme as instruções do README.

## 3. Ligar o site e o bot

1. **Janela 1:** execute `iniciar_windows.bat`; o site ficará em **http://127.0.0.1:5000**.
2. **Janela 2:** execute `iniciar_bot_windows.bat`; deve aparecer `Bot @... conectado!`.
3. No Telegram, abra seu bot, clique em **Iniciar** ou envie `/start`. Ele enviará uma orientação.

O bot só consegue enviar mensagens depois que a pessoa inicia a conversa com ele.

## 4. Testar do começo ao fim

1. No site, entre em **Área do organizador** e cadastre um evento.
2. Faça uma inscrição com nome e e-mail.
3. Na confirmação, clique em **Receber confirmação e QR no Telegram** e depois **Iniciar** no Telegram.
4. O bot deve enviar uma mensagem com seus dados e a imagem do QR Code gerada pela **API goQR**.
5. No painel do organizador, abra o leitor de QR e escaneie o código (ou insira o texto do código manualmente).
6. O sistema registra o check-in e o bot envia automaticamente **uma mensagem de boas-vindas**.

## Solução de problemas

- **Token ou usuário incorreto:** confira as duas variáveis no `.env`. O script verifica a identidade com a API `getMe`.
- **O bot não responde:** mantenha `iniciar_bot_windows.bat` aberto; verifique a internet e se não existe outro processo do mesmo bot usando `getUpdates`.
- **Webhook ativo:** se já configurou hospedagem, use `python bot_local.py --remover-webhook` **somente se desejar desativar o webhook remoto**. `getUpdates` e webhook não podem funcionar simultaneamente.
- **QR Code não chegou:** primeiro clique no botão do site que abre o bot com o código da inscrição; enviar apenas `/start` não associa uma inscrição.
- **Boas-vindas não chegou:** faça check-in da inscrição vinculada ao Telegram.
- **Erro ao iniciar o site:** confira se Python 3.10 ou superior está instalado e se conseguiu instalar as dependências com internet.

> Para uso público e 24 horas por dia, hospede o sistema e configure o webhook HTTPS, conforme o README. O modo local foi criado especialmente para facilitar a apresentação do projeto acadêmico.

Fontes oficiais: https://core.telegram.org/bots/features e https://core.telegram.org/bots/api
