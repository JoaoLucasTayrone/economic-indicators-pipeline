-- 02_tabelas_raw.sql: tabelas de pouso (landing) dos dados brutos.
-- Tudo VARCHAR de propósito: o RAW guarda o valor exatamente como a API mandou.
-- Converter tipos aqui faria uma linha inválida quebrar a carga inteira; no dbt
-- a conversão usa TRY_TO_* e a linha inválida é tratada (e contada) lá.
USE SCHEMA ESTUDO_DB.RAW;

-- PTAX: uma linha por cotação recebida (pode haver mais de uma no mesmo dia).
CREATE TABLE IF NOT EXISTS PTAX_COTACOES (
    COTACAO_COMPRA    VARCHAR,
    COTACAO_VENDA     VARCHAR,
    DATA_HORA_COTACAO VARCHAR,          -- ex.: '2025-04-23 13:06:30.443'
    _CARREGADO_EM     TIMESTAMP_NTZ     -- auditoria: quando a carga aconteceu (UTC)
);

-- SGS: as duas séries na mesma tabela, separadas pelo código
-- (432 = Selic meta, 433 = IPCA). Mesmo formato de resposta, mesma tabela.
CREATE TABLE IF NOT EXISTS SGS_SERIES (
    CODIGO_SERIE  VARCHAR,
    DATA          VARCHAR,              -- 'dd/mm/aaaa'
    VALOR         VARCHAR,              -- ex.: '4.50'
    _CARREGADO_EM TIMESTAMP_NTZ
);
