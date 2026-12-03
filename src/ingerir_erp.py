"""E + L do ERP: copia do Postgres para o RAW do Snowflake só o que mudou.

Extração incremental por marca d'água (watermark):
1. Pergunta ao Snowflake qual o maior atualizado_em já carregado na tabela RAW.
2. Busca no Postgres as linhas com atualizado_em >= esse valor.
3. Acrescenta (append) no RAW. Cada mudança vira uma nova linha: o RAW guarda
   o histórico de versões, e o dbt fica com a versão mais recente de cada id.

Por que >= e não >: duas linhas podem ter o mesmo atualizado_em e uma delas
ter sido gravada depois da última carga. Com >= nada se perde; o custo é
recarregar as linhas da fronteira, que o dbt descarta ao deduplicar
("pelo menos uma vez" + deduplicação no destino).

A marca d'água vem do destino, não de um arquivo de estado: se uma carga
falhar no meio, a próxima recomeça do ponto certo sozinha.

Uso:
  python -m src.ingerir_erp             incremental
  python -m src.ingerir_erp --completa  esvazia o RAW do ERP e recarrega tudo
"""

import argparse
import logging
from datetime import datetime, timezone

import pandas as pd
from psycopg import sql
from snowflake.connector.pandas_tools import write_pandas

from src.carregar import SCHEMA_RAW, conectar
from src.erp_db import conectar_erp

log = logging.getLogger("ingerir_erp")

# tabela no Postgres (schema erp) -> tabela no RAW do Snowflake
TABELAS = {
    "fornecedores": "ERP_FORNECEDORES",
    "clientes": "ERP_CLIENTES",
    "pedidos_importacao": "ERP_PEDIDOS_IMPORTACAO",
    "contratos": "ERP_CONTRATOS",
    "emprestimos": "ERP_EMPRESTIMOS",
}


def marca_dagua(cur_sf, tabela_raw: str) -> datetime | None:
    """Maior atualizado_em já carregado (UTC). None = tabela vazia, carga completa."""
    cur_sf.execute(f"SELECT MAX(ATUALIZADO_EM) FROM {SCHEMA_RAW}.{tabela_raw}")
    valor = cur_sf.fetchone()[0]
    return None if valor is None else valor.replace(tzinfo=timezone.utc)


def extrair(conn_pg, tabela: str, desde: datetime | None) -> pd.DataFrame:
    consulta = sql.SQL("SELECT * FROM erp.{} ").format(sql.Identifier(tabela))
    params: tuple = ()
    if desde is not None:
        consulta += sql.SQL("WHERE atualizado_em >= %s ")
        params = (desde,)
    consulta += sql.SQL("ORDER BY atualizado_em")
    with conn_pg.cursor() as cur:
        cur.execute(consulta, params)
        colunas = [c.name.upper() for c in cur.description]
        return pd.DataFrame(cur.fetchall(), columns=colunas)


def preparar(df: pd.DataFrame, carregado_em: datetime) -> pd.DataFrame:
    """Ajusta tipos para o RAW: horários em UTC sem fuso (TIMESTAMP_NTZ) e valores exatos (sem float)."""
    df = df.copy()
    for coluna in ("CRIADO_EM", "ATUALIZADO_EM"):
        df[coluna] = pd.to_datetime(df[coluna], utc=True).dt.tz_localize(None)
    for coluna in df.columns:
        if df[coluna].map(lambda v: v.__class__.__name__ == "Decimal").any():
            # Decimal -> string: o Snowflake converte para NUMBER(14,2) sem perder centavos.
            df[coluna] = df[coluna].map(lambda v: None if v is None else str(v))
    df["_CARREGADO_EM"] = carregado_em
    return df


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    p = argparse.ArgumentParser(description="Carga incremental do ERP para o RAW.")
    p.add_argument("--completa", action="store_true", help="esvazia o RAW do ERP e recarrega tudo")
    args = p.parse_args()

    carregado_em = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    with conectar_erp() as conn_pg, conectar() as conn_sf:
        cur_sf = conn_sf.cursor()
        for tabela, tabela_raw in TABELAS.items():
            if args.completa:
                cur_sf.execute(f"TRUNCATE TABLE {SCHEMA_RAW}.{tabela_raw}")
            desde = marca_dagua(cur_sf, tabela_raw)
            df = extrair(conn_pg, tabela, desde)
            if df.empty:
                log.info("%s: nada novo desde %s", tabela_raw, desde)
                continue
            ok, _, linhas, _ = write_pandas(
                conn_sf, preparar(df, carregado_em), tabela_raw, schema=SCHEMA_RAW,
                auto_create_table=False, use_logical_type=True,
            )
            if not ok:
                raise RuntimeError(f"Falha ao carregar {SCHEMA_RAW}.{tabela_raw}")
            log.info("%s: %d linhas (%s)", tabela_raw, linhas, "completa" if desde is None else f"desde {desde:%Y-%m-%d %H:%M:%S}")


if __name__ == "__main__":
    main()
