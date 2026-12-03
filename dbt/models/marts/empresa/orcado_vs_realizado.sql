-- Premissas do orçamento (seed) contra o que os indicadores reais mostraram.
-- Só anos com o IPCA dos 12 meses publicado entram no acumulado do ano.
with dolar_ano as (
    select year(data) as ano, avg(venda) as dolar_medio
    from {{ ref('stg_dolar') }}
    group by 1
),

ipca_ano as (
    select year(mes) as ano, (exp(sum(ln(1 + variacao / 100))) - 1) * 100 as ipca_acumulado_aa, count(*) as meses
    from {{ ref('stg_ipca') }}
    group by 1
),

selic_ano as (
    select year(data) as ano, avg(meta) as selic_media_aa
    from {{ ref('stg_selic') }}
    group by 1
)

select
    o.ano,
    o.dolar_orcado,
    round(d.dolar_medio, 4)                                   as dolar_realizado,
    round(d.dolar_medio - o.dolar_orcado, 4)                  as dolar_desvio,
    o.ipca_orcado_aa,
    round(iff(i.meses = 12, i.ipca_acumulado_aa, null), 2)    as ipca_realizado_aa,
    round(iff(i.meses = 12, i.ipca_acumulado_aa, null) - o.ipca_orcado_aa, 2) as ipca_desvio,
    o.selic_orcada_aa,
    round(s.selic_media_aa, 2)                                as selic_realizada_aa,
    round(s.selic_media_aa - o.selic_orcada_aa, 2)            as selic_desvio
from {{ ref('orcamento') }} as o
    left join dolar_ano as d on d.ano = o.ano
    left join ipca_ano  as i on i.ano = o.ano
    left join selic_ano as s on s.ano = o.ano
