"""Gera os dados SINTÉTICOS do ERP da "Atlântica Importadora" (empresa fictícia).

Simula o sistema transacional de uma importadora: compra equipamentos em
dólar, vende contratos reajustados pelo IPCA e tem empréstimos atrelados à
Selic. Nenhum dado aqui é real; nomes de empresas e pessoas são inventados.

- Semente fixa: rodar de novo gera exatamente os mesmos dados. Os valores de
  teste do agente dependem disso.
- Histórico fixo até HISTORICO_ATE: os dados não mudam conforme o dia em que
  o gerador roda.

Uso:
  python -m src.gerar_erp            recria o histórico (apaga e insere de novo)
  python -m src.gerar_erp --simular  um "dia de operação": novos pedidos,
                                     pagamentos e um contrato encerrado, para
                                     demonstrar a extração incremental
"""

import argparse
import logging
import random
from datetime import date, timedelta

from src.erp_db import conectar_erp

log = logging.getLogger("gerar_erp")

SEMENTE = 42
HISTORICO_DESDE = date(2020, 1, 2)
HISTORICO_ATE = date(2026, 11, 30)

# Nomes inventados (combinações sem relação com empresas reais).
PREFIXOS_FORNECEDOR = [
    "Nortavik", "Kaltrion", "Veltrana", "Orbixen", "Strandvik", "Heliqor", "Marlowen",
    "Quantrel", "Brixenta", "Tavorin", "Lundqvar", "Corvexa", "Zentrova", "Axelune", "Pyralis",
]
PAISES = {
    "Estados Unidos": "Industries Inc.",
    "China": "Manufacturing Co.",
    "Alemanha": "Maschinen GmbH",
    "Japão": "Seiki K.K.",
    "Coreia do Sul": "Precision Co.",
    "Itália": "Meccanica S.p.A.",
}
CATEGORIAS = ["Maquinário industrial", "Componentes eletrônicos", "Ferramentas",
              "Instrumentos de medição", "Peças de reposição"]

LUGARES = ["Rio Claro", "Serra Alta", "Vale Verde", "Monte Azul", "Bela Vista", "Campo Novo",
           "Porto Sul", "Lagoa Seca", "Pedra Branca", "Boa Esperança", "Três Rios", "Alto Paraíso"]
SEGMENTOS = ["Metalúrgica", "Alimentos", "Construção", "Têxtil", "Logística", "Agroindústria"]
UFS = ["SP"] * 6 + ["MG"] * 3 + ["PR"] * 2 + ["RS"] * 2 + ["SC", "RJ", "RJ", "GO", "BA", "PE"]
BANCOS = ["Banco Meridional", "Banco Atlas Sul", "Banco Horizonte", "Cooperativa Planalto"]


def _dia_util(rng: random.Random, inicio: date, fim: date) -> date:
    """Data aleatória de segunda a sexta entre inicio e fim."""
    while True:
        d = inicio + timedelta(days=rng.randrange((fim - inicio).days + 1))
        if d.weekday() < 5:
            return d


def _somar_meses(d: date, meses: int) -> date:
    ano, mes = divmod(d.month - 1 + meses, 12)
    return date(d.year + ano, mes + 1, min(d.day, 28))


def gerar_historico(rng: random.Random) -> dict[str, list[tuple]]:
    """Monta todas as linhas em memória (função pura: fácil de testar)."""
    fornecedores = []
    for nome in PREFIXOS_FORNECEDOR:
        pais = rng.choice(list(PAISES))
        fornecedores.append((f"{nome} {PAISES[pais]}", pais, rng.choice(CATEGORIAS)))

    clientes = []
    for lugar in LUGARES:
        for segmento in rng.sample(SEGMENTOS, 5):
            clientes.append((f"{segmento} {lugar} Ltda.", segmento, rng.choice(UFS)))

    pedidos = []
    for _ in range(600):
        data_pedido = _dia_util(rng, HISTORICO_DESDE, HISTORICO_ATE)
        # Valores com cauda longa: muitos pedidos médios, poucos muito grandes.
        valor_usd = round(rng.lognormvariate(10.1, 0.8), 2)
        pagamento = data_pedido + timedelta(days=rng.randint(30, 90))
        if rng.random() < 0.05:
            status, data_pagamento = "cancelado", None
        elif pagamento <= HISTORICO_ATE:
            status, data_pagamento = "pago", pagamento
        else:
            status, data_pagamento = "aberto", None
        pedidos.append((rng.randint(1, len(fornecedores)), data_pedido, data_pagamento, valor_usd, status))

    contratos = []
    for _ in range(80):
        # A partir de fev/2020: o 1º reajuste usa o IPCA de 12 meses até 2 meses
        # antes do aniversário, e a série extraída começa em jan/2020.
        inicio = _dia_util(rng, date(2020, 2, 1), HISTORICO_ATE - timedelta(days=60))
        valor = round(rng.lognormvariate(9.8, 0.6), 2)
        sorteio = rng.random()
        if sorteio < 0.03:
            status, fim = "cancelado", _somar_meses(inicio, rng.randint(1, 3))
        elif sorteio < 0.28:
            fim = _somar_meses(inicio, rng.choice([12, 24, 36]))
            status, fim = ("encerrado", fim) if fim <= HISTORICO_ATE else ("ativo", None)
        else:
            status, fim = "ativo", None
        contratos.append((rng.randint(1, len(clientes)), inicio, fim, valor, status))

    emprestimos = []
    for _ in range(6):
        emprestimos.append((
            rng.choice(BANCOS),
            float(rng.randrange(500_000, 5_000_001, 50_000)),
            _dia_util(rng, HISTORICO_DESDE, date(2025, 12, 31)),
            rng.choice([24, 36, 48, 60]),
            round(rng.uniform(1.5, 4.5), 2),
        ))

    return {
        "fornecedores": fornecedores,
        "clientes": clientes,
        "pedidos_importacao": pedidos,
        "contratos": contratos,
        "emprestimos": emprestimos,
    }


