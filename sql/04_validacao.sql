-- 04_validacao.sql: confere se a carga e a transformação deram certo.
USE SCHEMA ESTUDO_DB.BCB;

-- 1) Linhas e período coberto por tabela.
--    Esperado: DOLAR = DIARIO (o ASOF JOIN mantém todas as linhas do dólar)
--    e IPCA = MENSAL.
SELECT 'DOLAR'  AS TABELA, COUNT(*) AS LINHAS, MIN(DATA) AS DATA_MIN, MAX(DATA) AS DATA_MAX FROM DOLAR
UNION ALL
SELECT 'SELIC',  COUNT(*), MIN(DATA), MAX(DATA) FROM SELIC
UNION ALL
SELECT 'IPCA',   COUNT(*), MIN(MES),  MAX(MES)  FROM IPCA
UNION ALL
SELECT 'DIARIO', COUNT(*), MIN(DATA), MAX(DATA) FROM DIARIO
UNION ALL
SELECT 'MENSAL', COUNT(*), MIN(MES),  MAX(MES)  FROM MENSAL
ORDER BY TABELA;

-- 2) SELIC_META não pode ter nulos. Um nulo significaria um dia de dólar
--    anterior à primeira data da SELIC (ASOF sem correspondência).
SELECT
    COUNT_IF(SELIC_META IS NULL)                                   AS SELIC_META_NULOS,
    IFF(COUNT_IF(SELIC_META IS NULL) = 0, 'OK', 'FALHOU')          AS RESULTADO
FROM DIARIO;
