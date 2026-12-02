"""Load (opcional): sobe os CSVs de data/ para as tabelas do Snowflake.

Pré-requisito: rodar sql/01_setup.sql e sql/02_tabelas.sql antes.
Uso: python -m src.carregar
"""

import logging
import os
from pathlib import Path

import pandas as pd
import snowflake.connector
from dotenv import load_dotenv
from snowflake.connector.pandas_tools import write_pandas

log = logging.getLogger("carga")

PASTA_DADOS = Path("data")
# arquivo -> (tabela, coluna de data)
CARGAS = {
    "dolar.csv": ("DOLAR", "DATA"),
    "selic.csv": ("SELIC", "DATA"),
    "ipca.csv": ("IPCA", "MES"),
}


def conectar():
    # Credenciais vêm só do ambiente (.env). externalbrowser abre o login (SSO)
    # no navegador, então nenhuma senha fica no código nem no .env.
    load_dotenv()
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        authenticator="externalbrowser",
        role=os.getenv("SNOWFLAKE_ROLE") or None,
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE", "ESTUDO_WH"),
        database=os.getenv("SNOWFLAKE_DATABASE", "ESTUDO_DB"),
        schema=os.getenv("SNOWFLAKE_SCHEMA", "BCB"),
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    with conectar() as conn:
        for arquivo, (tabela, coluna_data) in CARGAS.items():
            df = pd.read_csv(PASTA_DADOS / arquivo)
            # Objetos date viram DATE no Snowflake (string viraria erro de tipo).
            df[coluna_data] = pd.to_datetime(df[coluna_data]).dt.date
            # overwrite=True faz TRUNCATE + COPY: recarregar não duplica linhas e
            # mantém os tipos definidos em 02_tabelas.sql.
            ok, _, linhas, _ = write_pandas(conn, df, tabela, overwrite=True, auto_create_table=False)
            if not ok:
                raise RuntimeError(f"Falha ao carregar {tabela}")
            log.info("%s: %d linhas carregadas", tabela, linhas)


if __name__ == "__main__":
    main()
