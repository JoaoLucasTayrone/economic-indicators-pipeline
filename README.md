# Economic Indicators Pipeline

A Python ETL pipeline that extracts the **USD/BRL exchange rate**, the **Selic target rate** and **IPCA inflation** from the Central Bank of Brazil's public APIs, produces clean, deterministic CSV files and loads them into **Snowflake**. Inside Snowflake, the series are combined into analysis-ready tables that answer questions like:

> *"What was the Selic rate in effect on each trading day, and how did the dollar and inflation move that month?"*

---

## Tech stack

| Layer | Tools |
|---|---|
| Language | Python 3.11+ |
| Extraction | `requests` |
| Transformation | `pandas` |
| Load | `snowflake-connector-python` (`write_pandas`) |
| Warehouse modeling | Snowflake SQL (`ASOF JOIN`) |
| Tests | `pytest` |

---

## Architecture

```
 ┌──────────────┐    ┌───────────────────┐    ┌──────────────────────┐    ┌──────────────────────┐
 │   BCB APIs   │──▶ │  src/extrair.py   │──▶ │ src/transformar.py   │──▶ │  data/*.csv          │
 │ (PTAX + SGS) │    │ 1-year windows,   │    │ typing, validation,  │    │ dolar / selic / ipca │
 └──────────────┘    │ timeout + retry   │    │ dedup, sorting       │    └──────────┬───────────┘
                     └───────────────────┘    └──────────────────────┘               │
                                                                                     ▼
                     ┌───────────────────────────────────────────────┐    ┌──────────────────────┐
                     │ Snowflake: sql/03_transformacao.sql           │◀── │  src/carregar.py     │
                     │ DIARIO (ASOF JOIN dollar × Selic) and MENSAL  │    │  write_pandas        │
                     └───────────────────────────────────────────────┘    └──────────────────────┘
```

`src/main.py` orchestrates extract and transform; loading is a separate, optional step so the CSVs can be produced and inspected without warehouse credentials.

### Project layout

```
src/
  extrair.py         Extract: HTTP calls, date windows, retry with backoff
  transformar.py     Transform: pure functions (records -> DataFrame) + CSV writer
  main.py            CLI entry point and run summary
  carregar.py        Load: CSVs -> Snowflake tables
sql/
  01_setup.sql       Warehouse, database and schema
  02_tabelas.sql     Raw tables (DOLAR, SELIC, IPCA)
  03_transformacao.sql  DIARIO and MENSAL
  04_validacao.sql   Row counts, date ranges, null checks
tests/               pytest suite (transformations, windowing, retry)
```

---

## Data sources

| Series | API | Identifier | Frequency | Unit |
|---|---|---|---|---|
| USD/BRL (buy and sell) | PTAX (Olinda, OData) | `CotacaoDolarPeriodo` | Business days | BRL |
| Selic target rate (set by Copom) | SGS | code `432` | Daily (calendar days) | % per year |
| IPCA (monthly change) | SGS | code `433` | Monthly | % per month |

*Selic is Brazil's benchmark interest rate, set by the Monetary Policy Committee (Copom). IPCA is Brazil's official consumer price index.*

### API behavior

The pipeline is built around the actual response contracts of both APIs:

**PTAX**
- Request dates use `MM-DD-YYYY` **wrapped in single quotes** (`@dataInicial='01-31-2020'`), because that is how OData represents a string literal.
- The response is an object; records live in `value`, with numeric `cotacaoCompra` / `cotacaoVenda` and a `dataHoraCotacao` timestamp whose fractional-second precision varies (`.762` vs `.538969`).
- A day can carry more than one quote (e.g. 2025-04-23 has two records milliseconds apart).

**SGS**
- Values are strings (`{"data": "01/10/2026", "valor": "0.14"}`), with dates in `dd/mm/yyyy`.
- Series 432 has one row per calendar day, weekends included.
- Daily series reject windows longer than 10 years per request.
- A period with no data returns **HTTP 404** with `Value(s) not found`. This is an empty result, not a failure.
- IPCA is released around the 10th of the following month, so the latest month is always one or two months behind.

---

## Engineering decisions

**Separate E, T and L.** `extrair.py` only does network I/O and returns raw records; `transformar.py` holds pure functions with no network or disk access, which makes them trivially testable; `main.py` wires them together. Swapping the source or the destination does not touch the cleaning logic.

**1-year request windows.** Every series is fetched in non-overlapping one-year windows (`janelas_anuais`). SGS enforces a 10-year cap on daily series, and PTAX has no documented limit, so a single uniform window size keeps every request small, bounded and well below any limit. Windows starting on Feb 29 roll over to Mar 1.

