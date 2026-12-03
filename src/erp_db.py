"""Conexão com o Postgres do ERP fictício. Credenciais só do ambiente (.env)."""

import os

import psycopg
from dotenv import load_dotenv


def conectar_erp() -> psycopg.Connection:
    load_dotenv()
    return psycopg.connect(
        host=os.environ["ERP_DB_HOST"],
        port=int(os.getenv("ERP_DB_PORT", "5432")),
        dbname=os.environ["ERP_DB_NAME"],
        user=os.environ["ERP_DB_USER"],
        password=os.environ["ERP_DB_PASSWORD"],
    )
