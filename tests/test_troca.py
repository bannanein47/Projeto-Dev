"""Testes automáticos dos Cartões 1 e 2: vitrine, avaliações, combinações e conclusão da troca.

Rodar:  python -m unittest discover -s tests -v
"""
import sqlite3
import unittest

from test_itens import BaseItens


class BaseTroca(BaseItens):
    def nova_pessoa(self, nome, email):
        """Cria a conta e deixa self.c (o navegador de teste) logado nela."""
        self.c = self.app.test_client()
        self.cadastrar(nome=nome, email=email)
        self.assertEqual(self.entrar(email=email).status_code, 302)

    def novo_item(self, titulo, categoria="1"):
        """A pessoa logada publica um item. Devolve o id dele."""
        self.publicar(titulo=titulo, category_id=categoria)
        return self.consulta("SELECT id FROM items WHERE titulo = ?", (titulo,))[0]["id"]

    def avaliar(self, item_id, acao="gostei"):
        token = self.csrf("/perfil")
        return self.c.post("/avaliar", data={"_csrf": token, "item_id": item_id, "acao": acao})

    def concluir(self, match_id):
        token = self.csrf("/perfil")
        return self.c.post(f"/combinacoes/{match_id}/concluir", data={"_csrf": token})

    def montar_cenario(self):
        """Ana tem o item A, Bruno tem o item B. Termina com Bruno logado."""
        self.nova_pessoa("Ana Souza", "ana@x.com")
        self.item_a = self.novo_item("Livro da Ana")
        self.nova_pessoa("Bruno Lima", "bruno@x.com")
        self.item_b = self.novo_item("Jaqueta do Bruno")


class TestVitrine(BaseTroca):
    def test_vitrine_mostra_so_itens_de_outras_pessoas(self):
        self.montar_cenario()
        html = self.c.get("/match").get_data(as_text=True)
        self.assertIn("Livro da Ana", html)
        self.assertNotIn("Jaqueta do Bruno", html)

    def test_item_avaliado_some_da_vitrine(self):
        self.montar_cenario()
        self.avaliar(self.item_a, "nao_gostei")
        self.assertNotIn("Livro da Ana", self.c.get("/match").get_data(as_text=True))

    def test_filtro_por_categoria(self):
        self.nova_pessoa("Ana Souza", "ana@x.com")
        self.novo_item("Livro da Ana", categoria="1")
        self.novo_item("Fone da Ana", categoria="3")
        self.nova_pessoa("Bruno Lima", "bruno@x.com")
        html = self.c.get("/match?categoria=3").get_data(as_text=True)
        self.assertIn("Fone da Ana", html)
        self.assertNotIn("Livro da Ana", html)
        self.assertEqual(self.c.get("/match?categoria=abc").status_code, 200)

    def test_vitrine_vazia_nao_da_erro(self):
        self.nova_pessoa("Ana Souza", "ana@x.com")
        r = self.c.get("/match")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Nada para ver", r.get_data(as_text=True))

    def test_match_exige_login(self):
        r = self.app.test_client().get("/match")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/entrar", r.headers["Location"])


