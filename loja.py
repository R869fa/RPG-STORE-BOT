"""logica do bot, sem nada de Discord aqui dentro.

catalogo, banco sqlite, compra/venda, status e dados.
separado assim da pra testar sem precisar ligar o bot.
"""

import os
import sqlite3

# grana que o jogador ganha quando aparece pela primeira vez
# da pra mudar pra testar com SALDO_INICIAL no ambiente
SALDO_INICIAL = int(os.getenv("SALDO_INICIAL", "200"))

# catalogo: id -> (nome, preco, preco de venda, imagem)
# a loja recompra pela metade, igual RPG classico
CATALOGO = {
    1: ("Espada", 100, 50, "images/espada.png"),
    2: ("Poção de Cura", 50, 25, "images/pocao.png"),
    3: ("Escudo de Madeira", 80, 40, "images/escudo.png"),
    4: ("Arco Curto", 120, 60, "images/arco.png"),
    5: ("Poção de Mana", 50, 25, "images/pocao-mana.png"),
    6: ("Armadura de Couro", 150, 75, "images/armadura.png"),
}


class Loja:
    """o banco da loja: jogador, saldo e inventario"""

    def __init__(self, caminho_banco="loja.db"):
        # check_same_thread=False senao o discord.py reclama (ele usa async)
        self.conexao = sqlite3.connect(caminho_banco, check_same_thread=False)
        self.criar_tabelas()

    def criar_tabelas(self):
        cursor = self.conexao.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS jogadores (
                id INTEGER PRIMARY KEY,
                saldo INTEGER NOT NULL
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS inventario (
                jogador_id INTEGER NOT NULL,
                item_id INTEGER NOT NULL,
                quantidade INTEGER NOT NULL,
                PRIMARY KEY (jogador_id, item_id)
            )
            """
        )
        self.conexao.commit()

    def garantir_jogador(self, jogador_id):
        """se o jogador nao existe ainda, cria ele com a grana inicial"""
        cursor = self.conexao.cursor()
        cursor.execute(
            "INSERT OR IGNORE INTO jogadores (id, saldo) VALUES (?, ?)",
            (jogador_id, SALDO_INICIAL),
        )
        self.conexao.commit()

    def saldo(self, jogador_id):
        self.garantir_jogador(jogador_id)
        cursor = self.conexao.cursor()
        cursor.execute("SELECT saldo FROM jogadores WHERE id = ?", (jogador_id,))
        return cursor.fetchone()[0]

    def inventario(self, jogador_id):
        """devolve {item_id: quantidade} do que o jogador tem"""
        self.garantir_jogador(jogador_id)
        cursor = self.conexao.cursor()
        cursor.execute(
            "SELECT item_id, quantidade FROM inventario "
            "WHERE jogador_id = ? AND quantidade > 0",
            (jogador_id,),
        )
        return dict(cursor.fetchall())

    def comprar(self, jogador_id, item_id):
        """tenta comprar, devolve (deu certo?, mensagem)"""
        if item_id not in CATALOGO:
            return False, "Item inválido! Veja o catálogo com !loja"
        nome, preco, _, _imagem = CATALOGO[item_id]
        saldo_atual = self.saldo(jogador_id)
        if saldo_atual < preco:
            return False, (
                f"Saldo insuficiente: {nome} custa {preco} moedas "
                f"e você tem {saldo_atual}."
            )
        cursor = self.conexao.cursor()
        cursor.execute(
            "UPDATE jogadores SET saldo = saldo - ? WHERE id = ?",
            (preco, jogador_id),
        )
        cursor.execute(
            "INSERT INTO inventario (jogador_id, item_id, quantidade) "
            "VALUES (?, ?, 1) "
            "ON CONFLICT (jogador_id, item_id) "
            "DO UPDATE SET quantidade = quantidade + 1",
            (jogador_id, item_id),
        )
        self.conexao.commit()
        return True, f"Você comprou {nome} por {preco} moedas!"

    def vender(self, jogador_id, item_id):
        """tenta vender, devolve (deu certo?, mensagem)"""
        if item_id not in CATALOGO:
            return False, "Item inválido! Veja o catálogo com !loja"
        nome, _, preco_venda, _imagem = CATALOGO[item_id]
        if self.inventario(jogador_id).get(item_id, 0) < 1:
            return False, f"Você não tem {nome} no inventário."
        cursor = self.conexao.cursor()
        cursor.execute(
            "UPDATE inventario SET quantidade = quantidade - 1 "
            "WHERE jogador_id = ? AND item_id = ?",
            (jogador_id, item_id),
        )
        cursor.execute(
            "UPDATE jogadores SET saldo = saldo + ? WHERE id = ?",
            (preco_venda, jogador_id),
        )
        self.conexao.commit()
        return True, f"Você vendeu {nome} por {preco_venda} moedas!"

# --- status do jogador ---
# atributo base o mestre muda no /update, item soma bonus por cima
ATRIBUTOS = ("forca", "defesa", "agilidade", "vida", "mana")
STATUS_PADRAO = {"forca": 5, "defesa": 5, "agilidade": 5, "vida": 20, "mana": 10}

# bonus que cada item da so de ter ele (pocao nao da, e consumivel)
BONUS_ITENS = {
    1: {"forca": 5},        # Espada
    3: {"defesa": 4},       # Escudo de Madeira
    4: {"agilidade": 4, "forca": 2},  # Arco Curto
    6: {"defesa": 6},       # Armadura de Couro
}

# quando usa a pocao, restaura isso aqui
EFEITO_POCOES = {
    2: ("vida", 10),  # Poção de Cura
    5: ("mana", 10),  # Poção de Mana
}


def _criar_tabela_status(loja):
    loja.conexao.execute(
        """
        CREATE TABLE IF NOT EXISTS status (
            jogador_id INTEGER NOT NULL,
            atributo TEXT NOT NULL,
            valor INTEGER NOT NULL,
            PRIMARY KEY (jogador_id, atributo)
        )
        """
    )
    loja.conexao.commit()


def garantir_status(loja, jogador_id):
    """cria os atributos padrao se o jogador ainda nao tiver"""
    _criar_tabela_status(loja)
    loja.garantir_jogador(jogador_id)
    for atributo, valor in STATUS_PADRAO.items():
        loja.conexao.execute(
            "INSERT OR IGNORE INTO status (jogador_id, atributo, valor) VALUES (?, ?, ?)",
            (jogador_id, atributo, valor),
        )
    loja.conexao.commit()


def atualizar_status(loja, jogador_id, atributo, valor):
    """muda o valor base do atributo, buff/debuff/nerf do mestre"""
    if atributo not in ATRIBUTOS:
        return f"Atributo inválido. Use: {', '.join(ATRIBUTOS)}."
    garantir_status(loja, jogador_id)
    loja.conexao.execute(
        "UPDATE status SET valor = ? WHERE jogador_id = ? AND atributo = ?",
        (valor, jogador_id, atributo),
    )
    loja.conexao.commit()
    return f"{atributo.capitalize()} atualizado para {valor}."


def perfil(loja, jogador_id):
    """devolve {atributo: (base, bonus, total)} pra montar a ficha"""
    garantir_status(loja, jogador_id)
    base = dict(
        loja.conexao.execute(
            "SELECT atributo, valor FROM status WHERE jogador_id = ?", (jogador_id,)
        ).fetchall()
    )
    bonus = {atributo: 0 for atributo in ATRIBUTOS}
    for item_id in loja.inventario(jogador_id):
        for atributo, valor in BONUS_ITENS.get(item_id, {}).items():
            bonus[atributo] += valor  # bônus conta uma vez, não por cópia
    return {
        atributo: (base.get(atributo, STATUS_PADRAO[atributo]), bonus[atributo],
                   base.get(atributo, STATUS_PADRAO[atributo]) + bonus[atributo])
        for atributo in ATRIBUTOS
    }


def usar_pocao(loja, jogador_id, item_id):
    """usa a pocao, tira do inventario e restaura vida/mana"""
    if item_id not in EFEITO_POCOES:
        return "Esse item não é uma poção usável."
    garantir_status(loja, jogador_id)
    linha = loja.conexao.execute(
        "SELECT quantidade FROM inventario WHERE jogador_id = ? AND item_id = ?",
        (jogador_id, item_id),
    ).fetchone()
    if not linha or linha[0] < 1:
        return "Você não tem essa poção no inventário."
    atributo, restaura = EFEITO_POCOES[item_id]
    loja.conexao.execute(
        "UPDATE inventario SET quantidade = quantidade - 1 WHERE jogador_id = ? AND item_id = ?",
        (jogador_id, item_id),
    )
    loja.conexao.execute(
        "DELETE FROM inventario WHERE jogador_id = ? AND quantidade <= 0", (jogador_id,)
    )
    loja.conexao.execute(
        "UPDATE status SET valor = valor + ? WHERE jogador_id = ? AND atributo = ?",
        (restaura, jogador_id, atributo),
    )
    loja.conexao.commit()
    nome = CATALOGO[item_id][0]
    return f"Você usou {nome} e restaurou {restaura} de {atributo}."


# --- rolagem de dados ---
import random
import re


def rolar(expressao, bonus=0, rng=None, nome_bonus='atributo'):
    """rola dado no formato NdM, NdM+X ou NdM-X, tipo 1d20 ou 2d6+3.

    devolve (deu certo?, mensagem). o bonus do atributo entra por cima.
    """
    rng = rng or random
    match = re.fullmatch(r"(\d+)d(\d+)([+-]\d+)?", expressao.strip().lower())
    if not match:
        return False, "Formato inválido. Use algo como 1d20, 2d6+3 ou 1d8-1."
    quantidade, lados = int(match.group(1)), int(match.group(2))
    modificador = int(match.group(3) or 0)
    if not (1 <= quantidade <= 100 and 2 <= lados <= 1000):
        return False, "Quantidade de dados ou lados fora do limite."
    resultados = [rng.randint(1, lados) for _ in range(quantidade)]
    total = sum(resultados) + modificador + bonus
    detalhes = " + ".join(str(r) for r in resultados)
    if modificador:
        detalhes += f" {'+' if modificador > 0 else '-'} {abs(modificador)}"
    if bonus:
        detalhes += f" + {bonus} ({nome_bonus})"
    critico = " CRÍTICO!" if quantidade == 1 and lados == 20 and resultados[0] == 20 else ""
    falha = " FALHA CRÍTICA!" if quantidade == 1 and lados == 20 and resultados[0] == 1 else ""
    return True, f"{expressao}: [{detalhes}] = **{total}**{critico}{falha}"


def zerar_dinheiro(loja, jogador_id):
    """zera a grana do jogador pra comecar sessao nova"""
    loja.garantir_jogador(jogador_id)
    loja.conexao.execute("UPDATE jogadores SET saldo = 0 WHERE id = ?", (jogador_id,))
    loja.conexao.commit()
    return "Saldo zerado. Boa sessão!"