**Timeout and retry with exponential backoff.** Every request has a 30s timeout. Connection errors, timeouts, HTTP 429 and 5xx are retried up to 3 times, waiting 1s, 2s and 4s (4 attempts in total). Other 4xx responses fail immediately, since repeating a malformed request cannot succeed. The SGS "no data" 404 is mapped to an empty list and never retried.

**Validate, discard and report — never crash on a bad row.** Dates and numbers are parsed with `errors="coerce"`; rows that fail are dropped and counted by reason, and the run summary reports them. A single malformed record does not abort a seven-year extraction.

**Deterministic deduplication.** For the dollar, records are sorted by full timestamp and the last quote of each day is kept, so the result does not depend on the order the API returns. SGS series drop repeated dates the same way.

**Idempotent output.** Two runs over the same period produce byte-identical files: fixed decimal places (`4.50`, not `4.5`), `\n` line endings on every OS, UTF-8, sorted rows, no index column. This makes `diff`/hash checks meaningful and keeps reloads predictable. (With the default `--ate`, "yesterday" moves forward each day, so runs on different days naturally cover different periods.)

**Exact decimals in Snowflake.** Values are stored as `NUMBER(p, s)` rather than `FLOAT`, matching the precision the source publishes (4 places for PTAX, 2 for Selic and IPCA) without binary rounding artifacts.

**Idempotent load.** `write_pandas(..., overwrite=True, auto_create_table=False)` truncates and reloads each table, so re-running the load never duplicates rows and preserves the column types defined in `02_tabelas.sql`. The SQL scripts use `IF NOT EXISTS` / `CREATE OR REPLACE` and are safe to re-run.

**Selic in effect via `ASOF JOIN`.** `DIARIO` pairs each trading day with the most recent Selic row whose date is `<=` that day. Unlike an equality join, this stays correct even if the Selic series has gaps, and it expresses "last known value" directly instead of a correlated subquery or window-function workaround.

**Credentials never in code.** `carregar.py` reads account and user from environment variables (loaded from `.env`, which is git-ignored) and authenticates with `authenticator='externalbrowser'`, so no password is stored anywhere.

---

## Getting started

```bash
git clone <repository-url>
cd Pipeline_indicadores_economicos
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
```

### 1. Extract and transform

```bash
python -m src.main --desde 2020-01-01
```

Options: `--ate AAAA-MM-DD` (default: yesterday) and `--saida <dir>` (default: `data/`).

Output:

| File | Columns | Notes |
|---|---|---|
| `data/dolar.csv` | `DATA, COMPRA, VENDA` | one row per business day, 4 decimals |
| `data/selic.csv` | `DATA, META` | one row per calendar day, 2 decimals |
| `data/ipca.csv` | `MES, VARIACAO` | `MES` is the first day of the month |

The run ends with a summary of rows per file, period covered and rows discarded by reason:

```
===== Resumo =====
dolar.csv   1733 linhas | 2020-01-02 a 2026-11-27 | 1734 recebidas da API
               1 descartadas: mais de uma cotação no dia (mantida a última)
selic.csv   2525 linhas | 2020-01-01 a 2026-11-29 | 2525 recebidas da API
ipca.csv      82 linhas | 2020-01-01 a 2026-10-01 | 82 recebidas da API
```

### 2. Load into Snowflake

1. Run `sql/01_setup.sql` and `sql/02_tabelas.sql` in a Snowflake worksheet.
2. Copy `.env.example` to `.env` and fill in `SNOWFLAKE_ACCOUNT` and `SNOWFLAKE_USER`.
3. Load the CSVs (a browser window opens for login):
   ```bash
   python -m src.carregar
   ```
4. Run `sql/03_transformacao.sql` to build `DIARIO` and `MENSAL`.
5. Run `sql/04_validacao.sql`: row counts and date ranges per table, and `RESULTADO = OK` for the Selic null check.

### Tests

```bash
python -m pytest
```

Covers parsing, invalid-row handling, same-day deduplication, IPCA month normalization, deterministic CSV output, date windowing (including leap days) and retry/backoff behavior with a fake HTTP session.

---

## Roadmap

- [x] Extraction with 1-year windows, timeout and retry with exponential backoff
- [x] Transformation with validation, deduplication and a discard report
- [x] Deterministic CSV output
- [x] Snowflake setup, raw tables, `DIARIO` (`ASOF JOIN`) and `MENSAL`
- [x] Idempotent load with `write_pandas`
- [x] `pytest` suite
- [ ] Incremental load: fetch only dates after the latest one stored
- [ ] Monthly average dollar rate in `MENSAL`
- [ ] Parallel extraction with `ThreadPoolExecutor`
- [ ] Scheduled runs (Snowflake task or CI)
