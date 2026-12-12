"""Lógica da loja do RPG-STORE-BOT.

Este módulo guarda tudo que não depende do Discord: o catálogo de itens,
o banco SQLite (saldo e inventário de cada jogador) e as regras de
compra e venda. Separar assim permite testar a lógica sem abrir o bot.
"""

import os
import sqlite3

# Saldo que cada jogador novo recebe ao usar a loja pela primeira vez.
# Pode ser ajustado para testes com a variável de ambiente SALDO_INICIAL.
SALDO_INICIAL = int(os.getenv("SALDO_INICIAL", "200"))

# Catálogo da loja: id -> (nome, preço de compra, preço de venda, imagem).
# A loja compra de volta por metade do preço, como em RPG clássico.
CATALOGO = {
    1: ("Espada", 100, 50, "images/espada.png"),
    2: ("Poção de Cura", 50, 25, "images/pocao.png"),
    3: ("Escudo de Madeira", 80, 40, "images/escudo.png"),
    4: ("Arco Curto", 120, 60, "images/arco.png"),
    5: ("Poção de Mana", 50, 25, "images/pocao-mana.png"),
    6: ("Armadura de Couro", 150, 75, "images/armadura.png"),
}


class Loja:
    """Banco de dados da loja: jogadores, saldo e inventário."""

    def __init__(self, caminho_banco="loja.db"):
        # check_same_thread=False porque o discord.py usa threads/async.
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
        """Cria o jogador com saldo inicial se ele ainda não existir."""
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
        """Retorna {item_id: quantidade} apenas dos itens que o jogador tem."""
        self.garantir_jogador(jogador_id)
        cursor = self.conexao.cursor()
        cursor.execute(
            "SELECT item_id, quantidade FROM inventario "
            "WHERE jogador_id = ? AND quantidade > 0",
            (jogador_id,),
        )
        return dict(cursor.fetchall())

    def comprar(self, jogador_id, item_id):
        """Tenta comprar um item. Retorna (sucesso, mensagem)."""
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
        """Tenta vender um item do inventário. Retorna (sucesso, mensagem)."""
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

# --- Status do jogador ---------------------------------------------------
# Atributos base que o mestre pode atualizar com /update.
# Os itens do inventário somam bônus por cima do valor base.
ATRIBUTOS = ("forca", "defesa", "agilidade", "vida", "mana")
STATUS_PADRAO = {"forca": 5, "defesa": 5, "agilidade": 5, "vida": 20, "mana": 10}

# Bônus de status por item possuído (poções não dão bônus, são consumíveis).
BONUS_ITENS = {
    1: {"forca": 5},        # Espada
    3: {"defesa": 4},       # Escudo de Madeira
    4: {"agilidade": 4, "forca": 2},  # Arco Curto
    6: {"defesa": 6},       # Armadura de Couro
}

# Efeito ao usar poção: restaura o atributo indicado.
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
    """Cria os atributos padrão do jogador se ainda não existirem."""
    _criar_tabela_status(loja)
    loja.garantir_jogador(jogador_id)
    for atributo, valor in STATUS_PADRAO.items():
        loja.conexao.execute(
            "INSERT OR IGNORE INTO status (jogador_id, atributo, valor) VALUES (?, ?, ?)",
            (jogador_id, atributo, valor),
        )
    loja.conexao.commit()


def atualizar_status(loja, jogador_id, atributo, valor):
    """Define o valor base de um atributo (buff, debuff ou nerf do mestre)."""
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
    """Retorna {atributo: (base, bonus_itens, total)} do jogador."""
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
    """Consome uma poção do inventário e restaura vida ou mana."""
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


# --- Rolagem de dados ----------------------------------------------------
import random
import re


def rolar(expressao, bonus=0, rng=None, nome_bonus='atributo'):
    """Rola dados no formato NdM, NdM+X ou NdM-X (ex.: 1d20, 2d6+3).

    Retorna (sucesso, mensagem). O bônus do atributo entra por cima.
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
    """Zera o saldo do jogador para começar uma sessão do zero."""
    loja.garantir_jogador(jogador_id)
    loja.conexao.execute("UPDATE jogadores SET saldo = 0 WHERE id = ?", (jogador_id,))
    loja.conexao.commit()
    return "Saldo zerado. Boa sessão!"
