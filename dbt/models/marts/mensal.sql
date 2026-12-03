-- MENSAL: um mês por linha com a variação do IPCA.
select
    mes,
    variacao as ipca_variacao
from {{ ref('stg_ipca') }}
