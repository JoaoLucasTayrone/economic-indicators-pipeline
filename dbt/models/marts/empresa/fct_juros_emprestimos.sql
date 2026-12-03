-- Juros de cada empréstimo, mês a mês. Empréstimo "bullet": o principal é
-- pago no fim e os juros todo mês, então o saldo é sempre o principal.
-- Taxa do mês = Selic meta média do mês + spread do contrato (% ao ano),
-- convertida para mensal por juros compostos: (1 + taxa_aa)^(1/12) - 1.
with selic_mensal as (
    select date_trunc('month', data) as mes, avg(meta) as selic_media_aa
    from {{ ref('stg_selic') }}
    group by 1
),

meses as (
    -- Calendário de meses de 2020 até o último mês com Selic publicada.
    select dateadd(month, row_number() over (order by seq4()) - 1, '2020-01-01'::date) as mes
    from table(generator(rowcount => 240))
    qualify mes <= (select max(mes) from selic_mensal)
),

emprestimo_mes as (
    -- Juros começam no mês seguinte à contratação e param no vencimento.
    select e.*, m.mes
    from {{ ref('stg_erp__emprestimos') }} as e
        join meses as m
            on m.mes >  date_trunc('month', e.data_inicio)
           and m.mes <= dateadd(month, e.prazo_meses, date_trunc('month', e.data_inicio))
)

select
    em.emprestimo_id,
    em.banco,
    em.mes,
    em.principal_brl,
    s.selic_media_aa,
    em.spread_aa,
    s.selic_media_aa + em.spread_aa                                                       as taxa_aa,
    round(em.principal_brl * (power(1 + (s.selic_media_aa + em.spread_aa) / 100, 1 / 12) - 1), 2) as juros_brl
from emprestimo_mes as em
    join selic_mensal as s on s.mes = em.mes
