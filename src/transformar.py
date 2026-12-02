"""Transform: converte os registros brutos em DataFrames limpos e grava os CSVs.

Cada função devolve (DataFrame, descartes), onde descartes é {motivo: quantidade}.
São funções puras (não acessam rede nem disco), por isso são fáceis de testar.
"""

from collections import Counter
from pathlib import Path

import pandas as pd

Descartes = dict[str, int]


def _descartar_invalidos(df: pd.DataFrame, colunas: list[str], motivo: str, descartes: Counter) -> pd.DataFrame:
    """Remove linhas com NaN/NaT nas colunas dadas e conta o motivo."""
    invalidas = df[colunas].isna().any(axis=1)
    if invalidas.any():
        descartes[motivo] += int(invalidas.sum())
    return df[~invalidas]


def _vazio(colunas: list[str]) -> pd.DataFrame:
    return pd.DataFrame(columns=colunas)


def transformar_dolar(registros: list[dict]) -> tuple[pd.DataFrame, Descartes]:
    """PTAX -> DATA, COMPRA, VENDA. Se houver mais de uma cotação no dia, fica a última."""
    colunas = ["DATA", "COMPRA", "VENDA"]
    descartes: Counter = Counter()
    if not registros:
        return _vazio(colunas), dict(descartes)

    df = pd.DataFrame(registros)
    # errors="coerce" troca valores inválidos por NaT/NaN em vez de quebrar o pipeline;
    # depois essas linhas são descartadas e contadas.
    # format="ISO8601" porque a API varia a precisão dos milissegundos.
    df["DATA_HORA"] = pd.to_datetime(df.get("dataHoraCotacao"), format="ISO8601", errors="coerce")
    df["COMPRA"] = pd.to_numeric(df.get("cotacaoCompra"), errors="coerce")
    df["VENDA"] = pd.to_numeric(df.get("cotacaoVenda"), errors="coerce")

    df = _descartar_invalidos(df, ["DATA_HORA"], "data inválida", descartes)
    df = _descartar_invalidos(df, ["COMPRA", "VENDA"], "cotação ausente ou não numérica", descartes)

    df["DATA"] = df["DATA_HORA"].dt.normalize()
    # Ordena por horário e mantém a última de cada dia: o resultado não depende
    # da ordem em que a API devolveu os registros.
    df = df.sort_values("DATA_HORA", kind="stable")
    total = len(df)
    df = df.drop_duplicates("DATA", keep="last")
    if total - len(df):
        descartes["mais de uma cotação no dia (mantida a última)"] += total - len(df)

    df["COMPRA"] = df["COMPRA"].round(4)
    df["VENDA"] = df["VENDA"].round(4)
    return df[colunas].reset_index(drop=True), dict(descartes)


def _transformar_sgs(registros: list[dict], coluna_data: str, coluna_valor: str) -> tuple[pd.DataFrame, Descartes]:
    """Lógica comum das séries SGS: {'data': 'dd/mm/aaaa', 'valor': '4.50'} (tudo string)."""
    colunas = [coluna_data, coluna_valor]
    descartes: Counter = Counter()
    if not registros:
        return _vazio(colunas), dict(descartes)

    df = pd.DataFrame(registros)
    df[coluna_data] = pd.to_datetime(df.get("data"), format="%d/%m/%Y", errors="coerce")
    df[coluna_valor] = pd.to_numeric(df.get("valor"), errors="coerce")

    df = _descartar_invalidos(df, [coluna_data], "data inválida", descartes)
    df = _descartar_invalidos(df, [coluna_valor], "valor ausente ou não numérico", descartes)

    df = df.sort_values(coluna_data, kind="stable")
    total = len(df)
    df = df.drop_duplicates(coluna_data, keep="last")
    if total - len(df):
        descartes["data repetida"] += total - len(df)

    df[coluna_valor] = df[coluna_valor].round(2)
    return df[colunas].reset_index(drop=True), dict(descartes)


def transformar_selic(registros: list[dict]) -> tuple[pd.DataFrame, Descartes]:
    """SGS 432 -> DATA, META (% a.a.)."""
    return _transformar_sgs(registros, "DATA", "META")


def transformar_ipca(registros: list[dict]) -> tuple[pd.DataFrame, Descartes]:
    """SGS 433 -> MES, VARIACAO (% no mês). MES é sempre o 1º dia do mês."""
    df, descartes = _transformar_sgs(registros, "MES", "VARIACAO")
    if not df.empty:
        # O SGS já manda dia 01, mas garantimos a regra em vez de confiar na API.
        df["MES"] = df["MES"].dt.to_period("M").dt.to_timestamp()
    return df, descartes


def salvar_csv(df: pd.DataFrame, caminho: Path, casas_decimais: int) -> None:
    """Grava o CSV de forma determinística (mesma entrada -> mesmos bytes)."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    saida = df.copy()
    coluna_data = saida.columns[0]
    saida[coluna_data] = pd.to_datetime(saida[coluna_data]).dt.strftime("%Y-%m-%d")
    saida.to_csv(
        caminho,
        index=False,
        float_format=f"%.{casas_decimais}f",  # casas fixas: 4.5 vira sempre "4.50"
        lineterminator="\n",  # evita \r\n no Windows: o arquivo é igual em qualquer SO
        encoding="utf-8",
    )
