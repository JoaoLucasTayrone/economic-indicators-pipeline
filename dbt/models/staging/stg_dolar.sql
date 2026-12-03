-- Uma linha por dia útil: a última cotação PTAX publicada no dia.
-- TRY_TO_* devolve NULL em vez de quebrar; os testes not_null do _staging.yml
-- transformam esse NULL em falha visível (dado ruim não passa calado).
with convertido as (
    select
        try_to_timestamp_ntz(data_hora_cotacao) as data_hora_cotacao,
        -- NUMBER(10,4), não FLOAT: o PTAX publica 4 casas e FLOAT guarda aproximações.
        try_to_decimal(cotacao_compra, 10, 4)   as compra,
        try_to_decimal(cotacao_venda, 10, 4)    as venda,
        _carregado_em
    from {{ source('raw', 'ptax_cotacoes') }}
)

select
    data_hora_cotacao::date as data,
    compra,
    venda,
    data_hora_cotacao,
    _carregado_em
from convertido
-- Dias com mais de uma cotação (ex.: 2025-04-23): fica a mais recente.
-- Ordenar pelo horário deixa o resultado independente da ordem da API.
qualify row_number() over (partition by data_hora_cotacao::date order by data_hora_cotacao desc) = 1