class TestAvaliar(BaseTroca):
    def test_avaliacao_fica_salva(self):
        self.montar_cenario()
        r = self.avaliar(self.item_a, "gostei")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.get_json()["ok"])
        linhas = self.consulta("SELECT * FROM swipes")
        self.assertEqual(len(linhas), 1)
        self.assertEqual(linhas[0]["acao"], "gostei")

    def test_decisao_repetida_e_recusada(self):
        self.montar_cenario()
        self.avaliar(self.item_a, "gostei")
        r = self.avaliar(self.item_a, "nao_gostei")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(len(self.consulta("SELECT * FROM swipes")), 1)

    def test_nao_avalia_item_proprio(self):
        self.montar_cenario()
        r = self.avaliar(self.item_b, "gostei")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(len(self.consulta("SELECT * FROM swipes")), 0)

    def test_item_inexistente_e_acao_invalida(self):
        self.montar_cenario()
        self.assertEqual(self.avaliar(9999, "gostei").status_code, 404)
        self.assertEqual(self.avaliar(self.item_a, "amei").status_code, 400)
        self.assertEqual(self.avaliar("abc", "gostei").status_code, 400)

    def test_item_trocado_nao_pode_ser_avaliado(self):
        self.montar_cenario()
        con = sqlite3.connect(self.app.config["DATABASE"])
        con.execute("UPDATE items SET estado = 'trocado' WHERE id = ?", (self.item_a,))
        con.commit()
        con.close()
        self.assertEqual(self.avaliar(self.item_a, "gostei").status_code, 404)

    def test_avaliar_exige_login_e_csrf(self):
        self.montar_cenario()
        r = self.app.test_client().post("/avaliar", data={"item_id": self.item_a, "acao": "gostei"})
        self.assertEqual(r.status_code, 400)            # sem token CSRF
        sem_login = self.app.test_client()
        with sem_login.session_transaction() as s:
            s["csrf"] = "abc"
        r = sem_login.post("/avaliar", data={"_csrf": "abc", "item_id": self.item_a, "acao": "gostei"})
        self.assertEqual(r.status_code, 302)            # manda para o login
        self.assertEqual(len(self.consulta("SELECT * FROM swipes")), 0)


class TestCombinacoes(BaseTroca):
    def test_interesse_reciproco_cria_combinacao(self):
        self.montar_cenario()                                   # Bruno logado
        self.assertIsNone(self.avaliar(self.item_a).get_json()["combinacao"])   # só Bruno gostou
        self.assertEqual(len(self.consulta("SELECT * FROM matches")), 0)
        self.c = self.app.test_client()                         # agora a Ana
        self.entrar(email="ana@x.com")
        resposta = self.avaliar(self.item_b).get_json()
        self.assertEqual(resposta["combinacao"]["dono"], "Bruno Lima")
        self.assertEqual(resposta["combinacao"]["meu_item"], "Livro da Ana")
        self.assertEqual(resposta["combinacao"]["item"], "Jaqueta do Bruno")
        linhas = self.consulta("SELECT * FROM matches")
        self.assertEqual(len(linhas), 1)
        self.assertEqual(linhas[0]["estado"], "ativo")

    def test_duas_contas_veem_a_mesma_combinacao(self):
        self.montar_cenario()
        self.avaliar(self.item_a)
        self.nova_ana_curtir_b()
        self.assertIn("Livro da Ana", self.c.get("/combinacoes").get_data(as_text=True))
        self.c = self.app.test_client()
        self.entrar(email="bruno@x.com")
        html = self.c.get("/combinacoes").get_data(as_text=True)
        self.assertIn("Jaqueta do Bruno", html)
        self.assertIn("Livro da Ana", html)

    def nova_ana_curtir_b(self):
        self.c = self.app.test_client()
        self.entrar(email="ana@x.com")
        self.avaliar(self.item_b)

    def test_nao_gostei_nao_cria_combinacao(self):
        self.montar_cenario()
        self.avaliar(self.item_a, "nao_gostei")
        self.c = self.app.test_client()
        self.entrar(email="ana@x.com")
        self.assertIsNone(self.avaliar(self.item_b, "gostei").get_json()["combinacao"])
        self.assertEqual(len(self.consulta("SELECT * FROM matches")), 0)

    def test_banco_recusa_par_duplicado(self):
        self.montar_cenario()
        con = sqlite3.connect(self.app.config["DATABASE"])
        sql = "INSERT INTO matches (item_a_id, item_b_id, criado_em) VALUES (?, ?, 'x')"
        con.execute(sql, (self.item_a, self.item_b))
        with self.assertRaises(sqlite3.IntegrityError):
            con.execute(sql, (self.item_a, self.item_b))
        con.close()

    def test_dois_itens_curtidos_geram_duas_combinacoes(self):
        self.nova_pessoa("Ana Souza", "ana@x.com")
        a1 = self.novo_item("Livro 1 da Ana")
        a2 = self.novo_item("Livro 2 da Ana")
        self.nova_pessoa("Bruno Lima", "bruno@x.com")
        b1 = self.novo_item("Jaqueta do Bruno")
        self.avaliar(a1)
        self.avaliar(a2)
        self.c = self.app.test_client()
        self.entrar(email="ana@x.com")
        self.avaliar(b1)
        self.assertEqual(len(self.consulta("SELECT * FROM matches")), 2)


