"""RPG Guilda: gerenciamento de campanhas e fichas de personagens de RPG.

Flask + SQLite. Para rodar:  python app.py
"""
import os
import secrets
import sqlite3
from functools import wraps

from flask import (Flask, abort, flash, g, jsonify, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "database.db")

app = Flask(__name__)
# Em produção, defina a variável de ambiente SECRET_KEY com um valor aleatório.
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "jqrsm")


# ---------------------------------------------------------------------------
# Banco de dados
# ---------------------------------------------------------------------------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")  # o SQLite deixa isso desligado por padrão
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


SEED = {
    "classe": [
        ("Guerreiro", "Combatente de linha de frente, resistente e treinado em armas."),
        ("Mago", "Estudioso das artes arcanas, frágil, mas devastador à distância."),
        ("Ladino", "Ágil e furtivo, especialista em emboscadas e fechaduras."),
        ("Clérigo", "Servo de uma divindade, cura aliados e enfrenta mortos-vivos."),
        ("Arqueiro", "Atirador preciso que domina o combate à distância."),
        ("Bardo", "Artista e diplomata, inspira aliados com música e histórias."),
    ],
    "habilidade": [
        ("Golpe poderoso", "Um ataque corpo a corpo com toda a força.", 12, 5),
        ("Bola de fogo", "Explosão de chamas que atinge uma área.", 25, 12),
        ("Cura leve", "Restaura o fôlego de um aliado tocado.", 0, 8),
        ("Ataque furtivo", "Golpe pelas costas contra um alvo distraído.", 18, 6),
        ("Flecha precisa", "Disparo mirado que ignora parte da armadura.", 14, 4),
        ("Canção de coragem", "Inspira os aliados próximos antes da batalha.", 0, 6),
    ],
    "item": [
        ("Espada longa", "Lâmina de aço de uma mão e meia.", "Arma"),
        ("Cajado arcano", "Foco para conjuração, gravado com runas.", "Arma"),
        ("Arco curto", "Leve e silencioso, bom para caçadas.", "Arma"),
        ("Armadura de couro", "Proteção leve que não atrapalha os movimentos.", "Armadura"),
        ("Poção de cura", "Frasco vermelho que fecha ferimentos.", "Consumível"),
        ("Corda de seda", "Quinze metros de corda resistente.", "Equipamento"),
    ],
}


def init_db():
    """Cria as tabelas (se não existirem) e popula o catálogo inicial."""
    db = sqlite3.connect(DATABASE)
    with open(os.path.join(BASE_DIR, "schema.sql"), encoding="utf-8") as f:
        db.executescript(f.read())
    if db.execute("SELECT COUNT(*) FROM classe").fetchone()[0] == 0:
        db.executemany("INSERT INTO classe (nome, descricao) VALUES (?, ?)", SEED["classe"])
        db.executemany(
            "INSERT INTO habilidade (nome, descricao, dano, custo_mana) VALUES (?, ?, ?, ?)",
            SEED["habilidade"])
        db.executemany("INSERT INTO item (nome, descricao, tipo) VALUES (?, ?, ?)", SEED["item"])
    db.commit()
    db.close()


# ---------------------------------------------------------------------------
# Sessão, segurança e utilitários
# ---------------------------------------------------------------------------
@app.before_request
def carregar_usuario():
    g.user = None
    uid = session.get("user_id")
    if uid is not None:
        g.user = get_db().execute(
            "SELECT id_usuario, nome, email FROM usuario WHERE id_usuario = ?", (uid,)
        ).fetchone()
        if g.user is None:
            session.clear()


@app.before_request
def proteger_csrf():
    """Exige o token CSRF em toda requisição que altera dados."""
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        enviado = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
        esperado = session.get("csrf_token")
        if not esperado or not enviado or not secrets.compare_digest(enviado, esperado):
            abort(400, "Sessão expirada ou formulário inválido. Recarregue a página e tente de novo.")


