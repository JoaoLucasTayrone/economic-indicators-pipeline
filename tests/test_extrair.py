"""Testa o retry sem rede: uma sessão falsa devolve respostas pré-definidas."""

import pytest
import requests

from src import extrair


class RespostaFalsa:
    def __init__(self, status, corpo=None, texto=""):
        self.status_code = status
        self._corpo = corpo
        self.text = texto

    def json(self):
        return self._corpo

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


class SessaoFalsa:
    def __init__(self, respostas):
        self.respostas = list(respostas)
        self.chamadas = 0

    def get(self, url, params, timeout):
        assert timeout  # toda requisição precisa ter timeout
        self.chamadas += 1
        r = self.respostas.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


@pytest.fixture
def esperas(monkeypatch):
    """Troca time.sleep por um registro das esperas (o teste não dorme de verdade)."""
    registradas = []
    monkeypatch.setattr(extrair.time, "sleep", registradas.append)
    return registradas


def test_retry_com_backoff_ate_dar_certo(esperas):
    sessao = SessaoFalsa([requests.Timeout(), RespostaFalsa(503), RespostaFalsa(200, [{"ok": 1}])])
    assert extrair.get_json("u", {}, sessao) == [{"ok": 1}]
    assert esperas == [1, 2]


def test_desiste_apos_esgotar_tentativas(esperas):
    sessao = SessaoFalsa([requests.ConnectionError()] * 4)
    with pytest.raises(RuntimeError, match="4 tentativas"):
        extrair.get_json("u", {}, sessao)
    assert esperas == [1, 2, 4]
    assert sessao.chamadas == 4


def test_erro_4xx_nao_e_repetido(esperas):
    sessao = SessaoFalsa([RespostaFalsa(400)])
    with pytest.raises(requests.HTTPError):
        extrair.get_json("u", {}, sessao)
    assert esperas == []


def test_404_sem_dados_do_sgs_vira_lista_vazia(esperas):
    corpo = '{"erro":{"statusCode":404,"detail":"... Value(s) not found"}}'
    sessao = SessaoFalsa([RespostaFalsa(404, texto=corpo)])
    assert extrair.extrair_sgs(433, extrair.date(2026, 11, 20), extrair.date(2026, 11, 29), sessao) == []
    assert esperas == []


# ---------- janelas (função pura) ----------

def test_janelas_anuais_cobrem_o_periodo_sem_sobrepor():
    janelas = extrair.janelas_anuais(extrair.date(2020, 1, 1), extrair.date(2021, 6, 30))
    assert janelas == [
        (extrair.date(2020, 1, 1), extrair.date(2020, 12, 31)),
        (extrair.date(2021, 1, 1), extrair.date(2021, 6, 30)),
    ]


def test_janelas_anuais_comecando_em_29_de_fevereiro():
    janelas = extrair.janelas_anuais(extrair.date(2020, 2, 29), extrair.date(2021, 12, 31))
    assert janelas[0] == (extrair.date(2020, 2, 29), extrair.date(2021, 2, 28))
    assert janelas[1][0] == extrair.date(2021, 3, 1)


def test_janelas_anuais_periodo_invertido():
    assert extrair.janelas_anuais(extrair.date(2021, 1, 1), extrair.date(2020, 1, 1)) == []
