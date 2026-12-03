-- DIARIO: um dia útil por linha, com o dólar e a Selic meta vigente no dia.
-- ASOF JOIN pega, para cada dia do dólar, a linha da Selic com a maior data
-- que ainda seja <= a do dólar (a "última conhecida"). Um JOIN por igualdade
-- perderia dias se a série da Selic tivesse buracos.
select
    d.data,
    date_trunc('month', d.data) as mes,
    d.venda                     as dolar_venda,
    d.compra                    as dolar_compra,
    s.meta                      as selic_meta
from {{ ref('stg_dolar') }} as d
    asof join {{ ref('stg_selic') }} as s
        match_condition (d.data >= s.data)
