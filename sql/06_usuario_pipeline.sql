-- 06_usuario_pipeline.sql: usuário de serviço usado pelo Airflow e pelo CI.
-- Rodar como ACCOUNTADMIN, depois de 01 e 02.
--
-- Por que um usuário separado? Um processo automático não pode abrir navegador
-- (externalbrowser) e não deve usar a conta de uma pessoa. TYPE = SERVICE bloqueia
-- login por senha/navegador: só entra com a chave privada (key-pair).
-- Por que uma role própria? Privilégio mínimo: se a chave vazar, o estrago fica
-- limitado a este pipeline.

USE ROLE ACCOUNTADMIN;

CREATE ROLE IF NOT EXISTS PIPELINE_BCB_ROLE;
GRANT ROLE PIPELINE_BCB_ROLE TO ROLE SYSADMIN;  -- boa prática: toda role sob SYSADMIN

GRANT USAGE ON WAREHOUSE ESTUDO_WH TO ROLE PIPELINE_BCB_ROLE;
GRANT USAGE ON DATABASE ESTUDO_DB TO ROLE PIPELINE_BCB_ROLE;

-- ---------- RAW: carga feita pelo Python ----------
GRANT USAGE ON SCHEMA ESTUDO_DB.RAW TO ROLE PIPELINE_BCB_ROLE;
-- write_pandas cria um stage e um file format temporários para o COPY.
GRANT CREATE STAGE, CREATE FILE FORMAT ON SCHEMA ESTUDO_DB.RAW TO ROLE PIPELINE_BCB_ROLE;
-- TRUNCATE + INSERT é o que o write_pandas faz com overwrite=True.
GRANT SELECT, INSERT, TRUNCATE ON TABLE ESTUDO_DB.RAW.PTAX_COTACOES TO ROLE PIPELINE_BCB_ROLE;
GRANT SELECT, INSERT, TRUNCATE ON TABLE ESTUDO_DB.RAW.SGS_SERIES    TO ROLE PIPELINE_BCB_ROLE;

-- ---------- BCB: modelos do dbt ----------
GRANT USAGE, CREATE TABLE, CREATE VIEW ON SCHEMA ESTUDO_DB.BCB TO ROLE PIPELINE_BCB_ROLE;
-- O dbt recria os modelos; para substituir uma tabela é preciso ser dono dela.
-- COPY CURRENT GRANTS mantém o acesso que outras roles já tinham.
GRANT OWNERSHIP ON TABLE ESTUDO_DB.BCB.DIARIO TO ROLE PIPELINE_BCB_ROLE COPY CURRENT GRANTS;
GRANT OWNERSHIP ON TABLE ESTUDO_DB.BCB.MENSAL TO ROLE PIPELINE_BCB_ROLE COPY CURRENT GRANTS;
-- O CI roda o dbt num schema próprio (ex.: BCB_CI), criado pelo próprio dbt.
GRANT CREATE SCHEMA ON DATABASE ESTUDO_DB TO ROLE PIPELINE_BCB_ROLE;

-- Cole a chave PÚBLICA (conteúdo do .pub sem as linhas BEGIN/END, numa linha só).
-- A chave privada nunca entra aqui nem no repositório.
CREATE USER IF NOT EXISTS PIPELINE_BCB
    TYPE = SERVICE
    DEFAULT_ROLE = PIPELINE_BCB_ROLE
    DEFAULT_WAREHOUSE = ESTUDO_WH
    DEFAULT_NAMESPACE = ESTUDO_DB.RAW
    RSA_PUBLIC_KEY = '<COLE_A_CHAVE_PUBLICA_AQUI>'
    COMMENT = 'Usuário de serviço do pipeline de indicadores (Airflow e CI).';

GRANT ROLE PIPELINE_BCB_ROLE TO USER PIPELINE_BCB;

-- Confere: RSA_PUBLIC_KEY_FP deve estar preenchido.
DESC USER PIPELINE_BCB;
