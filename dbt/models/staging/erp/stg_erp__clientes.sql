with atual as ({{ versao_atual('clientes', 'cliente_id') }})

select cliente_id, nome, segmento, uf
from atual
