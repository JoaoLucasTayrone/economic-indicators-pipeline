with atual as ({{ versao_atual('fornecedores', 'fornecedor_id') }})

select fornecedor_id, nome, pais, categoria
from atual
