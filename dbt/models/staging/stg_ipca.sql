-- IPCA (SGS 433): variação mensal em %. MES é sempre o 1º dia do mês.
-- O SGS já manda dia 01, mas a regra é garantida aqui em vez de confiar na API.
select
    date_trunc('month', try_to_date(data, 'DD/MM/YYYY')) as mes,
    try_to_decimal(valor, 6, 2)                          as variacao,
    _carregado_em
from {{ source('raw', 'sgs_series') }}
where codigo_serie = '433'
