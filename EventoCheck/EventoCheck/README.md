# EventoCheck — Inscrição e check-in de eventos

MVP de aplicação web em **Python + Flask + SQLite**, com criação de eventos, inscrições, QR Code individual pela **API goQR** e envio de mensagens pela **API Telegram Bot**.

## Requisitos

- Python 3.10+ (recomendado 3.11 ou superior)
- Navegador moderno, com conexão à internet para carregar a biblioteca leitora e a API goQR
- Opcional para o bot: Telegram Bot criado no `@BotFather` e domínio público HTTPS

## Instalação no Windows (PowerShell)

```powershell
cd EventoCheck
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Se o PowerShell bloquear a ativação, use diretamente `.\.venv\Scripts\python.exe` nos comandos seguintes.

Abra o arquivo `.env` e altere, no mínimo, estas duas linhas:

```dotenv
ADMIN_PASSWORD=coloque_uma_senha_forte_aqui
SECRET_KEY=coloque_uma_chave_aleatoria_extensa_aqui
```

Para gerar uma chave segura no PowerShell:

```powershell
py -c "import secrets; print(secrets.token_hex(32))"
```

Execute:

```powershell
python app.py
```

Acesse `http://127.0.0.1:5000`. Clique em **Área do organizador**, faça login e cadastre o primeiro evento. Os participantes podem acessar os eventos e realizar inscrições.

## Jeito mais simples: bot Telegram local, sem domínio

Para uma demonstração acadêmica, recomendamos **long polling** com `bot_local.py`. Crie o bot pelo BotFather, defina `TELEGRAM_BOT_TOKEN` e `TELEGRAM_BOT_USERNAME` no `.env` e rode **`iniciar_windows.bat` numa janela e `iniciar_bot_windows.bat` em outra**. Não precisa configurar webhook, túnel nem HTTPS. Veja instruções completas em [`GUIA_BOT_TELEGRAM.md`](GUIA_BOT_TELEGRAM.md). O bot precisa permanecer rodando para responder, e a pessoa deve iniciar a conversa pelo botão do site.

## Integração 1 — Telegram Bot API (webhook para publicação)

1. Abra `@BotFather` no Telegram e crie um bot com `/newbot`.
2. Copie o token do bot e seu nome de usuário **sem @** para o arquivo `.env`:

```dotenv
TELEGRAM_BOT_TOKEN=token_fornecido_pelo_botfather
TELEGRAM_BOT_USERNAME=nome_do_bot_sem_arroba
TELEGRAM_WEBHOOK_SECRET=um_segredo_longo_com_letras_numeros_hifen_ou_underline
```

3. Publique a aplicação em um **endereço HTTPS público** (servidor hospedado ou túnel HTTPS para desenvolvimento).
4. Com a aplicação no ar, registre o webhook (uma única vez para cada endereço):

```bash
python configurar_webhook.py https://seu-dominio.com
```

5. Após a inscrição pelo site, clique em **Receber confirmação e QR no Telegram**. O bot receberá `/start ins_<codigo>` e enviará a confirmação com QR Code pela API `sendPhoto`.
6. Quando o organizador validar o código, o bot enviará a mensagem de boas-vindas pela API `sendMessage`.

**Importante:** um bot Telegram não pode iniciar uma conversa sozinho. O participante deve clicar no link e abrir a conversa pelo menos uma vez. Se fizer check-in sem vincular o Telegram, a presença é registrada e a mensagem fica pendente no banco. Se abrir depois o link, o bot envia a confirmação e as boas-vindas.

## Integração 2 — API goQR

A aplicação gera a imagem QR usando o endpoint documentado:

```
GET https://api.qrserver.com/v1/create-qr-code/?data=EVCHK%3A...&size=360x360&format=png
```

O valor codificado tem o formato `EVCHK:<token-aleatorio>`. **Não contém dados pessoais.** O código de acesso é um segredo: mantenha-o privado e não o compartilhe.

Documentação oficial: https://goqr.me/api/doc/create-qr-code/

## Credenciamento