@app.context_processor
def injetar_template():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return {"csrf_token": session["csrf_token"], "usuario": g.get("user")}


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if g.user is None:
            flash("Entre na sua conta para continuar.", "aviso")
            return redirect(url_for("login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)
    return wrapper


def para_int(valor, minimo=0, padrao=None):
    """Converte para inteiro >= minimo; devolve `padrao` se for inválido."""
    try:
        n = int(str(valor).strip())
    except (TypeError, ValueError):
        return padrao
    return n if n >= minimo else padrao


def texto(campo, limite):
    return (request.form.get(campo) or "").strip()[:limite]


def destino_seguro(url):
    return url if url and url.startswith("/") and not url.startswith("//") else None


@app.template_filter("data_br")
def data_br(valor):
    """2026-11-25 -> 25/11/2026"""
    partes = str(valor or "").split("-")
    return "/".join(reversed(partes)) if len(partes) == 3 else (valor or "")


@app.errorhandler(400)
@app.errorhandler(404)
def erro_pagina(e):
    return render_template("erro.html", erro=e), e.code


# ---------------------------------------------------------------------------
# Acesso a dados com checagem de dono (cada usuário só vê o que é seu)
# ---------------------------------------------------------------------------
def campanha_do_usuario(id_campanha):
    c = get_db().execute(
        "SELECT * FROM campanha WHERE id_campanha = ? AND id_usuario = ?",
        (id_campanha, g.user["id_usuario"])).fetchone()
    if c is None:
        abort(404)
    return c


def personagem_do_usuario(id_personagem):
    p = get_db().execute(
        """SELECT p.*, c.nome AS campanha_nome, cl.nome AS classe_nome, cl.descricao AS classe_descricao
           FROM personagem p
           JOIN campanha c ON c.id_campanha = p.id_campanha
           JOIN classe cl ON cl.id_classe = p.id_classe
           WHERE p.id_personagem = ? AND c.id_usuario = ?""",
        (id_personagem, g.user["id_usuario"])).fetchone()
    if p is None:
        abort(404)
    return p


# ---------------------------------------------------------------------------
# Autenticação (RF01, RF02)
# ---------------------------------------------------------------------------
@app.route("/cadastro", methods=["GET", "POST"])
def cadastro():
    if g.user:
        return redirect(url_for("campanhas"))
    if request.method == "POST":
        nome, email = texto("nome", 100), texto("email", 100).lower()
        senha, confirmar = request.form.get("senha", ""), request.form.get("confirmar", "")
        erro = None
        if not nome or not email or "@" not in email:
            erro = "Informe seu nome e um e-mail válido."
        elif len(senha) < 6:
            erro = "A senha precisa ter pelo menos 6 caracteres."
        elif senha != confirmar:
            erro = "As senhas não são iguais."
        if not erro:
            db = get_db()
            try:
                cur = db.execute(
                    "INSERT INTO usuario (nome, email, senha) VALUES (?, ?, ?)",
                    (nome, email, generate_password_hash(senha)))
                db.commit()
            except sqlite3.IntegrityError:
                erro = "Já existe uma conta com esse e-mail."
            else:
                session.clear()
                session["user_id"] = cur.lastrowid
                flash(f"Conta criada. Bem-vindo à guilda, {nome}!", "ok")
                return redirect(url_for("campanhas"))
        flash(erro, "erro")
        return render_template("cadastro.html", form=request.form), 400
    return render_template("cadastro.html", form={})


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("campanhas"))
    if request.method == "POST":
        email, senha = texto("email", 100).lower(), request.form.get("senha", "")
        u = get_db().execute("SELECT * FROM usuario WHERE email = ?", (email,)).fetchone()
        if u and check_password_hash(u["senha"], senha):
            session.clear()
            session["user_id"] = u["id_usuario"]
            return redirect(destino_seguro(request.args.get("next")) or url_for("campanhas"))
        flash("E-mail ou senha incorretos.", "erro")
        return render_template("login.html", form=request.form), 401
    return render_template("login.html", form={})


@app.route("/sair", methods=["POST"])
def sair():
    session.clear()
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Campanhas (RF03)
# ---------------------------------------------------------------------------
@app.route("/")
def inicio():
    return redirect(url_for("campanhas" if g.user else "login"))


@app.route("/campanhas")
@login_required
def campanhas():
    lista = get_db().execute(
        """SELECT c.*, COUNT(p.id_personagem) AS total_personagens
           FROM campanha c LEFT JOIN personagem p ON p.id_campanha = c.id_campanha
           WHERE c.id_usuario = ? GROUP BY c.id_campanha ORDER BY c.id_campanha DESC""",
        (g.user["id_usuario"],)).fetchall()
    return render_template("campanhas.html", campanhas=lista)


@app.route("/campanhas/nova", methods=["GET", "POST"])
@login_required
def nova_campanha():
    if request.method == "POST":
        nome, descricao = texto("nome", 100), texto("descricao", 2000)
        if not nome:
            flash("Dê um nome à campanha.", "erro")
            return render_template("campanha_form.html", campanha=request.form), 400
        db = get_db()
        cur = db.execute(
            "INSERT INTO campanha (nome, descricao, id_usuario) VALUES (?, ?, ?)",
            (nome, descricao, g.user["id_usuario"]))
        db.commit()
        flash("Campanha criada.", "ok")
        return redirect(url_for("campanha", id_campanha=cur.lastrowid))
    return render_template("campanha_form.html", campanha=None)


@app.route("/campanhas/<int:id_campanha>")
@login_required
def campanha(id_campanha):
    c = campanha_do_usuario(id_campanha)
    personagens = get_db().execute(
        """SELECT p.*, cl.nome AS classe_nome FROM personagem p
           JOIN classe cl ON cl.id_classe = p.id_classe
           WHERE p.id_campanha = ? ORDER BY p.nome""", (id_campanha,)).fetchall()
    return render_template("campanha.html", campanha=c, personagens=personagens)


@app.route("/campanhas/<int:id_campanha>/editar", methods=["GET", "POST"])
@login_required
def editar_campanha(id_campanha):
    c = campanha_do_usuario(id_campanha)
    if request.method == "POST":
        nome, descricao = texto("nome", 100), texto("descricao", 2000)
        if not nome:
            flash("Dê um nome à campanha.", "erro")
            return render_template("campanha_form.html", campanha={**dict(c), **request.form}), 400
        db = get_db()
        db.execute("UPDATE campanha SET nome = ?, descricao = ? WHERE id_campanha = ?",
                   (nome, descricao, id_campanha))
        db.commit()
        flash("Campanha atualizada.", "ok")
        return redirect(url_for("campanha", id_campanha=id_campanha))
    return render_template("campanha_form.html", campanha=dict(c))


@app.route("/campanhas/<int:id_campanha>/excluir", methods=["POST"])
@login_required
def excluir_campanha(id_campanha):
    campanha_do_usuario(id_campanha)
    db = get_db()
    db.execute("DELETE FROM campanha WHERE id_campanha = ?", (id_campanha,))  # personagens saem em cascata
    db.commit()
    flash("Campanha excluída, junto com os personagens dela.", "ok")
    return redirect(url_for("campanhas"))


# ---------------------------------------------------------------------------
# Personagens (RF05, RF10, RF11, RF12)
# ---------------------------------------------------------------------------
@app.route("/personagens")
@login_required
def personagens():
    lista = get_db().execute(
        """SELECT p.*, c.nome AS campanha_nome, cl.nome AS classe_nome
           FROM personagem p
           JOIN campanha c ON c.id_campanha = p.id_campanha
           JOIN classe cl ON cl.id_classe = p.id_classe
           WHERE c.id_usuario = ? ORDER BY c.nome, p.nome""",
        (g.user["id_usuario"],)).fetchall()
    return render_template("personagens.html", personagens=lista)


def _opcoes_personagem():
    db = get_db()
    return {
        "campanhas": db.execute("SELECT id_campanha, nome FROM campanha WHERE id_usuario = ? ORDER BY nome",
                                (g.user["id_usuario"],)).fetchall(),
        "classes": db.execute("SELECT id_classe, nome FROM classe ORDER BY nome").fetchall(),
    }


def _ler_personagem():
    """Valida o formulário de personagem. Devolve (dados, erro)."""
    nome = texto("nome", 100)
    nivel = para_int(request.form.get("nivel"), 1)
    vida = para_int(request.form.get("vida"), 0)
    mana = para_int(request.form.get("mana"), 0)
    id_campanha = para_int(request.form.get("id_campanha"), 1)
    id_classe = para_int(request.form.get("id_classe"), 1)
    if not nome:
        return None, "Dê um nome ao personagem."
    if None in (nivel, vida, mana):
        return None, "Nível, vida e mana precisam ser números inteiros (nível mínimo 1)."
    db = get_db()
    if id_campanha is None or not db.execute(
            "SELECT 1 FROM campanha WHERE id_campanha = ? AND id_usuario = ?",
            (id_campanha, g.user["id_usuario"])).fetchone():
        return None, "Escolha uma das suas campanhas."
    if id_classe is None or not db.execute("SELECT 1 FROM classe WHERE id_classe = ?", (id_classe,)).fetchone():
        return None, "Escolha uma classe."
    return dict(nome=nome, nivel=nivel, vida=vida, mana=mana,
                id_campanha=id_campanha, id_classe=id_classe), None


@app.route("/personagens/novo", methods=["GET", "POST"])
@login_required
def novo_personagem():
    opcoes = _opcoes_personagem()
    if not opcoes["campanhas"]:
        flash("Crie uma campanha antes de criar personagens.", "aviso")
        return redirect(url_for("nova_campanha"))
    if request.method == "POST":
        dados, erro = _ler_personagem()
        if erro:
            flash(erro, "erro")
            return render_template("personagem_form.html", personagem=request.form, **opcoes), 400
        db = get_db()
        cur = db.execute(
            """INSERT INTO personagem (nome, nivel, vida, mana, id_campanha, id_classe)
               VALUES (:nome, :nivel, :vida, :mana, :id_campanha, :id_classe)""", dados)
        db.commit()
        flash("Personagem criado.", "ok")
        return redirect(url_for("ficha", id_personagem=cur.lastrowid))
    padrao = {"nivel": 1, "vida": 20, "mana": 10, "id_campanha": request.args.get("campanha", type=int)}
    return render_template("personagem_form.html", personagem=padrao, **opcoes)


@app.route("/personagens/<int:id_personagem>")
@login_required
def ficha(id_personagem):
    p = personagem_do_usuario(id_personagem)
    db = get_db()
    habilidades = db.execute(
        """SELECT h.* FROM habilidade h
           JOIN personagem_habilidade ph ON ph.id_habilidade = h.id_habilidade
           WHERE ph.id_personagem = ? ORDER BY h.nome""", (id_personagem,)).fetchall()
    inventario = db.execute(
        """SELECT i.*, pi.quantidade FROM item i
           JOIN personagem_item pi ON pi.id_item = i.id_item
           WHERE pi.id_personagem = ? ORDER BY i.nome""", (id_personagem,)).fetchall()
    habilidades_livres = db.execute(
        """SELECT id_habilidade, nome, custo_mana FROM habilidade
           WHERE id_habilidade NOT IN (SELECT id_habilidade FROM personagem_habilidade WHERE id_personagem = ?)
           ORDER BY nome""", (id_personagem,)).fetchall()
    itens_todos = db.execute("SELECT id_item, nome, tipo FROM item ORDER BY nome").fetchall()
    return render_template("personagem.html", p=p, habilidades=habilidades, inventario=inventario,
                           habilidades_livres=habilidades_livres, itens_todos=itens_todos)


@app.route("/personagens/<int:id_personagem>/editar", methods=["GET", "POST"])
@login_required
def editar_personagem(id_personagem):
    p = personagem_do_usuario(id_personagem)
    opcoes = _opcoes_personagem()
    if request.method == "POST":
        dados, erro = _ler_personagem()
        if erro:
            flash(erro, "erro")
            return render_template("personagem_form.html", personagem={**dict(p), **request.form},
                                   editando=True, **opcoes), 400
        dados["id"] = id_personagem
        db = get_db()
        db.execute(
            """UPDATE personagem SET nome = :nome, nivel = :nivel, vida = :vida, mana = :mana,
               id_campanha = :id_campanha, id_classe = :id_classe WHERE id_personagem = :id""", dados)
        db.commit()
        flash("Ficha atualizada.", "ok")
        return redirect(url_for("ficha", id_personagem=id_personagem))
    return render_template("personagem_form.html", personagem=dict(p), editando=True, **opcoes)


@app.route("/personagens/<int:id_personagem>/excluir", methods=["POST"])
@login_required
def excluir_personagem(id_personagem):
    p = personagem_do_usuario(id_personagem)
    db = get_db()
    db.execute("DELETE FROM personagem WHERE id_personagem = ?", (id_personagem,))
    db.commit()
    flash(f"{p['nome']} foi removido.", "ok")
    return redirect(url_for("campanha", id_campanha=p["id_campanha"]))


# Ajustes rápidos feitos pela ficha (JavaScript, resposta em JSON)
@app.route("/personagens/<int:id_personagem>/ajustar", methods=["POST"])
@login_required
def ajustar_atributo(id_personagem):
    personagem_do_usuario(id_personagem)
    dados = request.get_json(silent=True) or {}
    campo, delta = dados.get("campo"), dados.get("delta")
    if campo not in ("nivel", "vida", "mana") or not isinstance(delta, int):
        return jsonify(erro="Pedido inválido."), 400
    minimo = 1 if campo == "nivel" else 0
    db = get_db()
    # `campo` vem de uma lista fixa acima, então é seguro montar o SQL assim.
    db.execute(f"UPDATE personagem SET {campo} = MAX(?, {campo} + ?) WHERE id_personagem = ?",
               (minimo, delta, id_personagem))
    db.commit()
    valor = db.execute(f"SELECT {campo} FROM personagem WHERE id_personagem = ?", (id_personagem,)).fetchone()[0]
    return jsonify(campo=campo, valor=valor)


# ---------------------------------------------------------------------------
# Habilidades do personagem (RF07)
# ---------------------------------------------------------------------------
@app.route("/personagens/<int:id_personagem>/habilidades", methods=["POST"])
@login_required
def associar_habilidade(id_personagem):
    personagem_do_usuario(id_personagem)
    ids = [para_int(v, 1) for v in request.form.getlist("id_habilidade")]
    ids = [i for i in ids if i is not None]
    if not ids:
        flash("Escolha ao menos uma habilidade.", "erro")
    else:
        db = get_db()
        db.executemany(
            """INSERT OR IGNORE INTO personagem_habilidade (id_personagem, id_habilidade)
               SELECT ?, id_habilidade FROM habilidade WHERE id_habilidade = ?""",
            [(id_personagem, i) for i in ids])
        db.commit()
        flash("Habilidades adicionadas à ficha.", "ok")
    return redirect(url_for("ficha", id_personagem=id_personagem))


@app.route("/personagens/<int:id_personagem>/habilidades/<int:id_habilidade>/remover", methods=["POST"])
@login_required
def remover_habilidade(id_personagem, id_habilidade):
    personagem_do_usuario(id_personagem)
    db = get_db()
    db.execute("DELETE FROM personagem_habilidade WHERE id_personagem = ? AND id_habilidade = ?",
               (id_personagem, id_habilidade))
    db.commit()
    return redirect(url_for("ficha", id_personagem=id_personagem))


@app.route("/personagens/<int:id_personagem>/habilidades/<int:id_habilidade>/usar", methods=["POST"])
@login_required
def usar_habilidade(id_personagem, id_habilidade):
    """Gasta a mana da habilidade (usada pelo botão 'Usar' na ficha)."""
    p = personagem_do_usuario(id_personagem)
    db = get_db()
    h = db.execute(
        """SELECT h.* FROM habilidade h
           JOIN personagem_habilidade ph ON ph.id_habilidade = h.id_habilidade
           WHERE ph.id_personagem = ? AND h.id_habilidade = ?""", (id_personagem, id_habilidade)).fetchone()
    if h is None:
        return jsonify(erro="Essa habilidade não está na ficha."), 404
    if p["mana"] < h["custo_mana"]:
        return jsonify(erro=f"Mana insuficiente: {h['nome']} custa {h['custo_mana']} e restam {p['mana']}.",
                       valor=p["mana"]), 409
    db.execute("UPDATE personagem SET mana = mana - ? WHERE id_personagem = ?", (h["custo_mana"], id_personagem))
    db.commit()
    return jsonify(valor=p["mana"] - h["custo_mana"], mensagem=f"{h['nome']} usada.", dano=h["dano"])


# ---------------------------------------------------------------------------
# Inventário (RF09)
# ---------------------------------------------------------------------------
@app.route("/personagens/<int:id_personagem>/inventario", methods=["POST"])
@login_required
def adicionar_item(id_personagem):
    personagem_do_usuario(id_personagem)
    id_item, qtd = para_int(request.form.get("id_item"), 1), para_int(request.form.get("quantidade"), 1)
    db = get_db()
    if id_item is None or qtd is None or not db.execute("SELECT 1 FROM item WHERE id_item = ?", (id_item,)).fetchone():
        flash("Escolha um item e uma quantidade de 1 ou mais.", "erro")
    else:
        db.execute(
            """INSERT INTO personagem_item (id_personagem, id_item, quantidade) VALUES (?, ?, ?)
               ON CONFLICT(id_personagem, id_item) DO UPDATE SET quantidade = quantidade + excluded.quantidade""",
            (id_personagem, id_item, qtd))
        db.commit()
        flash("Item guardado no inventário.", "ok")
    return redirect(url_for("ficha", id_personagem=id_personagem))


@app.route("/personagens/<int:id_personagem>/inventario/<int:id_item>/ajustar", methods=["POST"])
@login_required
def ajustar_item(id_personagem, id_item):
    personagem_do_usuario(id_personagem)
    delta = request.get_json(silent=True, force=True) or {}
    delta = delta.get("delta")
    if not isinstance(delta, int):
        return jsonify(erro="Pedido inválido."), 400
    db = get_db()
    db.execute("UPDATE personagem_item SET quantidade = quantidade + ? WHERE id_personagem = ? AND id_item = ?",
               (delta, id_personagem, id_item))
    db.execute("DELETE FROM personagem_item WHERE id_personagem = ? AND id_item = ? AND quantidade <= 0",
               (id_personagem, id_item))
    db.commit()
    linha = db.execute("SELECT quantidade FROM personagem_item WHERE id_personagem = ? AND id_item = ?",
                       (id_personagem, id_item)).fetchone()
    return jsonify(valor=linha[0] if linha else 0)


@app.route("/personagens/<int:id_personagem>/inventario/<int:id_item>/remover", methods=["POST"])
@login_required
def remover_item(id_personagem, id_item):
    personagem_do_usuario(id_personagem)
    db = get_db()
    db.execute("DELETE FROM personagem_item WHERE id_personagem = ? AND id_item = ?", (id_personagem, id_item))
    db.commit()
    return redirect(url_for("ficha", id_personagem=id_personagem))


# ---------------------------------------------------------------------------
# Catálogo compartilhado: classes (RF04), habilidades (RF06) e itens (RF08)
# ---------------------------------------------------------------------------
# campo = (coluna, rótulo, tipo, obrigatório)
CATALOGOS = {
    "classes": dict(tabela="classe", pk="id_classe", titulo="Classes", singular="classe", artigo="a",
                    ajuda="Classes definem o papel do personagem na mesa.",
                    campos=[("nome", "Nome", "text", True), ("descricao", "Descrição", "textarea", False)]),
    "habilidades": dict(tabela="habilidade", pk="id_habilidade", titulo="Habilidades", singular="habilidade",
                        artigo="a", ajuda="Habilidades podem ser ligadas a qualquer personagem.",
                        campos=[("nome", "Nome", "text", True), ("descricao", "Descrição", "textarea", False),
                                ("dano", "Dano", "number", False), ("custo_mana", "Custo de mana", "number", False)]),
    "itens": dict(tabela="item", pk="id_item", titulo="Itens", singular="item", artigo="o",
                  ajuda="Itens e equipamentos que os personagens podem carregar.",
                  campos=[("nome", "Nome", "text", True), ("descricao", "Descrição", "textarea", False),
                          ("tipo", "Tipo", "text", False)]),
}
LIMITES = {"nome": 100, "descricao": 2000, "tipo": 50}


def catalogo_ou_404(tipo):
    cfg = CATALOGOS.get(tipo)
    if cfg is None:
        abort(404)
    return cfg


def ler_catalogo(cfg):
    valores = {}
    for col, rotulo, kind, obrigatorio in cfg["campos"]:
        if kind == "number":
            v = para_int(request.form.get(col) or 0, 0)
            if v is None:
                return None, f"{rotulo} precisa ser um número inteiro de 0 ou mais."
        else:
            v = texto(col, LIMITES.get(col, 255))
            if obrigatorio and not v:
                return None, f"Preencha o campo {rotulo.lower()}."
        valores[col] = v
    return valores, None


@app.route("/catalogo/<tipo>", methods=["GET", "POST"])
@login_required
def catalogo(tipo):
    cfg = catalogo_ou_404(tipo)
    db = get_db()
    if request.method == "POST":  # cadastro de novo registro
        valores, erro = ler_catalogo(cfg)
        if erro:
            flash(erro, "erro")
        else:
            cols = ", ".join(valores)
            marcas = ", ".join(f":{c}" for c in valores)
            db.execute(f"INSERT INTO {cfg['tabela']} ({cols}) VALUES ({marcas})", valores)
            db.commit()
            flash(f"{cfg['singular'].capitalize()} cadastrad{cfg['artigo']}.", "ok")
            return redirect(url_for("catalogo", tipo=tipo))
    registros = db.execute(f"SELECT * FROM {cfg['tabela']} ORDER BY nome").fetchall()
    return render_template("catalogo.html", tipo=tipo, cfg=cfg, registros=registros,
                           editando=None, form=request.form if request.method == "POST" else {}), \
        (400 if request.method == "POST" else 200)


@app.route("/catalogo/<tipo>/<int:id_registro>/editar", methods=["GET", "POST"])
@login_required
def editar_catalogo(tipo, id_registro):
    cfg = catalogo_ou_404(tipo)
    db = get_db()
    atual = db.execute(f"SELECT * FROM {cfg['tabela']} WHERE {cfg['pk']} = ?", (id_registro,)).fetchone()
    if atual is None:
        abort(404)
    if request.method == "POST":
        valores, erro = ler_catalogo(cfg)
        if erro:
            flash(erro, "erro")
        else:
            sets = ", ".join(f"{c} = :{c}" for c in valores)
            valores["_id"] = id_registro
            db.execute(f"UPDATE {cfg['tabela']} SET {sets} WHERE {cfg['pk']} = :_id", valores)
            db.commit()
            flash(f"{cfg['singular'].capitalize()} atualizad{cfg['artigo']}.", "ok")
            return redirect(url_for("catalogo", tipo=tipo))
    registros = db.execute(f"SELECT * FROM {cfg['tabela']} ORDER BY nome").fetchall()
    return render_template("catalogo.html", tipo=tipo, cfg=cfg, registros=registros, editando=atual,
                           form=request.form if request.method == "POST" else atual), \
        (400 if request.method == "POST" else 200)


@app.route("/catalogo/<tipo>/<int:id_registro>/excluir", methods=["POST"])
@login_required
def excluir_catalogo(tipo, id_registro):
    cfg = catalogo_ou_404(tipo)
    db = get_db()
    try:
        db.execute(f"DELETE FROM {cfg['tabela']} WHERE {cfg['pk']} = ?", (id_registro,))
        db.commit()
        flash(f"{cfg['singular'].capitalize()} excluíd{cfg['artigo']}.", "ok")
    except sqlite3.IntegrityError:
        db.rollback()
        flash(f"Não dá para excluir: há personagens usando {cfg['artigo']} {cfg['singular']}. "
              "Troque a classe deles primeiro.", "erro")
    return redirect(url_for("catalogo", tipo=tipo))


init_db()

if __name__ == "__main__":
    app.run(debug=True)
