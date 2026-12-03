-- Receita de cada contrato, mês a mês, com reajuste anual pelo IPCA.
-- Regra (comum em contratos reais): a cada aniversário o valor é corrigido
-- pelo IPCA acumulado em 12 meses, usando o índice de 2 meses antes do
-- aniversário (o último já divulgado na data do reajuste). Reajustes se
-- acumulam: o 2º incide sobre o valor já reajustado pelo 1º.
with ipca_12m as (
    -- Acumulado em 12 meses = produto dos (1 + taxa) da janela, menos 1.
    -- EXP(SUM(LN(x))) é o produto em SQL. Só vale com 12 meses completos.
    select
        mes,
        iff(
            count(*) over (order by mes rows between 11 preceding and current row) = 12,
            exp(sum(ln(1 + variacao / 100)) over (order by mes rows between 11 preceding and current row)) - 1,
            null
        ) as ipca_12m
    from {{ ref('stg_ipca') }}
),

numeros as (
    select row_number() over (order by seq4()) as n
    from table(generator(rowcount => 240))
),

contratos as (
    -- Cancelado = nunca faturou. Encerrado fatura até o mês anterior ao fim.
    select *, date_trunc('month', data_inicio) as mes_inicio
    from {{ ref('stg_erp__contratos') }}
    where status <> 'cancelado'
),

reajustes as (
    -- k-ésimo aniversário de cada contrato e o fator acumulado até ele.
    -- IPCA ainda não divulgado (borda dos dados) = sem reajuste, por segurança.
    select
        c.contrato_id,
        n.n                                                                       as aniversario,
        exp(sum(ln(1 + coalesce(i.ipca_12m, 0))) over (partition by c.contrato_id order by n.n)) as fator_acumulado
    from contratos as c
        join numeros as n
            on dateadd(month, 12 * n.n, c.mes_inicio) < date_trunc('month', current_date)
        left join ipca_12m as i
            on i.mes = dateadd(month, 12 * n.n - 2, c.mes_inicio)
),

contrato_mes as (
    -- Meses faturados: do início até o mês passado (ou até o fim do contrato).
    select
        c.contrato_id,
        c.cliente_id,
        c.valor_mensal_base,
        dateadd(month, n.n - 1, c.mes_inicio)                as mes,
        floor((n.n - 1) / 12)                                as aniversarios_passados
    from contratos as c
        join numeros as n
            on dateadd(month, n.n - 1, c.mes_inicio) < date_trunc('month', current_date)
           and (c.data_fim is null or dateadd(month, n.n - 1, c.mes_inicio) < date_trunc('month', c.data_fim))
)

select
    cm.contrato_id,
    cm.cliente_id,
    cm.mes,
    cm.valor_mensal_base,
    coalesce(r.fator_acumulado, 1)                                   as fator_reajuste,
    round(cm.valor_mensal_base * coalesce(r.fator_acumulado, 1), 2)  as receita_brl,
    round(cm.valor_mensal_base * (coalesce(r.fator_acumulado, 1) - 1), 2) as receita_reajuste_brl
from contrato_mes as cm
    left join reajustes as r
        on r.contrato_id = cm.contrato_id
       and r.aniversario = cm.aniversarios_passados
