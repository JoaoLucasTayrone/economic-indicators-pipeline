"""Gerador do ERP (determinismo e regras de negócio) e preparo para o RAW, sem banco."""

import random
from datetime import datetime, timezone
from decimal import Decimal

import pandas as pd

from src import gerar_erp, ingerir_erp


def _historico():
    return gerar_erp.gerar_historico(random.Random(gerar_erp.SEMENTE))


def test_mesma_semente_gera_os_mesmos_dados():
    assert _historico() == _historico()


def test_volumes_esperados():
    dados = _historico()
    assert {t: len(v) for t, v in dados.items()} == {
        "fornecedores": 15, "clientes": 60, "pedidos_importacao": 600, "contratos": 80, "emprestimos": 6,
    }


def test_pedidos_respeitam_as_regras():
    for _, data_pedido, data_pagamento, valor_usd, status in _historico()["pedidos_importacao"]:
        assert valor_usd > 0
        assert data_pedido.weekday() < 5
        if status == "pago":
            assert data_pedido < data_pagamento <= gerar_erp.HISTORICO_ATE
        else:
            assert data_pagamento is None


def test_contratos_encerrados_tem_fim_e_ativos_nao():
    for _, inicio, fim, valor, status in _historico()["contratos"]:
        assert valor > 0
        assert (fim is None) == (status == "ativo")
        if fim is not None:
            assert fim > inicio


def test_preparar_converte_horario_para_utc_sem_fuso_e_decimal_para_texto():
    df = pd.DataFrame({
        "PEDIDO_ID": [1],
        "VALOR_USD": [Decimal("1234.50")],
        "CRIADO_EM": [datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc)],
        "ATUALIZADO_EM": [datetime(2026, 1, 2, 12, 30, tzinfo=timezone.utc)],
    })
    carregado = datetime(2026, 1, 3)
    saida = ingerir_erp.preparar(df, carregado)
    assert saida.loc[0, "VALOR_USD"] == "1234.50"  # centavos preservados, sem float
    assert saida.loc[0, "ATUALIZADO_EM"] == pd.Timestamp("2026-01-02 12:30:00")
    assert saida["ATUALIZADO_EM"].dt.tz is None
    assert saida.loc[0, "_CARREGADO_EM"] == carregado
