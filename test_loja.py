"""Testes da lógica da loja, sem precisar do Discord.

Rodar com: python3 -m pytest test_loja.py
ou:        python3 -m unittest test_loja
"""

import unittest

from loja import SALDO_INICIAL, Loja


class TestLoja(unittest.TestCase):
    def setUp(self):
        # Banco em memória: cada teste começa do zero.
        self.loja = Loja(":memory:")
        self.jogador = 12345

    def test_jogador_novo_recebe_saldo_inicial(self):
        self.assertEqual(self.loja.saldo(self.jogador), SALDO_INICIAL)

    def test_comprar_desconta_saldo_e_entra_no_inventario(self):
        sucesso, _ = self.loja.comprar(self.jogador, 1)  # Espada, 100
        self.assertTrue(sucesso)
        self.assertEqual(self.loja.saldo(self.jogador), SALDO_INICIAL - 100)
        self.assertEqual(self.loja.inventario(self.jogador), {1: 1})

    def test_comprar_sem_saldo_falha(self):
        # Gasta quase tudo comprando armaduras até não caber uma espada.
        while self.loja.saldo(self.jogador) >= 100:
            self.loja.comprar(self.jogador, 2)  # Poção de Cura, 50
        sucesso, mensagem = self.loja.comprar(self.jogador, 1)  # Espada, 100
        self.assertFalse(sucesso)
        self.assertIn("insuficiente", mensagem)

    def test_item_invalido(self):
        sucesso, _ = self.loja.comprar(self.jogador, 999)
        self.assertFalse(sucesso)

    def test_vender_devolve_metade_e_tira_do_inventario(self):
        self.loja.comprar(self.jogador, 2)  # Poção de Cura, 50
        sucesso, _ = self.loja.vender(self.jogador, 2)  # vende por 25
        self.assertTrue(sucesso)
        self.assertEqual(self.loja.saldo(self.jogador), SALDO_INICIAL - 50 + 25)
        self.assertEqual(self.loja.inventario(self.jogador), {})

    def test_vender_o_que_nao_tem_falha(self):
        sucesso, _ = self.loja.vender(self.jogador, 1)
        self.assertFalse(sucesso)


class TestStatus(unittest.TestCase):
    def test_status_update_e_bonus(self):
        from loja import atualizar_status, perfil, usar_pocao
        loja = Loja(":memory:")
        loja.comprar(1, 1)  # espada: +5 força
        assert perfil(loja, 1)["forca"] == (5, 5, 10)
        atualizar_status(loja, 1, "forca", 15)  # buff do mestre
        assert perfil(loja, 1)["forca"] == (15, 5, 20)
        loja.comprar(1, 2)
        assert "restaurou 10 de vida" in usar_pocao(loja, 1, 2)
        assert loja.inventario(1).get(2, 0) == 0
        assert perfil(loja, 1)["vida"][0] == 30

    def test_rolagem(self):
        import random
        from loja import rolar
        ok, msg = rolar("1d20", bonus=5, rng=random.Random(42))
        self.assertTrue(ok)
        self.assertIn("(atributo)", msg)
        ok, _ = rolar("banana")
        self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main()

