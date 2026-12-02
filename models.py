"""Acesso ao banco SQLite do módulo Usuários (responsável: João + Fernando).

Todas as consultas usam parâmetros (?) para evitar SQL injection.
"""
import os
import sqlite3
from datetime import datetime

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    nome         TEXT NOT NULL CHECK (length(nome) BETWEEN 2 AND 100),
    email        TEXT NOT NULL UNIQUE,
    senha_hash   TEXT NOT NULL,
    localizacao  TEXT,
    foto_perfil  TEXT,
    criado_em    TEXT NOT NULL,
    ultimo_login TEXT
);

-- Módulo 2: categorias fixas e itens anunciados para troca
CREATE TABLE IF NOT EXISTS categories (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    nome  TEXT NOT NULL UNIQUE,
    icone TEXT NOT NULL DEFAULT '📦'
);

CREATE TABLE IF NOT EXISTS items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id INTEGER NOT NULL REFERENCES categories(id),
    titulo      TEXT NOT NULL CHECK (length(titulo) BETWEEN 3 AND 100),
    descricao   TEXT,
    conservacao TEXT NOT NULL,
    foto        TEXT,
    estado      TEXT NOT NULL DEFAULT 'disponivel' CHECK (estado IN ('disponivel', 'trocado')),
    criado_em   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_items_user ON items(user_id);

-- Cartão 1: avaliações (gostei / não gostei). Cada pessoa avalia cada item só uma vez.
CREATE TABLE IF NOT EXISTS swipes (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    target_item_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    acao           TEXT NOT NULL CHECK (acao IN ('gostei', 'nao_gostei')),
    criado_em      TEXT NOT NULL,
    UNIQUE (user_id, target_item_id)
);

-- Cartão 2: combinações entre DOIS itens (item_a_id sempre menor que item_b_id)
CREATE TABLE IF NOT EXISTS matches (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    item_a_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    item_b_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    estado    TEXT NOT NULL DEFAULT 'ativo' CHECK (estado IN ('ativo', 'concluido')),
    criado_em TEXT NOT NULL,
    UNIQUE (item_a_id, item_b_id)
);

-- Caixa de e-mails de demonstração (substitui o envio real de e-mail)
CREATE TABLE IF NOT EXISTS emails_demo (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    para      TEXT NOT NULL,
    assunto   TEXT NOT NULL,
    corpo     TEXT NOT NULL,
    criado_em TEXT NOT NULL
);
"""


CATEGORIAS_PADRAO = [
    ("Livros", "📚"), ("Roupas e acessórios", "👕"), ("Eletrônicos", "🎧"),
    ("Casa e decoração", "🏠"), ("Esportes e lazer", "⚽"),
    ("Brinquedos e jogos", "🧩"), ("Outros", "📦"),
]


class EmailJaExiste(Exception):
    """Já existe uma conta com este e-mail."""


def agora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_erro=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(app):
    """Cria as tabelas se ainda não existirem."""
    os.makedirs(os.path.dirname(app.config["DATABASE"]), exist_ok=True)
    con = sqlite3.connect(app.config["DATABASE"])
    con.executescript(SCHEMA)
    con.executemany("INSERT OR IGNORE INTO categories (nome, icone) VALUES (?, ?)", CATEGORIAS_PADRAO)
    con.commit()
    con.close()


# ----------------------------------------------------------------- usuários
def buscar_por_id(user_id):
    return get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def buscar_por_email(email):
    return get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()


def criar_usuario(nome, email, senha_hash):
    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO users (nome, email, senha_hash, criado_em) VALUES (?, ?, ?, ?)",
            (nome, email, senha_hash, agora()),
        )
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        raise EmailJaExiste(email)
    return cur.lastrowid


def atualizar_perfil(user_id, nome, localizacao, foto_perfil):
    db = get_db()
    db.execute(
        "UPDATE users SET nome = ?, localizacao = ?, foto_perfil = ? WHERE id = ?",
        (nome, localizacao, foto_perfil, user_id),
    )
    db.commit()


def atualizar_senha(user_id, senha_hash):
    db = get_db()
    db.execute("UPDATE users SET senha_hash = ? WHERE id = ?", (senha_hash, user_id))
    db.commit()


def registrar_login(user_id):
    db = get_db()
    db.execute("UPDATE users SET ultimo_login = ? WHERE id = ?", (agora(), user_id))
    db.commit()


# -------------------------------------------------------- e-mails de demonstração
def guardar_email_demo(para, assunto, corpo):
    db = get_db()
    db.execute(
        "INSERT INTO emails_demo (para, assunto, corpo, criado_em) VALUES (?, ?, ?, ?)",
        (para, assunto, corpo, agora()),
    )
    db.commit()


def listar_emails_demo(limite=20):
    return get_db().execute(
        "SELECT * FROM emails_demo ORDER BY id DESC LIMIT ?", (limite,)
    ).fetchall()


# ---------------------------------------------------------------- categorias
def listar_categorias():
    return get_db().execute("SELECT * FROM categories ORDER BY id").fetchall()


def buscar_categoria(category_id):
    return get_db().execute("SELECT * FROM categories WHERE id = ?", (category_id,)).fetchone()


# --------------------------------------------------------------------- itens
_ITEM_SQL = """
    SELECT i.*, c.nome AS categoria_nome, c.icone AS categoria_icone
    FROM items i JOIN categories c ON c.id = i.category_id
