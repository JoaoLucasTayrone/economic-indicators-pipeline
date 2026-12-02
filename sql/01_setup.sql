-- 01_setup.sql: cria a infraestrutura (warehouse, database e schemas).
-- IF NOT EXISTS deixa o script reexecutável sem erro.

-- XSMALL é o menor (e mais barato) tamanho: sobra para alguns milhares de linhas.
-- AUTO_SUSPEND=60 desliga após 60s ocioso (só se paga crédito com ele ligado).
-- AUTO_RESUME liga sozinho quando chega uma query.
-- INITIALLY_SUSPENDED não gasta crédito só por ter sido criado.
CREATE WAREHOUSE IF NOT EXISTS ESTUDO_WH
    WAREHOUSE_SIZE = XSMALL
    AUTO_SUSPEND = 60
    AUTO_RESUME = TRUE
    INITIALLY_SUSPENDED = TRUE;

CREATE DATABASE IF NOT EXISTS ESTUDO_DB;

-- ELT em camadas:
--   RAW: dados exatamente como vieram das APIs (carregados pelo Python).
--   BCB: modelos do dbt (staging e marts), prontos para análise.
CREATE SCHEMA IF NOT EXISTS ESTUDO_DB.RAW;
CREATE SCHEMA IF NOT EXISTS ESTUDO_DB.BCB;

USE WAREHOUSE ESTUDO_WH;
USE SCHEMA ESTUDO_DB.RAW;
