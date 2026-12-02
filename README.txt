TROQUEI
=======

Site para trocar objetos entre pessoas. Cada usuario cria uma conta, anuncia
seus itens e procura algo que queira receber. Quando duas pessoas gostam de
itens uma da outra, o sistema registra uma combinacao e a troca pode ser
concluida.

Projeto academico pra ifpe, Roda no proprio computador, com Flask e SQLite.


REQUISITOS
----------
- Python 3.10 ou mais novo
- Flask 3 (instalado pelo requirements.txt)
- SQLite (ja vem com o Python)


COMO RODAR (no terminal, seja no vscode ou cmd, considerando que ja esta dentro da pasta certa)
----------
    python -m venv venv
    venv\Scripts\activate          (Windows; Linux/Mac: source venv/bin/activate)
    pip install -r requirements.txt
    python seed.py                 (cria dados de demonstracao)
    python app.py                  (abre em http://127.0.0.1:5000)

Contas de demonstracao (senha Troquei@123):
    ana@troquei.com
    bruno@troquei.com
    carla@troquei.com

Para recomecar do zero: pare o servidor, apague instance/troquei.db e rode
"python seed.py" de novo.


TESTES
------
    python -m unittest discover -s tests -v


MODULOS
-------
1. Usuarios
   Cadastro, entrada, saida, recuperacao de senha e perfil.
   - A senha e guardada apenas como hash.
   - O e-mail e unico.
   - Cadastro, entrada e recuperacao de senha usam CAPTCHA.
   - Ha bloqueio temporario apos 5 erros de senha.
   - Os formularios tem token CSRF e as paginas privadas exigem login.

2. Categorias e itens
   Cada usuario anuncia, edita e remove os proprios itens.
   - Existem 7 categorias prontas.
   - Cada item tem titulo, categoria, conservacao, descricao e foto
     (descricao e foto sao opcionais).
   - So o dono pode editar ou remover o item.
   - A foto aceita PNG, JPG ou WEBP de ate 2 MB.

3. Vitrine e combinacoes
   - Descobrir (/match): mostra itens de outras pessoas que estao
     disponiveis e ainda nao foram avaliados, com filtro por categoria.
     A pessoa arrasta a carta ou usa os botoes "Quero trocar" e "Passar".
   - Avaliacoes: cada decisao e salva no banco e nao pode ser repetida
     para o mesmo item.
   - Combinacao: se o dono do item curtido tambem curtiu um item de quem
     avaliou, o sistema cria a combinacao entre os dois itens e mostra
     "E um match!".
   - Minhas combinacoes (/combinacoes): lista as trocas da pessoa. Qualquer
     um dos dois participantes pode marcar a troca como concluida. Os dois
     itens passam a "trocado" e saem da vitrine.


BANCO DE DADOS
--------------
    users        contas de usuario
    categories   categorias dos itens
    items        itens anunciados (ligados ao dono e a categoria)
    swipes       avaliacoes "gostei" / "nao gostei"
    matches      combinacoes entre dois itens (ativa ou concluida)
    emails_demo  e-mails simulados (recuperacao de senha)


ESTRUTURA
---------
    app.py        rotas e regras do servidor
    models.py     banco de dados (tabelas e consultas)
    seed.py       dados de demonstracao
    templates/    paginas HTML (Jinja)
    static/       css, js e fotos enviadas
    tests/        testes automaticos
    instance/     banco de dados (troquei.db)
