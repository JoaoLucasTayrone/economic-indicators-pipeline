-- Um pedido de importação por linha, convertido para reais em duas datas:
-- no pedido (o custo que a empresa esperava) e no pagamento (o que pagou).
-- A diferença é a variação cambial: positiva = o dólar subiu e o pedido
-- ficou mais caro (perda); negativa = ganho.
-- ASOF JOIN: PTAX do dia ou, em fim de semana/feriado, a do último dia útil antes.
with pedidos as (
    select * from {{ ref('stg_erp__pedidos_importacao') }}
),

ptax as (
    select data, venda from {{ ref('stg_dolar') }}
),

com_ptax_pedido as (
    select p.*, x.venda as ptax_pedido
    from pedidos as p
        asof join ptax as x
            match_condition (p.data_pedido >= x.data)
),

com_ptax_pagamento as (
    -- ASOF JOIN preserva todas as linhas da esquerda: pedido sem pagamento
    -- (aberto ou cancelado) fica com ptax_pagamento nulo.
    select p.*, x.venda as ptax_pagamento
    from com_ptax_pedido as p
        asof join ptax as x
            match_condition (p.data_pagamento >= x.data)
)

select
    pedido_id,
    fornecedor_id,
    data_pedido,
    data_pagamento,
    status,
    valor_usd,
    ptax_pedido,
    ptax_pagamento,
    round(valor_usd * ptax_pedido, 2)                            as valor_brl_pedido,
    round(valor_usd * ptax_pagamento, 2)                         as valor_brl_pago,
    round(valor_usd * (ptax_pagamento - ptax_pedido), 2)         as variacao_cambial_brl
from com_ptax_pagamento