INSERTS = {
    "fornecedores": "INSERT INTO erp.fornecedores (nome, pais, categoria) VALUES (%s, %s, %s)",
    "clientes": "INSERT INTO erp.clientes (nome, segmento, uf) VALUES (%s, %s, %s)",
    "pedidos_importacao": "INSERT INTO erp.pedidos_importacao "
                          "(fornecedor_id, data_pedido, data_pagamento, valor_usd, status) VALUES (%s, %s, %s, %s, %s)",
    "contratos": "INSERT INTO erp.contratos "
                 "(cliente_id, data_inicio, data_fim, valor_mensal_base, status) VALUES (%s, %s, %s, %s, %s)",
    "emprestimos": "INSERT INTO erp.emprestimos "
                   "(banco, principal_brl, data_inicio, prazo_meses, spread_aa) VALUES (%s, %s, %s, %s, %s)",
}


def recriar(conn) -> None:
    dados = gerar_historico(random.Random(SEMENTE))
    with conn.transaction(), conn.cursor() as cur:
        # RESTART IDENTITY: os ids voltam a começar em 1, então se repetem a cada recriação.
        cur.execute("TRUNCATE erp.pedidos_importacao, erp.contratos, erp.emprestimos, "
                    "erp.fornecedores, erp.clientes RESTART IDENTITY")
        for tabela, linhas in dados.items():
            cur.executemany(INSERTS[tabela], linhas)
            log.info("erp.%s: %d linhas", tabela, len(linhas))


def simular_dia(conn) -> None:
    """Movimento de um dia: o que a extração incremental precisa capturar."""
    rng = random.Random()  # sem semente: cada simulação é um dia diferente
    hoje = date.today()
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM erp.fornecedores")
        n_fornecedores = cur.fetchone()[0]
        novos = [(rng.randint(1, n_fornecedores), hoje, None, round(rng.lognormvariate(10.1, 0.8), 2), "aberto")
                 for _ in range(rng.randint(1, 4))]
        cur.executemany(INSERTS["pedidos_importacao"], novos)
        # Pedidos em aberto há mais de 30 dias são pagos hoje (UPDATE -> atualizado_em muda).
        cur.execute("""UPDATE erp.pedidos_importacao SET status = 'pago', data_pagamento = %s
                       WHERE status = 'aberto' AND data_pedido <= %s""", (hoje, hoje - timedelta(days=30)))
        pagos = cur.rowcount
        cur.execute("""UPDATE erp.contratos SET status = 'encerrado', data_fim = %s
                       WHERE contrato_id = (SELECT contrato_id FROM erp.contratos
                                            WHERE status = 'ativo' ORDER BY random() LIMIT 1)""", (hoje,))
        encerrados = cur.rowcount
    log.info("Simulação de %s: %d pedidos novos, %d pagos, %d contrato encerrado", hoje, len(novos), pagos, encerrados)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    p = argparse.ArgumentParser(description="Dados sintéticos do ERP fictício.")
    p.add_argument("--simular", action="store_true", help="simula um dia de operação em vez de recriar o histórico")
    args = p.parse_args()
    with conectar_erp() as conn:
        simular_dia(conn) if args.simular else recriar(conn)


if __name__ == "__main__":
    main()
