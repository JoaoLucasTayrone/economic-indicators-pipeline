with atual as ({{ versao_atual('pedidos_importacao', 'pedido_id') }})

select pedido_id, fornecedor_id, data_pedido, data_pagamento, valor_usd, status
from atual
