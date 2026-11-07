"""EventoCheck: inscrições + QR pela goQR + bot Telegram + check-in seguro."""
import hmac
import os
import re
import secrets
import sqlite3
import sys
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from dotenv import load_dotenv
from flask import (Flask, abort, flash, g, jsonify, redirect, render_template,
                   request, session, url_for)

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / '.env')


def now_utc():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def create_app(test_config=None):
    app = Flask(__name__, template_folder='templates', static_folder='static')
    app.config.update(
        SECRET_KEY=os.environ.get('SECRET_KEY') or secrets.token_hex(32),
        DATABASE_PATH=os.environ.get('DATABASE_PATH', str(ROOT / 'eventocheck.sqlite3')),
        ADMIN_PASSWORD=os.environ.get('ADMIN_PASSWORD', ''),
        TELEGRAM_BOT_TOKEN=os.environ.get('TELEGRAM_BOT_TOKEN', '').strip(),
        TELEGRAM_BOT_USERNAME=os.environ.get('TELEGRAM_BOT_USERNAME', '').strip().lstrip('@'),
        TELEGRAM_WEBHOOK_SECRET=os.environ.get('TELEGRAM_WEBHOOK_SECRET', '').strip(),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
        SESSION_COOKIE_SECURE=os.environ.get('COOKIE_SECURE', 'false').lower() == 'true',
        MAX_CONTENT_LENGTH=64 * 1024,
    )
    if test_config:
        app.config.update(test_config)

    def db():
        if 'db' not in g:
            con = sqlite3.connect(app.config['DATABASE_PATH'], timeout=10)
            con.row_factory = sqlite3.Row
            con.execute('PRAGMA foreign_keys=ON')
            con.execute('PRAGMA busy_timeout=10000')
            g.db = con
        return g.db

    @app.teardown_appcontext
    def close_db(_error):
        connection = g.pop('db', None)
        if connection is not None:
            connection.close()

    with app.app_context():
        con = db()
        con.executescript((ROOT / 'schema.sql').read_text(encoding='utf-8'))
        con.commit()

    def csrf_token():
        if '_csrf' not in session:
            session['_csrf'] = secrets.token_urlsafe(24)
        return session['_csrf']

    def require_csrf():
        supplied = request.headers.get('X-CSRF-Token') or request.form.get('_csrf', '')
        if not hmac.compare_digest(str(supplied), csrf_token()):
            abort(400, 'Token de segurança inválido; atualize a página.')

    def admin_required(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not session.get('admin'):
                if request.path.startswith('/api/'):
                    return jsonify(error='Autenticação necessária.'), 401
                return redirect(url_for('login', next=request.path))
            return fn(*args, **kwargs)
        return wrapper

    def qr_payload(token):
        return 'EVCHK:' + token

    def qr_url(token):
        return 'https://api.qrserver.com/v1/create-qr-code/?' + urlencode({
            'data': qr_payload(token), 'size': '360x360', 'format': 'png',
            'charset-source': 'UTF-8', 'qzone': '4', 'ecc': 'M'
        })

    def telegram_api(method, payload):
        token = app.config['TELEGRAM_BOT_TOKEN']
        if not token:
            raise RuntimeError('Bot do Telegram não configurado.')
        import json
        endpoint = f'https://api.telegram.org/bot{token}/{method}'
        body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        req = Request(endpoint, data=body,
                      headers={'Content-Type': 'application/json'}, method='POST')
        try:
            with urlopen(req, timeout=8) as response:
                result = json.loads(response.read().decode('utf-8'))
            if not result.get('ok'):
                raise RuntimeError('Telegram recusou a mensagem.')
            return result
        except (HTTPError, URLError) as exc:
            raise RuntimeError('Falha ao comunicar com o Telegram.') from exc

    def record_message(inscricao_id, kind, text):
        con = db()
        con.execute('''INSERT INTO mensagens (inscricao_id, tipo, texto, criada_em)
                       VALUES (?, ?, ?, ?)
                       ON CONFLICT(inscricao_id, tipo) DO UPDATE SET texto=excluded.texto''',
                    (inscricao_id, kind, text, now_utc()))
        con.commit()

    def message_status(inscricao_id, kind, status, error=None):
        con = db()
        con.execute('''UPDATE mensagens SET status=?, erro=?, enviada_em=?
                       WHERE inscricao_id=? AND tipo=?''',
                    (status, (error or '')[:240] if error else None,
                     now_utc() if status == 'enviada' else None,
                     inscricao_id, kind))
        con.commit()

    def send_registration(reg):
        title = reg['titulo']
        name = reg['nome']
        body = (f'✅ Inscrição confirmada!\n\nOlá, {name}!\n'
                f'Evento: {title}\nLocal: {reg["local"]}\n'
                f'Data: {reg["data_inicio"].replace("T", " às ")}\n\n'
                'Apresente este QR Code na entrada. Ele é pessoal e vale para um único check-in.')
        record_message(reg['id'], 'confirmacao', body)
        try:
            telegram_api('sendPhoto', {
                'chat_id': reg['telegram_chat_id'],
                'photo': qr_url(reg['token']),
                'caption': body,
            })
            message_status(reg['id'], 'confirmacao', 'enviada')
            return True
        except RuntimeError as exc:
            message_status(reg['id'], 'confirmacao', 'erro', str(exc))
            return False

    def send_welcome(reg):
        text = f'🎉 Check-in realizado! Seja bem-vindo(a), {reg["nome"]}, ao evento {reg["titulo"]}!'
        record_message(reg['id'], 'boas_vindas', text)
        if not reg['telegram_chat_id']:
            return 'pendente'
        try:
            telegram_api('sendMessage', {'chat_id': reg['telegram_chat_id'], 'text': text})
            message_status(reg['id'], 'boas_vindas', 'enviada')
            return 'enviada'
        except RuntimeError as exc:
            message_status(reg['id'], 'boas_vindas', 'erro', str(exc))
            return 'erro'

    def get_registration_by_token(token):
        return db().execute('''SELECT i.*, p.nome, p.email, e.titulo, e.local, e.data_inicio,
                                    c.realizado_em as checkin_em
                             FROM inscricoes i
                             JOIN participantes p ON p.id=i.participante_id
                             JOIN eventos e ON e.id=i.evento_id
                             LEFT JOIN checkins c ON c.inscricao_id=i.id
                             WHERE i.token=?''', (token,)).fetchone()

    def create_registration(event_id, name, email):
        name = ' '.join(str(name or '').strip().split())
        email = str(email or '').strip().lower()
        if not 2 <= len(name) <= 100:
            return None, 'O nome deve ter de 2 a 100 caracteres.', 400
        if len(email) > 254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
            return None, 'Informe um e-mail válido.', 400

        con = db()
        try:
            con.execute('BEGIN IMMEDIATE')
            event = con.execute('SELECT * FROM eventos WHERE id=?', (event_id,)).fetchone()
            if event is None:
                con.rollback()
                return None, 'Evento não encontrado.', 404
            total = con.execute('SELECT COUNT(*) FROM inscricoes WHERE evento_id=?',
                                (event_id,)).fetchone()[0]
            if event['vagas'] and total >= event['vagas']:
                con.rollback()
                return None, 'As vagas deste evento estão esgotadas.', 409
            participant = con.execute('SELECT id FROM participantes WHERE email=?',
                                      (email,)).fetchone()
            if participant:
                participant_id = participant['id']
                exists = con.execute('''SELECT id FROM inscricoes WHERE participante_id=? AND evento_id=?''',
                                     (participant_id, event_id)).fetchone()
                if exists:
                    con.rollback()
                    return None, 'Este e-mail já possui inscrição neste evento.', 409
                con.execute('UPDATE participantes SET nome=? WHERE id=?',
                            (name, participant_id))
            else:
                participant_id = con.execute('''INSERT INTO participantes (nome, email, criado_em)
                                            VALUES (?, ?, ?)''',
                                         (name, email, now_utc())).lastrowid
            token = secrets.token_urlsafe(24)
            inscription_id = con.execute('''INSERT INTO inscricoes
                (evento_id, participante_id, token, criado_em) VALUES (?, ?, ?, ?)''',
                (event_id, participant_id, token, now_utc())).lastrowid
            con.execute('''INSERT INTO mensagens
                (inscricao_id, tipo, texto, status, criada_em) VALUES (?, ?, ?, ?, ?)''',
                (inscription_id, 'confirmacao',
                 'Inscrição registrada. Aguardando vínculo com o bot para envio do QR Code.',
                 'pendente', now_utc()))
            con.commit()
            return token, None, 201
        except sqlite3.Error:
            con.rollback()
            raise

    @app.context_processor
    def shared_template_values():
        return {'csrf_token': csrf_token, 'bot_username': app.config['TELEGRAM_BOT_USERNAME'],
                'qr_url': qr_url}

    @app.get('/')
    def home():
        events = db().execute('''SELECT e.*,
                                (SELECT COUNT(*) FROM inscricoes i WHERE i.evento_id=e.id) inscritos
                                FROM eventos e ORDER BY e.data_inicio ASC''').fetchall()
        return render_template('home.html', events=events)

    @app.get('/evento/<int:event_id>')
    def event_page(event_id):
        event = db().execute('''SELECT e.*,
                               (SELECT COUNT(*) FROM inscricoes i WHERE i.evento_id=e.id) inscritos
                               FROM eventos e WHERE e.id=?''', (event_id,)).fetchone()
        if not event:
            abort(404)
        return render_template('event.html', event=event)

    @app.post('/evento/<int:event_id>/inscrever')
    def signup(event_id):
        require_csrf()
        token, error, code = create_registration(event_id, request.form.get('nome'),
                                                   request.form.get('email'))
        if error:
            flash(error, 'error')
            if code == 404:
                abort(404)
            return redirect(url_for('event_page', event_id=event_id))
        reg = get_registration_by_token(token)
        bot_link = None
        if app.config['TELEGRAM_BOT_USERNAME']:
            bot_link = f'https://t.me/{app.config["TELEGRAM_BOT_USERNAME"]}?start=ins_{token}'
        return render_template('success.html', reg=reg, bot_link=bot_link,
                               qr_payload=qr_payload(token))

    @app.post('/api/eventos/<int:event_id>/inscricoes')
    def signup_api(event_id):
        require_csrf()
        data = request.get_json(silent=True) or {}
        token, error, code = create_registration(event_id, data.get('nome'), data.get('email'))
        if error:
            return jsonify(error=error), code
        return jsonify(mensagem='Inscrição realizada.', token=qr_payload(token),
                       qr_code_url=qr_url(token)), 201

    @app.route('/admin/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            require_csrf()
            correct = app.config['ADMIN_PASSWORD']
            supplied = str(request.form.get('senha', ''))
            if correct and hmac.compare_digest(supplied, correct):
                session.clear()
                session['admin'] = True
                csrf_token()
                return redirect(url_for('admin'))
            flash('Senha inválida ou painel não configurado.', 'error')
        return render_template('login.html')

    @app.post('/admin/sair')
    @admin_required
    def logout():
        require_csrf()
        session.clear()
        return redirect(url_for('home'))

    @app.get('/admin')
    @admin_required
    def admin():
        events = db().execute('''SELECT e.*,
                         (SELECT COUNT(*) FROM inscricoes i WHERE i.evento_id=e.id) inscritos,
                         (SELECT COUNT(*) FROM checkins c JOIN inscricoes i ON i.id=c.inscricao_id
                          WHERE i.evento_id=e.id) presencas
                         FROM eventos e ORDER BY e.data_inicio DESC''').fetchall()
        totals = dict(eventos=len(events), inscritos=sum(e['inscritos'] for e in events),
                      presencas=sum(e['presencas'] for e in events))
        return render_template('admin.html', events=events, totals=totals)

    @app.post('/admin/eventos')
    @admin_required
    def create_event():
        require_csrf()
        title = ' '.join(request.form.get('titulo', '').strip().split())
        place = ' '.join(request.form.get('local', '').strip().split())
        date = request.form.get('data_inicio', '').strip()
        desc = request.form.get('descricao', '').strip()[:2000]
        capacity = request.form.get('vagas', '').strip()
        try:
            datetime.fromisoformat(date)
            cap = int(capacity) if capacity else None
            if not 3 <= len(title) <= 120 or not 2 <= len(place) <= 180 or cap is not None and not 1 <= cap <= 100000:
                raise ValueError()
        except ValueError:
            flash('Revise título, local, data e número de vagas.', 'error')
            return redirect(url_for('admin'))
        db().execute('''INSERT INTO eventos (titulo, descricao, local, data_inicio, vagas, criado_em)
                        VALUES (?, ?, ?, ?, ?, ?)''',
                     (title, desc, place, date, cap, now_utc()))
        db().commit()
        flash('Evento criado com sucesso!', 'success')
        return redirect(url_for('admin'))

    @app.get('/admin/evento/<int:event_id>')
    @admin_required
    def roster(event_id):
        event = db().execute('SELECT * FROM eventos WHERE id=?', (event_id,)).fetchone()
        if not event:
            abort(404)
        regs = db().execute('''SELECT i.id, i.criado_em, i.telegram_chat_id, p.nome, p.email,
                             c.realizado_em, mc.status AS confirmacao, mb.status AS boas_vindas
                             FROM inscricoes i JOIN participantes p ON p.id=i.participante_id
                             LEFT JOIN checkins c ON c.inscricao_id=i.id
                             LEFT JOIN mensagens mc ON mc.inscricao_id=i.id AND mc.tipo='confirmacao'
                             LEFT JOIN mensagens mb ON mb.inscricao_id=i.id AND mb.tipo='boas_vindas'
                             WHERE i.evento_id=? ORDER BY p.nome COLLATE NOCASE''',
                            (event_id,)).fetchall()
        return render_template('roster.html', event=event, regs=regs)

    @app.get('/admin/leitor/<int:event_id>')
    @admin_required
    def scanner(event_id):
        event = db().execute('SELECT * FROM eventos WHERE id=?', (event_id,)).fetchone()
        if not event:
            abort(404)
        return render_template('scanner.html', event=event)

    @app.post('/api/admin/checkin')
    @admin_required
    def checkin():
        require_csrf()
        data = request.get_json(silent=True) or {}
        try:
            event_id = int(data.get('evento_id'))
        except (TypeError, ValueError):
            return jsonify(error='Evento inválido.'), 400
        payload = str(data.get('codigo', '')).strip()
        token = payload.removeprefix('EVCHK:')
        if not re.fullmatch(r'[A-Za-z0-9_-]{28,64}', token):
            return jsonify(error='QR Code inválido.'), 400
        con = db()
        con.execute('BEGIN IMMEDIATE')
        try:
            reg = get_registration_by_token(token)
            if not reg or reg['evento_id'] != event_id:
                con.rollback()
                return jsonify(error='Inscrição não encontrada para este evento.'), 404
            if reg['checkin_em']:
                con.rollback()
                return jsonify(error='Check-in já realizado.', nome=reg['nome'],
                               realizado_em=reg['checkin_em']), 409
            con.execute('INSERT INTO checkins (inscricao_id, realizado_em) VALUES (?, ?)',
                        (reg['id'], now_utc()))
            con.commit()
        except sqlite3.Error:
            con.rollback()
            raise
        status = send_welcome(reg)
        return jsonify(mensagem='Check-in realizado!', nome=reg['nome'],
                       evento=reg['titulo'], mensagem_bot=status), 201

    @app.post('/telegram/webhook')
    def telegram_webhook():
        secret = app.config['TELEGRAM_WEBHOOK_SECRET']
        given = request.headers.get('X-Telegram-Bot-Api-Secret-Token', '')
        if not secret or not hmac.compare_digest(secret, given):
            abort(403)
        update = request.get_json(silent=True) or {}
        msg = update.get('message') or {}
        chat = msg.get('chat') or {}
        chat_id = chat.get('id')
        cmd = str(msg.get('text') or '').strip()
        if not chat_id or chat.get('type') != 'private':
            return jsonify(ok=True)
        if cmd.startswith('/start ins_'):
            token = cmd[len('/start ins_'):].strip()
            if not re.fullmatch(r'[A-Za-z0-9_-]{28,64}', token):
                telegram_api('sendMessage', {'chat_id': chat_id, 'text': 'Link de inscrição inválido.'})
                return jsonify(ok=True)
            con = db()
            con.execute('BEGIN IMMEDIATE')
            reg = get_registration_by_token(token)
            if not reg:
                con.rollback()
                telegram_api('sendMessage', {'chat_id': chat_id, 'text': 'Inscrição não encontrada.'})
                return jsonify(ok=True)
            if reg['telegram_chat_id'] and reg['telegram_chat_id'] != str(chat_id):
                con.rollback()
                telegram_api('sendMessage', {'chat_id': chat_id,
                                             'text': 'Esta inscrição já está vinculada a outra conta.'})
                return jsonify(ok=True)
            con.execute('UPDATE inscricoes SET telegram_chat_id=? WHERE id=?',
                        (str(chat_id), reg['id']))
            con.commit()
            reg = get_registration_by_token(token)
            delivered = send_registration(reg)
            if not delivered:
                telegram_api('sendMessage', {'chat_id': chat_id,
                             'text': 'Não consegui gerar seu QR agora. Abra o link de confirmação novamente.'})
            elif reg['checkin_em']:
                send_welcome(reg)
        elif cmd.startswith('/start') or cmd.startswith('/ajuda'):
            telegram_api('sendMessage', {'chat_id': chat_id,
                         'text': 'Olá! Faça sua inscrição pelo site do EventoCheck e abra o botão "Receber no Telegram" para obter seu QR Code.'})
        return jsonify(ok=True)

    @app.errorhandler(404)
    def not_found(_):
        return render_template('error.html', message='Página não encontrada.'), 404

    @app.errorhandler(400)
    def invalid_request(error):
        if request.path.startswith('/api/'):
            return jsonify(error=getattr(error, 'description', 'Requisição inválida.')), 400
        return render_template('error.html', message=str(getattr(error, 'description', 'Requisição inválida.'))), 400

    return app


app = create_app()

if __name__ == '__main__':
    if not app.config['ADMIN_PASSWORD']:
        print('AVISO: ADMIN_PASSWORD não definido; acesso administrativo ficará desativado.')
    if not os.environ.get('SECRET_KEY'):
        print('AVISO: SECRET_KEY ausente; defina uma chave persistente no .env.')
    app.run(host='127.0.0.1', port=int(os.environ.get('PORT', '5000')), debug=False)