1. Entre em **Painel > Abrir leitor** no evento correto.
2. Clique em **Iniciar câmera** e permita o acesso, ou digite manualmente `EVCHK:<codigo>`.
3. O sistema verifica a inscrição, registra o horário no banco e responde com o nome do participante.
4. O banco proíbe check-ins duplicados para a mesma inscrição.
5. Com o bot vinculado, é enviada uma mensagem de boas-vindas. Falhas no Telegram não cancelam o check-in.

**Permissão da câmera:** navegadores exigem origem segura, como `https://` ou `localhost`. Ao usar outra máquina na rede via HTTP, use a digitação manual ou um túnel HTTPS. A biblioteca de câmera usa a CDN `html5-qrcode@2.3.8`.

## Entidades mínimas do banco

- `eventos`: identificação, título, descrição, local, data/hora, vagas.
- `participantes`: identificação, nome e e-mail.
- `inscricoes`: relação participante ↔ evento, token e identificação do chat no Telegram.
- `checkins`: inscrição e instante da entrada (única por inscrição).
- `mensagens`: tipo, texto, canal, status, erro e horário de envio.

O banco SQLite é criado automaticamente ao iniciar. Por padrão fica em `eventocheck.sqlite3`. Para zerar um banco de **testes**, encerre a aplicação e remova esse arquivo; não faça isso em produção sem backup.

## APIs internas

| Método | Endpoint | Objetivo |
|---|---|---|
| GET | `/` | Lista eventos |
| GET | `/evento/<id>` | Página de inscrição |
| POST | `/evento/<id>/inscrever` | Inscrição HTML |
| POST | `/api/eventos/<id>/inscricoes` | Inscrição via JSON (exige CSRF de sessão) |
| GET | `/admin` | Dashboard, login necessário |
| POST | `/admin/eventos` | Novo evento, login necessário |
| GET | `/admin/evento/<id>` | Relatório de inscritos |
| GET | `/admin/leitor/<id>` | Leitor QR |
| POST | `/api/admin/checkin` | Check-in autenticado via JSON |
| POST | `/telegram/webhook` | Recebe mensagens do bot (secret Telegram) |

## Testes automatizados

```bash
python -m unittest discover -s tests -v
```

## Atenção para produção

Este é um **MVP para demonstração/projeto acadêmico**, não uma solução auditada de produção. Antes de uso real em eventos grandes, implemente autenticação por contas com hash de senha, proteção contra tentativas de login, trilha de auditoria, política de retenção e exclusão de dados (LGPD), HTTPS e `COOKIE_SECURE=true`, fila para envios externos e banco adequado à concorrência esperada. Mantenha as variáveis `.env` fora do Git e atualize a política de privacidade explicando o envio de tokens à goQR e ao Telegram. O código usa sessões e CSRF para proteger as ações administrativas.

### Fluxo resumido

`Inscrição` → `participantes + inscricoes` → `goQR` → `Telegram envia confirmação/QR` → `Leitura do QR` → `checkins` → `Telegram envia boas-vindas` → `mensagens`.

## Modelo de dados (relacionamentos)

```mermaid
erDiagram
  eventos ||--o{ inscricoes : recebe
  participantes ||--o{ inscricoes : realiza
  inscricoes ||--o| checkins : registra
  inscricoes ||--o{ mensagens : dispara
  eventos {
    INTEGER id PK
    TEXT titulo
    TEXT local
    TEXT data_inicio
    INTEGER vagas
  }
  participantes {
    INTEGER id PK
    TEXT nome
    TEXT email UK
  }
  inscricoes {
    INTEGER id PK
    INTEGER evento_id FK
    INTEGER participante_id FK
    TEXT token UK
    TEXT telegram_chat_id
  }
  checkins {
    INTEGER id PK
    INTEGER inscricao_id FK,UK
    TEXT realizado_em
  }
  mensagens {
    INTEGER id PK
    INTEGER inscricao_id FK
    TEXT tipo
    TEXT status
    TEXT texto
  }
```

### Atalho para Windows

Alternativamente, dê dois cliques em `iniciar_windows.bat` para criar o ambiente, instalar as dependências e iniciar o servidor. Na primeira execução, o Bloco de Notas abrirá o `.env` para você substituir os valores de segurança.
