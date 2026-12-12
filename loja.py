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
