"""Cria contas, itens, avaliações e uma combinação de demonstração (pode rodar várias vezes sem duplicar).

Uso:  python seed.py
"""
from werkzeug.security import generate_password_hash

import models
from app import create_app

SENHA_DEMO = "Troquei@123"
USUARIOS = [
    ("Ana Souza", "ana@troquei.com"),
    ("Bruno Lima", "bruno@troquei.com"),
    ("Carla Mendes", "carla@troquei.com"),
]

# e-mail  →  [(título, categoria, conservação, descrição)]
ITENS = {
    "ana@troquei.com": [
        ("Coleção Harry Potter (7 livros)", "Livros", "Usado", "Capa mole, todos em bom estado."),
        ("Fone de ouvido Bluetooth", "Eletrônicos", "Seminovo", "Bateria dura umas 8 horas."),
    ],
    "bruno@troquei.com": [
        ("Jaqueta jeans tamanho M", "Roupas e acessórios", "Usado", "Quase sem uso."),
        ("Bola de futebol de campo", "Esportes e lazer", "Seminovo", "Oficial, tamanho 5."),
    ],
    "carla@troquei.com": [
        ("Jogo de tabuleiro Detetive", "Brinquedos e jogos", "Novo", "Lacrado, ganhei repetido."),
        ("Luminária de mesa", "Casa e decoração", "Usado", "Funciona perfeitamente."),
    ],
}

app = create_app()
with app.app_context():
    for nome, email in USUARIOS:
        if models.buscar_por_email(email):
            print(f"já existe: {email}")
            continue
        models.criar_usuario(nome, email, generate_password_hash(SENHA_DEMO))
        print(f"criado:   {email}")
    categorias = {c["nome"]: c["id"] for c in models.listar_categorias()}
    for email, itens in ITENS.items():
        dono = models.buscar_por_email(email)
        if models.listar_itens_do_usuario(dono["id"]):
            continue
        for titulo, categoria, conservacao, descricao in itens:
            models.criar_item(dono["id"], categorias[categoria], titulo, descricao, conservacao, None)
            print(f"item:     {titulo}  ({email})")

    # Avaliações de exemplo: (quem avalia, título do item avaliado, ação)
    AVALIACOES = [
        ("ana@troquei.com", "Jaqueta jeans tamanho M", "gostei"),
        ("bruno@troquei.com", "Coleção Harry Potter (7 livros)", "gostei"),   # Ana e Bruno: combinação
        ("carla@troquei.com", "Bola de futebol de campo", "gostei"),          # Bruno ainda não respondeu
        ("ana@troquei.com", "Luminária de mesa", "nao_gostei"),
    ]
    db = models.get_db()
    for email, titulo, acao in AVALIACOES:
        quem = models.buscar_por_email(email)
        item = db.execute("SELECT id FROM items WHERE titulo = ?", (titulo,)).fetchone()
        if models.salvar_avaliacao(quem["id"], item["id"], acao):
            print(f"avaliação: {email} → {acao} → {titulo}")

    # Combinação pronta: Harry Potter (da Ana) ⇄ Jaqueta jeans (do Bruno)
    harry = db.execute("SELECT id FROM items WHERE titulo = ?", ("Coleção Harry Potter (7 livros)",)).fetchone()
    jaqueta = db.execute("SELECT id FROM items WHERE titulo = ?", ("Jaqueta jeans tamanho M",)).fetchone()
    if models.buscar_combinacao_do_par(harry["id"], jaqueta["id"]) is None:
        models.criar_combinacao(harry["id"], jaqueta["id"])
        print("combinação: Harry Potter ⇄ Jaqueta jeans")

    print(f"\nSenha das contas de demonstração: {SENHA_DEMO}")
