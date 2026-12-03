-- ERP fictício da "Atlântica Importadora" (empresa inventada, dados sintéticos).
-- Simula o banco transacional (OLTP) de onde o pipeline extrai os dados de negócio.
-- O Postgres roda este arquivo sozinho na primeira subida do container
-- (/docker-entrypoint-initdb.d).

CREATE SCHEMA IF NOT EXISTS erp;
SET search_path TO erp;

-- Toda tabela tem criado_em/atualizado_em. atualizado_em é a "marca d'água"
-- da extração incremental: o pipeline busca só o que mudou desde a última carga.
-- Nada é apagado de verdade (status = 'cancelado'): um DELETE físico não
-- deixaria rastro para a extração incremental perceber.
-- clock_timestamp() e não now(): now() é o início da transação, então um lote
-- inteiro ganharia o mesmo horário e viraria uma "fronteira" enorme na carga
-- incremental (que usa >=). clock_timestamp() é o horário real de cada linha.
CREATE OR REPLACE FUNCTION marcar_atualizacao() RETURNS trigger AS $$
BEGIN
    NEW.atualizado_em := clock_timestamp();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TABLE fornecedores (
    fornecedor_id  SERIAL PRIMARY KEY,
    nome           TEXT        NOT NULL,
    pais           TEXT        NOT NULL,
    categoria      TEXT        NOT NULL,
    criado_em      TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    atualizado_em  TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE clientes (
    cliente_id     SERIAL PRIMARY KEY,
    nome           TEXT        NOT NULL,
    segmento       TEXT        NOT NULL,
    uf             CHAR(2)     NOT NULL,
    criado_em      TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    atualizado_em  TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

-- Compra no exterior: acertada em USD na data do pedido, paga semanas depois.
-- A diferença do dólar entre as duas datas é a variação cambial.
CREATE TABLE pedidos_importacao (
    pedido_id      SERIAL PRIMARY KEY,
    fornecedor_id  INT           NOT NULL REFERENCES fornecedores,
    data_pedido    DATE          NOT NULL,
    data_pagamento DATE,                          -- NULL enquanto não pago
    valor_usd      NUMERIC(14,2) NOT NULL CHECK (valor_usd > 0),
    status         TEXT          NOT NULL CHECK (status IN ('aberto', 'pago', 'cancelado')),
    criado_em      TIMESTAMPTZ   NOT NULL DEFAULT clock_timestamp(),
    atualizado_em  TIMESTAMPTZ   NOT NULL DEFAULT clock_timestamp()
);

-- Contrato de venda/serviço com valor mensal reajustado pelo IPCA no aniversário.
CREATE TABLE contratos (
    contrato_id        SERIAL PRIMARY KEY,
    cliente_id         INT           NOT NULL REFERENCES clientes,
    data_inicio        DATE          NOT NULL,
    data_fim           DATE,                      -- NULL = vigente
    valor_mensal_base  NUMERIC(14,2) NOT NULL CHECK (valor_mensal_base > 0),
    indice_reajuste    TEXT          NOT NULL DEFAULT 'IPCA',
    status             TEXT          NOT NULL CHECK (status IN ('ativo', 'encerrado', 'cancelado')),
    criado_em          TIMESTAMPTZ   NOT NULL DEFAULT clock_timestamp(),
    atualizado_em      TIMESTAMPTZ   NOT NULL DEFAULT clock_timestamp()
);

-- Empréstimo com juros pós-fixados: Selic + spread ao ano, pagos mês a mês.
CREATE TABLE emprestimos (
    emprestimo_id  SERIAL PRIMARY KEY,
    banco          TEXT          NOT NULL,
    principal_brl  NUMERIC(14,2) NOT NULL CHECK (principal_brl > 0),
    data_inicio    DATE          NOT NULL,
    prazo_meses    INT           NOT NULL CHECK (prazo_meses > 0),
    spread_aa      NUMERIC(5,2)  NOT NULL,        -- % ao ano somado à Selic
    indexador      TEXT          NOT NULL DEFAULT 'SELIC',
    criado_em      TIMESTAMPTZ   NOT NULL DEFAULT clock_timestamp(),
    atualizado_em  TIMESTAMPTZ   NOT NULL DEFAULT clock_timestamp()
);

-- Índice em atualizado_em: a consulta incremental filtra por ele.
CREATE INDEX ON fornecedores       (atualizado_em);
CREATE INDEX ON clientes           (atualizado_em);
CREATE INDEX ON pedidos_importacao (atualizado_em);
CREATE INDEX ON contratos          (atualizado_em);
CREATE INDEX ON emprestimos        (atualizado_em);

CREATE TRIGGER t_fornecedores       BEFORE UPDATE ON fornecedores       FOR EACH ROW EXECUTE FUNCTION marcar_atualizacao();
CREATE TRIGGER t_clientes           BEFORE UPDATE ON clientes           FOR EACH ROW EXECUTE FUNCTION marcar_atualizacao();
CREATE TRIGGER t_pedidos_importacao BEFORE UPDATE ON pedidos_importacao FOR EACH ROW EXECUTE FUNCTION marcar_atualizacao();
CREATE TRIGGER t_contratos          BEFORE UPDATE ON contratos          FOR EACH ROW EXECUTE FUNCTION marcar_atualizacao();
CREATE TRIGGER t_emprestimos        BEFORE UPDATE ON emprestimos        FOR EACH ROW EXECUTE FUNCTION marcar_atualizacao();
