-- 03_transformacao.sql: monta as tabelas analíticas a partir das tabelas brutas.
-- CREATE OR REPLACE reconstrói tudo a cada execução: rodar de novo dá o mesmo resultado.
USE SCHEMA ESTUDO_DB.BCB;

-- DIARIO: um dia com cotação do dólar + a Selic meta vigente naquele dia.
-- ASOF JOIN pega, para cada linha de DOLAR, a linha de SELIC com a maior DATA
-- que ainda seja <= d.DATA (a "última conhecida"). Um JOIN comum por igualdade
-- perderia dias sem linha correspondente; o ASOF resolve isso mesmo que a
-- série da Selic tenha buracos.
CREATE OR REPLACE TABLE DIARIO AS
SELECT
    d.DATA,
    DATE_TRUNC('month', d.DATA) AS MES,
    d.VENDA                     AS DOLAR_VENDA,
    d.COMPRA                    AS DOLAR_COMPRA,
    s.META                      AS SELIC_META
FROM DOLAR d
    ASOF JOIN SELIC s
        MATCH_CONDITION (d.DATA >= s.DATA)
ORDER BY d.DATA;

-- MENSAL: um mês por linha com a variação do IPCA.
CREATE OR REPLACE TABLE MENSAL AS
SELECT
    MES,
    VARIACAO AS IPCA_VARIACAO
FROM IPCA
ORDER BY MES;
