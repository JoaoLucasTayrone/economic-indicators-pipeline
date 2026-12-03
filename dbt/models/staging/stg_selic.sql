-- Selic meta (SGS 432): uma linha por dia corrido, em % ao ano.
select
    try_to_date(data, 'DD/MM/YYYY') as data,
    try_to_decimal(valor, 6, 2)     as meta,
    _carregado_em
from {{ source('raw', 'sgs_series') }}
where codigo_serie = '432'