"""


def criar_item(user_id, category_id, titulo, descricao, conservacao, foto):
    db = get_db()
    cur = db.execute(
        "INSERT INTO items (user_id, category_id, titulo, descricao, conservacao, foto, criado_em) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (user_id, category_id, titulo, descricao, conservacao, foto, agora()),
    )
    db.commit()
    return cur.lastrowid


def buscar_item(item_id):
    return get_db().execute(_ITEM_SQL + " WHERE i.id = ?", (item_id,)).fetchone()


def listar_itens_do_usuario(user_id):
    return get_db().execute(
        _ITEM_SQL + " WHERE i.user_id = ? ORDER BY i.id DESC", (user_id,)
    ).fetchall()


def atualizar_item(item_id, category_id, titulo, descricao, conservacao, foto):
    db = get_db()
    db.execute(
        "UPDATE items SET category_id = ?, titulo = ?, descricao = ?, conservacao = ?, foto = ? "
        "WHERE id = ?",
        (category_id, titulo, descricao, conservacao, foto, item_id),
    )
    db.commit()


def remover_item(item_id):
    db = get_db()
    db.execute("DELETE FROM items WHERE id = ?", (item_id,))
    db.commit()


# ------------------------------------------------------- vitrine e avaliações
def listar_vitrine(user_id, category_id=None):
    """Itens de OUTRAS pessoas, disponíveis e que este usuário ainda não avaliou."""
    sql = """
        SELECT i.*, c.nome AS categoria_nome, u.nome AS dono_nome, u.localizacao AS dono_local
        FROM items i
        JOIN categories c ON c.id = i.category_id
        JOIN users u ON u.id = i.user_id
        WHERE i.user_id != ?
          AND i.estado = 'disponivel'
          AND i.id NOT IN (SELECT target_item_id FROM swipes WHERE user_id = ?)
    """
    parametros = [user_id, user_id]
    if category_id is not None:
        sql += " AND i.category_id = ?"
        parametros.append(category_id)
    sql += " ORDER BY i.id DESC"
    return get_db().execute(sql, parametros).fetchall()


def salvar_avaliacao(user_id, item_id, acao):
    """Grava 'gostei' ou 'nao_gostei'. Devolve False se este usuário já avaliou o item."""
    db = get_db()
    try:
        db.execute(
            "INSERT INTO swipes (user_id, target_item_id, acao, criado_em) VALUES (?, ?, ?, ?)",
            (user_id, item_id, acao, agora()),
        )
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        return False
    return True


def itens_meus_que_o_dono_curtiu(meu_id, dono_id):
    """Itens DISPONÍVEIS de 'meu_id' que 'dono_id' marcou como 'gostei'."""
    return get_db().execute(
        """SELECT i.* FROM swipes s
           JOIN items i ON i.id = s.target_item_id
           WHERE s.user_id = ? AND s.acao = 'gostei'
             AND i.user_id = ? AND i.estado = 'disponivel'
           ORDER BY s.id""",
        (dono_id, meu_id),
    ).fetchall()


# ------------------------------------------------------------- combinações
def buscar_combinacao_do_par(item1_id, item2_id):
    """Procura uma combinação entre dois itens (a ordem dos ids não importa)."""
    menor, maior = min(item1_id, item2_id), max(item1_id, item2_id)
    return get_db().execute(
        "SELECT * FROM matches WHERE item_a_id = ? AND item_b_id = ?", (menor, maior)
    ).fetchone()


def criar_combinacao(item1_id, item2_id):
    menor, maior = min(item1_id, item2_id), max(item1_id, item2_id)
    db = get_db()
    cur = db.execute(
        "INSERT INTO matches (item_a_id, item_b_id, criado_em) VALUES (?, ?, ?)",
        (menor, maior, agora()),
    )
    db.commit()
    return cur.lastrowid


def buscar_combinacao_por_id(match_id):
    """Combinação com os dois donos e o estado dos dois itens (para conferir permissões)."""
    return get_db().execute(
        """SELECT m.*, a.user_id AS a_dono, b.user_id AS b_dono,
                  a.estado AS a_estado, b.estado AS b_estado
           FROM matches m
           JOIN items a ON a.id = m.item_a_id
           JOIN items b ON b.id = m.item_b_id
           WHERE m.id = ?""",
        (match_id,),
    ).fetchone()


def listar_combinacoes_do_usuario(user_id):
    """Combinações de quem está logado: 'meu' = item dele, 'outro' = item da outra pessoa."""
    return get_db().execute(
        """SELECT m.id, m.estado, m.criado_em,
                  meu.titulo AS meu_titulo, meu.foto AS meu_foto, meu.estado AS meu_estado,
                  outro.titulo AS outro_titulo, outro.foto AS outro_foto,
                  outro.estado AS outro_estado, u.nome AS outro_dono
           FROM matches m
           JOIN items meu ON meu.user_id = ?
                         AND (meu.id = m.item_a_id OR meu.id = m.item_b_id)
           JOIN items outro ON (outro.id = m.item_a_id OR outro.id = m.item_b_id)
                           AND outro.id != meu.id
           JOIN users u ON u.id = outro.user_id
           ORDER BY m.id DESC""",
        (user_id,),
    ).fetchall()


def concluir_combinacao(match_id, item_a_id, item_b_id):
    """Combinação vira 'concluido' e os dois itens viram 'trocado' (tudo numa gravação só)."""
    db = get_db()
    db.execute("UPDATE matches SET estado = 'concluido' WHERE id = ?", (match_id,))
    db.execute("UPDATE items SET estado = 'trocado' WHERE id = ? OR id = ?", (item_a_id, item_b_id))
    db.commit()
