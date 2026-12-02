-- 05_semantic_view.sql: camada semântica usada pelo Cortex Analyst / agente.
-- A semantic view descreve o significado de negócio das tabelas (o que é cada
-- coluna, sinônimos, métricas e como as tabelas se ligam). O agente lê isso para
-- transformar perguntas em linguagem natural em SQL correto.
USE SCHEMA ESTUDO_DB.BCB;
USE WAREHOUSE ESTUDO_WH;

CREATE OR REPLACE SEMANTIC VIEW ESTUDO_DB.BCB.INDICADORES

    TABLES (
        diario AS ESTUDO_DB.BCB.DIARIO
            PRIMARY KEY (DATA)
            WITH SYNONYMS = ('cotações diárias', 'dólar diário')
            COMMENT = 'Um dia útil por linha: cotação PTAX do dólar e a Selic meta vigente no dia.',
        mensal AS ESTUDO_DB.BCB.MENSAL
            PRIMARY KEY (MES)
            WITH SYNONYMS = ('inflação mensal')
            COMMENT = 'Um mês por linha: variação mensal do IPCA.'
    )

    -- Cada dia pertence a um mês: DIARIO.MES -> MENSAL.MES (muitos para um).
    -- É isso que permite cruzar dólar/Selic com a inflação do mesmo mês.
    RELATIONSHIPS (
        diario_no_mes AS diario (MES) REFERENCES mensal
    )

    FACTS (
        diario.dolar_venda AS DOLAR_VENDA
            COMMENT = 'Cotação PTAX de venda do dólar em reais (R$ por US$).',
        diario.dolar_compra AS DOLAR_COMPRA
            COMMENT = 'Cotação PTAX de compra do dólar em reais (R$ por US$).',
        diario.selic_meta AS SELIC_META
            COMMENT = 'Taxa Selic meta definida pelo Copom, em % ao ano, vigente no dia.',
        mensal.ipca_variacao AS IPCA_VARIACAO
            COMMENT = 'Variação do IPCA no mês, em %.'
    )

    DIMENSIONS (
        diario.data AS DATA WITH SYNONYMS = ('dia', 'data da cotação')
            COMMENT = 'Data da cotação (somente dias úteis).',
        diario.ano AS YEAR(DATA) WITH SYNONYMS = ('ano')
            COMMENT = 'Ano da cotação.',
        mensal.mes AS MES WITH SYNONYMS = ('mês', 'competência')
            COMMENT = 'Mês de referência, sempre o 1º dia do mês.',
        mensal.ano_ipca AS YEAR(MES)
            COMMENT = 'Ano de referência do IPCA.'
    )

    METRICS (
        diario.dolar_medio AS AVG(diario.dolar_venda) WITH SYNONYMS = ('dólar médio', 'média do dólar')
            COMMENT = 'Média da cotação de venda do dólar no período.',
        diario.dolar_maximo AS MAX(diario.dolar_venda)
            COMMENT = 'Maior cotação de venda do dólar no período.',
        diario.dolar_minimo AS MIN(diario.dolar_venda)
            COMMENT = 'Menor cotação de venda do dólar no período.',
        diario.selic_media AS AVG(diario.selic_meta) WITH SYNONYMS = ('juros médio', 'selic média')
            COMMENT = 'Média da Selic meta (% a.a.) no período.',
        diario.selic_maxima AS MAX(diario.selic_meta)
            COMMENT = 'Maior Selic meta (% a.a.) no período.',
        -- Inflação acumulada é composta, não soma: (1+a)(1+b)... - 1.
        -- EXP(SUM(LN(x))) é o produto dos x, um truque comum em SQL.
        mensal.ipca_acumulado
            AS (EXP(SUM(LN(1 + mensal.ipca_variacao / 100))) - 1) * 100
            WITH SYNONYMS = ('inflação acumulada', 'IPCA acumulado')
            COMMENT = 'Inflação acumulada (IPCA) no período, em %, composta mês a mês.',
        mensal.ipca_medio AS AVG(mensal.ipca_variacao)
            COMMENT = 'Média da variação mensal do IPCA no período, em %.'
    )

    COMMENT = 'Indicadores econômicos do Banco Central: dólar PTAX, Selic meta e IPCA, desde 2020.';

-- Teste rápido: dólar médio, Selic média e IPCA acumulado por ano.
SELECT * FROM SEMANTIC_VIEW(
    ESTUDO_DB.BCB.INDICADORES
    DIMENSIONS mensal.ano_ipca
    METRICS diario.dolar_medio, diario.selic_media, mensal.ipca_acumulado
)
ORDER BY ano_ipca;