class TestConcluirTroca(BaseTroca):
    def criar_combinacao(self):
        """Deixa a combinação A⇄B pronta e Bruno logado. Devolve o id dela."""
        self.montar_cenario()
        self.avaliar(self.item_a)
        self.c = self.app.test_client()
        self.entrar(email="ana@x.com")
        self.avaliar(self.item_b)
        self.c = self.app.test_client()
        self.entrar(email="bruno@x.com")
        return self.consulta("SELECT id FROM matches")[0]["id"]

    def test_concluir_marca_combinacao_e_itens(self):
        match_id = self.criar_combinacao()
        self.assertEqual(self.concluir(match_id).status_code, 302)
        self.assertEqual(self.consulta("SELECT estado FROM matches")[0]["estado"], "concluido")
        for item in self.consulta("SELECT estado FROM items"):
            self.assertEqual(item["estado"], "trocado")

    def test_itens_trocados_saem_da_vitrine(self):
        match_id = self.criar_combinacao()
        self.concluir(match_id)
        self.nova_pessoa("Carla Mendes", "carla@x.com")
        html = self.c.get("/match").get_data(as_text=True)
        self.assertNotIn("Livro da Ana", html)
        self.assertNotIn("Jaqueta do Bruno", html)

    def test_historico_continua_para_os_participantes(self):
        match_id = self.criar_combinacao()
        self.concluir(match_id)
        html = self.c.get("/combinacoes").get_data(as_text=True)
        self.assertIn("Troca concluída", html)
        self.assertIn("Livro da Ana", html)

    def test_terceiro_nao_conclui(self):
        match_id = self.criar_combinacao()
        self.nova_pessoa("Carla Mendes", "carla@x.com")
        self.assertEqual(self.concluir(match_id).status_code, 403)
        self.assertEqual(self.consulta("SELECT estado FROM matches")[0]["estado"], "ativo")

    def test_combinacao_inexistente_e_sem_login(self):
        self.criar_combinacao()
        self.assertEqual(self.concluir(9999).status_code, 404)
        visitante = self.app.test_client()
        with visitante.session_transaction() as s:
            s["csrf"] = "abc"
        r = visitante.post("/combinacoes/1/concluir", data={"_csrf": "abc"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(visitante.get("/combinacoes").status_code, 302)

    def test_item_trocado_nao_pode_ser_editado_nem_removido(self):
        match_id = self.criar_combinacao()
        self.concluir(match_id)
        token = self.csrf("/perfil")
        self.c.post(f"/itens/{self.item_b}/remover", data={"_csrf": token})
        self.assertEqual(len(self.consulta("SELECT * FROM items")), 2)
        r = self.c.get(f"/itens/{self.item_b}/editar")
        self.assertEqual(r.status_code, 302)

    def test_item_ja_trocado_em_outra_combinacao_bloqueia_conclusao(self):
        # Ana tem dois itens e Bruno gostou dos dois; Ana gosta do item do Bruno → 2 combinações
        self.nova_pessoa("Ana Souza", "ana@x.com")
        a1 = self.novo_item("Livro 1 da Ana")
        a2 = self.novo_item("Livro 2 da Ana")
        self.nova_pessoa("Bruno Lima", "bruno@x.com")
        b1 = self.novo_item("Jaqueta do Bruno")
        self.avaliar(a1)
        self.avaliar(a2)
        self.c = self.app.test_client()
        self.entrar(email="ana@x.com")
        self.avaliar(b1)
        ids = [m["id"] for m in self.consulta("SELECT id FROM matches ORDER BY id")]
        self.concluir(ids[0])
        self.concluir(ids[1])                    # a jaqueta já foi trocada
        estados = [m["estado"] for m in self.consulta("SELECT estado FROM matches ORDER BY id")]
        self.assertEqual(estados, ["concluido", "ativo"])


if __name__ == "__main__":
    unittest.main()
