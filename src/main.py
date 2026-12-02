"""Orquestra o pipeline: extrai, transforma e grava os CSVs em data/.

Uso: python -m src.main --desde 2020-01-01
"""

import argparse
import logging
from datetime import date, timedelta
from pathlib import Path

from src import extrair, transformar

log = logging.getLogger("pipeline")

PASTA_SAIDA = Path("data")


def _args() -> argparse.Namespace:
    ontem = date.today() - timedelta(days=1)
    p = argparse.ArgumentParser(description="Extrai dólar, Selic e IPCA do Banco Central.")
    p.add_argument("--desde", type=date.fromisoformat, required=True, help="data inicial AAAA-MM-DD")
    # Padrão é ontem: o dia de hoje ainda pode não ter cotação publicada.
    p.add_argument("--ate", type=date.fromisoformat, default=ontem, help="data final (padrão: ontem)")
    p.add_argument("--saida", type=Path, default=PASTA_SAIDA, help="pasta dos CSVs")
    return p.parse_args()


def _checar_dolar(df) -> None:
    """Checagem de sanidade: avisa (não falha) se algo parecer fora do normal."""
    fora = df[(df["VENDA"] < 3) | (df["VENDA"] > 8)]
    if not fora.empty:
        log.warning("%d cotações de venda fora da faixa R$ 3–8", len(fora))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    args = _args()
    if args.desde > args.ate:
        raise SystemExit(f"--desde ({args.desde}) é depois de --ate ({args.ate})")
    log.info("Período: %s a %s", args.desde, args.ate)

    # (arquivo, casas decimais, função de extração, função de transformação)
    etapas = [
        ("dolar.csv", 4, lambda: extrair.extrair_dolar(args.desde, args.ate), transformar.transformar_dolar),
        ("selic.csv", 2, lambda: extrair.extrair_sgs(extrair.SERIE_SELIC_META, args.desde, args.ate), transformar.transformar_selic),
        ("ipca.csv", 2, lambda: extrair.extrair_sgs(extrair.SERIE_IPCA, args.desde, args.ate), transformar.transformar_ipca),
    ]

    resumo = []
    for arquivo, casas, extrai, transforma in etapas:
        brutos = extrai()
        df, descartes = transforma(brutos)
        if arquivo == "dolar.csv":
            _checar_dolar(df)
        transformar.salvar_csv(df, args.saida / arquivo, casas)
        resumo.append((arquivo, len(brutos), df, descartes))

    log.info("===== Resumo =====")
    for arquivo, n_brutos, df, descartes in resumo:
        coluna_data = df.columns[0]
        periodo = f"{df[coluna_data].min():%Y-%m-%d} a {df[coluna_data].max():%Y-%m-%d}" if len(df) else "vazio"
        log.info("%-10s %5d linhas | %s | %d recebidas da API", arquivo, len(df), periodo, n_brutos)
        for motivo, qtd in descartes.items():
            log.info("%-10s %5d descartadas: %s", "", qtd, motivo)
        if not descartes:
            log.info("%-10s %5d descartadas", "", 0)


if __name__ == "__main__":
    main()
