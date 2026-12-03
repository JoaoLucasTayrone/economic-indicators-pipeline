-- O ASOF JOIN não pode perder nem duplicar dias: DIARIO tem que ter
-- exatamente as linhas do stg_dolar. O teste falha se retornar alguma linha.
select *
from (
    select
        (select count(*) from {{ ref('diario') }})    as linhas_diario,
        (select count(*) from {{ ref('stg_dolar') }}) as linhas_dolar
)
where linhas_diario <> linhas_dolar
