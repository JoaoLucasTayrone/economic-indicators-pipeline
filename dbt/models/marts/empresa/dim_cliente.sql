select cliente_id, nome as cliente, segmento, uf
from {{ ref('stg_erp__clientes') }}
