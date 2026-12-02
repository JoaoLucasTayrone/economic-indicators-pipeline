from datetime import date

import pandas as pd

from src.extrair import janelas_anuais
from src.transformar import salvar_csv, transformar_dolar, transformar_ipca, transformar_selic


def _ptax(data_hora, compra=5.0, venda=5.1):
    return {"cotacaoCompra": compra, "cotacaoVenda": venda, "dataHoraCotacao": data_hora}


# ---------- dólar ----------

def test_dolar_mantem_ultima_cotacao_do_dia_mesmo_fora_de_ordem():
    registros = [
        _ptax("2025-04-23 13:06:30.443", venda=5.70),  # mais tarde, mas veio primeiro
        _ptax("2025-04-23 10:00:00.000", venda=5.60),
        _ptax("2025-04-22 13:00:00", venda=5.50),
    ]
    df, descartes = transformar_dolar(registros)

    assert list(df.columns) == ["DATA", "COMPRA", "VENDA"]
    assert df["DATA"].dt.strftime("%Y-%m-%d").tolist() == ["2025-04-22", "2025-04-23"]
    assert df["VENDA"].tolist() == [5.50, 5.70]
    assert descartes == {"mais de uma cotação no dia (mantida a última)": 1}


def test_dolar_aceita_precisao_variavel_de_milissegundos():
    df, _ = transformar_dolar([_ptax("2026-11-27 13:21:50.538969"), _ptax("2026-11-26 13:00:00.1")])
    assert len(df) == 2


def test_dolar_descarta_e_conta_linhas_invalidas():
    registros = [
        _ptax("2025-01-02 13:00:00"),
        _ptax("nao-e-data"),
        _ptax("2025-01-03 13:00:00", venda=None),
        _ptax("2025-01-06 13:00:00", compra="abc"),
    ]
    df, descartes = transformar_dolar(registros)

    assert len(df) == 1
    assert descartes == {"data inválida": 1, "cotação ausente ou não numérica": 2}


def test_dolar_arredonda_para_4_casas():
    df, _ = transformar_dolar([_ptax("2025-01-02 13:00:00", compra=5.123456, venda=5.987654)])
    assert df.loc[0, "COMPRA"] == 5.1235
    assert df.loc[0, "VENDA"] == 5.9877


def test_dolar_vazio():
    df, descartes = transformar_dolar([])
    assert df.empty and list(df.columns) == ["DATA", "COMPRA", "VENDA"]
    assert descartes == {}


# ---------- Selic ----------

def test_selic_converte_strings_ordena_e_remove_duplicadas():
    registros = [
        {"data": "02/01/2020", "valor": "4.50"},
        {"data": "01/01/2020", "valor": "4.50"},
        {"data": "02/01/2020", "valor": "4.50"},  # repetida (ex.: sobreposição de janelas)
    ]
    df, descartes = transformar_selic(registros)

    assert list(df.columns) == ["DATA", "META"]
    assert df["DATA"].dt.strftime("%Y-%m-%d").tolist() == ["2020-01-01", "2020-01-02"]  # dd/mm lido certo
    assert df["META"].tolist() == [4.5, 4.5]
    assert descartes == {"data repetida": 1}


def test_selic_descarta_valor_invalido():
    df, descartes = transformar_selic([{"data": "01/01/2020", "valor": ""}, {"data": "32/01/2020", "valor": "4.5"}])
    assert df.empty
    assert descartes == {"valor ausente ou não numérico": 1, "data inválida": 1}


# ---------- IPCA ----------

def test_ipca_mes_e_primeiro_dia():
    df, _ = transformar_ipca([{"data": "15/03/2025", "valor": "0.56"}, {"data": "01/02/2025", "valor": "1.31"}])

    assert list(df.columns) == ["MES", "VARIACAO"]
    assert df["MES"].dt.strftime("%Y-%m-%d").tolist() == ["2025-02-01", "2025-03-01"]


def test_ipca_aceita_variacao_negativa():
    df, _ = transformar_ipca([{"data": "01/06/2020", "valor": "-0.38"}])
    assert df.loc[0, "VARIACAO"] == -0.38


# ---------- CSV ----------

def test_salvar_csv_formato_e_deterministico(tmp_path):
    df, _ = transformar_selic([{"data": "01/01/2020", "valor": "4.5"}])
    caminho = tmp_path / "selic.csv"

    salvar_csv(df, caminho, casas_decimais=2)
    primeiro = caminho.read_bytes()
    salvar_csv(df, caminho, casas_decimais=2)

    assert primeiro == b"DATA,META\n2020-01-01,4.50\n"
    assert caminho.read_bytes() == primeiro


# ---------- janelas (função pura do extrair) ----------

def test_janelas_anuais_cobrem_o_periodo_sem_sobrepor():
    janelas = janelas_anuais(date(2020, 1, 1), date(2021, 6, 30))
    assert janelas == [
        (date(2020, 1, 1), date(2020, 12, 31)),
        (date(2021, 1, 1), date(2021, 6, 30)),
    ]


def test_janelas_anuais_comecando_em_29_de_fevereiro():
    janelas = janelas_anuais(date(2020, 2, 29), date(2021, 12, 31))
    assert janelas[0] == (date(2020, 2, 29), date(2021, 2, 28))
    assert janelas[1][0] == date(2021, 3, 1)


def test_janelas_anuais_periodo_invertido():
    assert janelas_anuais(date(2021, 1, 1), date(2020, 1, 1)) == []
