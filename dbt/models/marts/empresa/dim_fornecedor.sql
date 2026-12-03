select fornecedor_id, nome as fornecedor, pais, categoria
from {{ ref('stg_erp__fornecedores') }}
