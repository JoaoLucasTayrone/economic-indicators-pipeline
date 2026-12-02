-- 02_tabelas.sql: tabelas que recebem os CSVs (camada bruta, 1:1 com os arquivos).
USE SCHEMA ESTUDO_DB.BCB;

-- NUMBER(10,4): o PTAX publica 4 casas decimais. NUMBER (decimal exato) e não FLOAT,
-- porque FLOAT guarda aproximações binárias (ex.: 5.688 vira 5.68799999...).
CREATE TABLE IF NOT EXISTS DOLAR (
    DATA   DATE,
    COMPRA NUMBER(10, 4),
    VENDA  NUMBER(10, 4)
);

-- Selic meta em % ao ano, uma linha por dia corrido (inclui fins de semana).
CREATE TABLE IF NOT EXISTS SELIC (
    DATA DATE,
    META NUMBER(6, 2)
);

-- IPCA em % no mês; MES é sempre o 1º dia do mês.
CREATE TABLE IF NOT EXISTS IPCA (
    MES      DATE,
    VARIACAO NUMBER(6, 2)
);
