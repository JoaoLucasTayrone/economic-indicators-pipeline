"""Load: sobe os CSVs brutos de data/raw/ para o schema RAW do Snowflake.

Pré-requisito: rodar sql/01_setup.sql e sql/02_tabelas_raw.sql antes.
Uso: python -m src.carregar
"""

import logging
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import snowflake.connector
from dotenv import load_dotenv
from snowflake.connector.pandas_tools import write_pandas

log = logging.getLogger("carga")

PASTA_DADOS = Path("data/raw")
SCHEMA_RAW = "RAW"
# arquivo -> tabela no schema RAW
CARGAS = {
    "ptax_cotacoes.csv": "PTAX_COTACOES",
    "sgs_series.csv": "SGS_SERIES",
}


def _autenticacao() -> dict:
    """Escolhe como autenticar, sempre a partir de variáveis de ambiente.

    - SNOWFLAKE_PRIVATE_KEY (texto PEM): key-pair do usuário de serviço
      (Airflow, CI). A chave vem de um secret; nada é gravado em disco.
    - SNOWFLAKE_PRIVATE_KEY_FILE: caminho de um arquivo PEM montado no
      container (ex.: /run/secrets/...), convenção _FILE das imagens Docker.
    - sem chave: externalbrowser, login de uma pessoa (SSO) pelo navegador.
    """
    chave_pem = os.getenv("SNOWFLAKE_PRIVATE_KEY")
    arquivo_chave = os.getenv("SNOWFLAKE_PRIVATE_KEY_FILE")
    if not chave_pem and arquivo_chave:
        chave_pem = Path(arquivo_chave).read_text()
    if not chave_pem:
        return {"authenticator": "externalbrowser"}

    from cryptography.hazmat.primitives import serialization

    chave = serialization.load_pem_private_key(chave_pem.encode(), password=None)
    # O conector espera a chave em bytes no formato DER/PKCS8.
    der = chave.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    return {"authenticator": "SNOWFLAKE_JWT", "private_key": der}


def conectar():
    # Credenciais vêm só do ambiente (.env localmente, secrets no Airflow/CI).
    load_dotenv()
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        role=os.getenv("SNOWFLAKE_ROLE") or None,
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE", "ESTUDO_WH"),
        database=os.getenv("SNOWFLAKE_DATABASE", "ESTUDO_DB"),
        schema=SCHEMA_RAW,
        **_autenticacao(),
    )


def ler_bruto(caminho: Path, carregado_em: datetime) -> pd.DataFrame:
    """Lê o CSV mantendo tudo como texto (dtype=str): o RAW guarda o valor original."""
    df = pd.read_csv(caminho, dtype=str)
    # Metadado de auditoria: quando esta versão dos dados entrou no banco.
    df["_CARREGADO_EM"] = carregado_em
    return df


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    # Mesmo horário para todas as tabelas da execução (UTC, sem fuso: TIMESTAMP_NTZ).
    carregado_em = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    with conectar() as conn:
        for arquivo, tabela in CARGAS.items():
            df = ler_bruto(PASTA_DADOS / arquivo, carregado_em)
            # Recarga completa: esvazia e copia de novo, então rodar duas vezes
            # não duplica linhas. O TRUNCATE é explícito (e não overwrite=True)
            # porque o overwrite do write_pandas tenta CREATE TABLE, privilégio
            # que a role do pipeline não tem no RAW (privilégio mínimo).
            conn.cursor().execute(f"TRUNCATE TABLE {SCHEMA_RAW}.{tabela}")
            # COPY para a tabela existente, mantendo os tipos de 02_tabelas_raw.sql.
            # use_logical_type grava o datetime como TIMESTAMP (sem ele, vira número).
            ok, _, linhas, _ = write_pandas(
                conn, df, tabela, schema=SCHEMA_RAW,
                auto_create_table=False, use_logical_type=True,
            )
            if not ok:
                raise RuntimeError(f"Falha ao carregar {SCHEMA_RAW}.{tabela}")
            log.info("%s.%s: %d linhas carregadas", SCHEMA_RAW, tabela, linhas)


if __name__ == "__main__":
    main()
