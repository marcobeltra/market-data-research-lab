# Market Data Research Lab

**Multi-asset data engineering · Financial engineering · Quantitative research**

A research platform connecting the market data lifecycle to portfolio simulation, derivatives analytics and statistical validation. The lab combines a modular Python package, persistent analytical storage and five reproducible research studies, using independently constructed synthetic market observations throughout.

**Version 1.0 — private release candidate.** See [validation and release status](docs/release_status.md) for verified environments and remaining release checks.

## Platform architecture

```mermaid
flowchart TD
    A["Synthetic market sources<br/>Equity · Options · FX · Rates · Macro"] --> B["Ingestion & raw archive<br/>Versioned contracts · Content hashes"]
    B --> C["Normalisation & quality gate<br/>Quarantine · Deduplication · Lineage"]
    C --> D["Persistent data layer<br/>Parquet · DuckDB · SQLite reference"]
    D --> E["Point-in-time research interface<br/>As-of queries · Revision history"]
    E --> F["Derivatives analytics<br/>Pricing · Greeks · IV surfaces"]
    E --> G["Portfolio simulation<br/>Orders · Execution · Ledgers"]
    F --> H["Research & risk analytics<br/>Attribution · Stress · Statistical inference"]
    G --> H
    H --> I["Five research notebooks"]
```

The data layer, pricing models and portfolio simulation are separated from the experiments. Notebooks consume reusable components rather than embed copies of the engine. A reference single-currency engine and an extended long-only multi-currency ledger share financial and data components but remain distinct implementations.

| Engineering layer | Capabilities |
|---|---|
| Data infrastructure | Versioned schemas, incremental ingestion, immutable raw batches, Parquet, DuckDB, revision-aware SQL, integrity checks and recovery |
| Financial engine | Event-driven execution, spreads and fees, cash and positions, collateral, expiry and settlement; separate multi-currency ledger with FX, dividends and splits |
| Derivatives analytics | European option pricing, Greeks, IV inversion, forward estimation, weighted total-variance surfaces and arbitrage diagnostics |
| Portfolio research | Dynamic liquidity allocation, exposure and timing attribution, delta-replication benchmarks and full-revaluation stress |
| Validation | Numerical oracles, accounting reconciliation, fault injection, temporal counterexamples, mutation tests, PSR/DSR and stationary bootstrap |

## Research notebooks

Recommended reading order follows the research pipeline; original notebook identifiers are retained for reproducibility.

| Study | Research question | Notebook |
|---|---|---|
| Data engineering | Can stored observations reproduce the engine exactly without using future revisions? | [Market data infrastructure](notebooks/04_market_data_engineering.ipynb) |
| Backtesting | How do execution, costs, settlement and multi-currency accounting translate into wealth? | [Event-driven portfolio backtesting](notebooks/01_backtesting_engine.ipynb) |
| Volatility analytics | Can noisy option chains reconstruct a known surface and interpolate an unseen maturity? | [Implied volatility surface](notebooks/05_volatility_surface.ipynb) |
| Model risk | Can statistically convincing performance arise from strategies with no predictive skill? | [Quantitative validation](notebooks/02_quantitative_validation.ipynb) |
| Portfolio research | How do convexity, volatility premia and dynamic reserve allocation affect portfolio outcomes? | [LEAPS & liquidity allocation](notebooks/03_leaps_and_liquidity.ipynb) |

## Selected research results

### Data quality and reproducibility

686 raw observations reconcile to 683 accepted revisions, two quarantines and one duplicate. The point-in-time adapter preserves original observations and publication times. In the reference backend, 756 dated NAV comparisons reproduce the direct-generator backtests exactly; 2,620 further NAV comparisons establish stored-data parity for the dynamic policies.

![Point-in-time data vintages](figures/22_data_vintages.png)

### Derivatives analytics

From 136 synthetic call/put quotes, the surface recovers 68 identifiable OTM implied volatilities. The calibration-grid RMSE is 1.81 volatility basis points; withholding an entire maturity increases it to 43.80 bp. Finite-grid diagnostics are not a guarantee of global arbitrage freedom.

![Interpolated implied volatility surface](figures/27_iv_surface.png)

### Portfolio allocation and path risk

A funded dynamic reserve policy is compared with equity, passive call-plus-cash and static/dynamic stock delta benchmarks. In the recovery path, reserve deployment adds 1,337.42 currency units versus passive reserve; in the persistent decline, it subtracts 1,192.30. These are scenario-dependent synthetic outcomes, not empirical alpha.

![Dynamic reserve allocation](figures/29_dynamic_reserve_path.png)

### Statistical validation

Selecting the best of 32 zero-mean strategies produces apparently strong in-sample Sharpe ratios. In the synthetic null experiment, 81.6% of selected strategies exceed PSR 0.95 in-sample versus 6.5% on fresh observations. A larger IID null calibration yields 5.10%. Trial dependence, temporal leakage counterexamples and serial correlation are treated explicitly.

![Selection bias under a known null](figures/09_selection_bias.png)

## Software structure

| Path | Responsibility |
|---|---|
| [`src/options_lab/data/`](src/options_lab/data/) | Data contracts, ingestion, persistence, quality and point-in-time access |
| [`src/options_lab/portfolio/`](src/options_lab/portfolio/) | Multi-currency ledger, corporate actions and portfolio models |
| [`src/options_lab/`](src/options_lab/) | Pricing, event engine, volatility surface, risk and research analytics |
| [`tests/`](tests/) | Unit, integration, regression and numerical tests |
| [`scripts/`](scripts/) | Reproduction, integrity checks and audits |
| [`notebooks/`](notebooks/) | Executed research studies |
| [`docs/`](docs/) | Architecture, methodology, evidence and reproducibility |

## Validation and reproduction

| Evidence | Scope |
|---|---|
| 262 tests passed; 11 skipped | Local a5 reference environment, before the editorial version update |
| 267/267 tests; native aggregate replay | Earlier a3 on Linux CPython 3.12 and 3.13 with DuckDB |
| 23/23 targeted mutations detected | a5 focused remediation suite |
| 20,960 dated NAV comparisons | Dynamic policy cash-flow oracle; max absolute difference 1.82e-12 |

The five notebooks contain saved outputs for immediate inspection. For execution, consult [reproducibility and dependency status](docs/reproducibility.md) before installing. Four proposed native dependency locks require platform-specific installation and advisory checks. With a trusted, verified environment in a disposable working copy:

```bash
python scripts/verify_snapshot.py
python scripts/reproduce.py --backend duckdb
```

The runner regenerates notebook and figure outputs; use `--source-only` with the integrity checker afterward. See [validation evidence](docs/validation.md), [data architecture](docs/data_architecture.md), [financial architecture](docs/advanced_financial_architecture.md), [research architecture](docs/dynamic_research_architecture.md) and [methodology](docs/methodology.md).

## Scope and limitations

This standalone lab uses synthetic data and illustrative strategies, not the private Market Data platform, its source code or empirical findings. European pricing, daily execution and bounded corporate-action support are modelling choices. The two portfolio engines are distinct; the dynamic allocation study uses the single-currency engine. No live-trading readiness, empirical investment performance or general arbitrage-free guarantee is claimed.

The release candidate remains private pending rights, security and dependency clearance. No public project license has been selected; third-party dependencies retain their respective licenses.
