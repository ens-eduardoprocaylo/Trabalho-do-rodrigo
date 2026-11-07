PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS eventos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    titulo TEXT NOT NULL,
    descricao TEXT NOT NULL DEFAULT '',
    local TEXT NOT NULL,
    data_inicio TEXT NOT NULL,
    vagas INTEGER CHECK (vagas IS NULL OR vagas > 0),
    criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS participantes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS inscricoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    evento_id INTEGER NOT NULL REFERENCES eventos(id) ON DELETE CASCADE,
    participante_id INTEGER NOT NULL REFERENCES participantes(id) ON DELETE CASCADE,
    token TEXT NOT NULL UNIQUE,
    telegram_chat_id TEXT,
    criado_em TEXT NOT NULL,
    UNIQUE (evento_id, participante_id)
);

CREATE TABLE IF NOT EXISTS checkins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    inscricao_id INTEGER NOT NULL UNIQUE REFERENCES inscricoes(id) ON DELETE CASCADE,
    realizado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mensagens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    inscricao_id INTEGER NOT NULL REFERENCES inscricoes(id) ON DELETE CASCADE,
    tipo TEXT NOT NULL CHECK (tipo IN ('confirmacao', 'boas_vindas')),
    canal TEXT NOT NULL DEFAULT 'telegram',
    texto TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente', 'enviada', 'erro')),
    erro TEXT,
    criada_em TEXT NOT NULL,
    enviada_em TEXT,
    UNIQUE (inscricao_id, tipo)
);

CREATE INDEX IF NOT EXISTS idx_inscricoes_evento ON inscricoes(evento_id);
CREATE INDEX IF NOT EXISTS idx_checkins_inscricao ON checkins(inscricao_id);
CREATE INDEX IF NOT EXISTS idx_mensagens_status ON mensagens(status);
