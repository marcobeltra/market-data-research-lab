# Market Data Research Lab

**Multi-asset data engineering · Financial engineering · Quantitative research**

Market Data is a personal research platform connecting the market data lifecycle to portfolio simulation, derivatives analytics and statistical validation. This repository is its standalone research companion: a modular Python package, persistent analytical storage and five reproducible research studies built entirely on synthetic observations.

**Version 1.0 — private release candidate.** See [validation and release status](docs/release_status.md) for verified environments and remaining release checks.

[Architecture](#platform-architecture) · [Market coverage](#market-and-asset-class-coverage) · [Research notebooks](#research-notebooks) · [Research results](#selected-research-results) · [Software structure](#software-structure) · [Validation](#validation-and-reproduction)

## Platform architecture

![Platform architecture: synthetic sources, ingestion, quality gate, persistent storage, point-in-time interface, derivatives analytics, portfolio simulation and research notebooks](docs/assets/platform-architecture.png)

[View the vector diagram](docs/assets/platform-architecture.svg) · [Data architecture](docs/data_architecture.md) · [Financial architecture](docs/advanced_financial_architecture.md)

The diagram shows the architecture of the executable **Research Lab**. It follows the broader Market Data project's separation of data acquisition, persistent storage, financial modelling and research, without exposing its operational implementation or licensed data.

## Market Data at a glance

| 400M+ | ~1,500 | 30+ | 36 | ~30 years |
| :---: | :---: | :---: | :---: | :---: |
| Analytical rows | Instruments and market references | External data sources | Currencies covered | Archived US options and volatility history |

*Scale of the original private platform, December 2026 inventory; not the synthetic dataset in this repository. The archive includes licensed historical data accessed through tables and views. The instrument universe includes experimental historical acquisitions, not only regularly refreshed instruments. The options archive spans 1996–2025; subsequent collection has a coverage gap. Figures are provisional for public use, subject to data-rights clearance.*

## Market and asset class coverage

The original platform integrates eight broad market-data domains, supported by macroeconomic, fundamental and reference datasets. Coverage includes directly observed instruments and indirect exposures through indices and ETFs; it does not imply that every instrument is tradable in the backtesting engine.

| Market domain | Coverage of the original platform |
|---|---|
| **Equities, indices & ETFs** | US equities and international listings, European home-market equities, global equity indices across the Americas, Europe and Asia, sector and thematic ETFs, including AI, robotics, semiconductors and infrastructure; price and total-return series. |
| **Options** | Equity, ETF and index options; American and European exercise conventions; standard, weekly and long-dated options (LEAPS); option chains, standardised options, forwards, bid/ask, volume and open interest; selected options on bond and currency futures. |
| **Volatility** | Implied-volatility smiles and surfaces, skew and term structure; realised volatility, volatility indices, volatility futures and risk premia. |
| **Futures** | Equity indices, government bonds, short-term interest rates, currencies, energy, metals, agricultural products and volatility; continuous and individual contract series, roll-adjusted returns, term structures and carry. |
| **Interest rates & yield curves** | Nominal, real, zero-coupon, par and forward curves across major economies; overnight and interbank rates, OIS and swaps, inflation breakevens, term premia and sovereign spreads. |
| **Fixed income & money markets** | Developed- and emerging-market sovereign bonds, supranational and agency debt; Treasury and short-rate instruments, credit spreads and bond/credit ETF exposures. |
| **Foreign exchange** | Spot exchange rates, official fixings, currency futures and options on currency futures, implied volatility and FX carry. |
| **Commodities** | Energy, precious and industrial metals, agricultural and livestock markets; futures, physical reference prices, inventories, institutional monthly series and commodity ETFs. |

**Complementary datasets:** macroeconomic and monetary indicators, inflation, employment, financial conditions, central-bank liquidity, historical data vintages, futures positioning, systematic risk factors, quarterly fundamentals, earnings announcements, dividends and corporate actions. The separate thesis research archive is not included in the platform-scale figures above.

The downloadable Research Lab implements a smaller synthetic universe of equities, European options, FX, rates, implied volatility and macro observations. The wider catalogue above describes the original project, not additional datasets included in this repository.

## Engineering and research capabilities

The three layers in the architecture organise the software and the research workflow. The table distinguishes the broader private platform from the directly inspectable implementation in this repository.

| Architecture layer | Original Market Data | Executable Research Lab |
|---|---|---|
| **01 / Data infrastructure** | Multi-source collection, immutable raw records, incremental ETL/ELT, history fingerprints, cross-source reconciliation, quality flags, rebuildable analytical database and controlled recovery. | Versioned contracts, synthetic adapters, content-addressed batches, quarantine, deduplication, Parquet/DuckDB storage, SQLite reference backend and deterministic recovery. |
| **Point-in-time interface** | Publication-date controls, macro vintages, historical identifiers, fenced data access and availability-aware research. | Revision-aware SQL, as-of queries, preserved publication times, lineage and persisted-data-to-engine replay. |
| **02 / Derivatives analytics** | Forward-based pricing, American-option adjustments, quality-weighted IV surfaces, volatility-history reconciliation and sovereign yield-curve construction. | European pricing, Greeks, IV inversion, parity-implied forwards, weighted total-variance calibration, bounded interpolation and finite-grid arbitrage diagnostics. |
| **02 / Portfolio simulation** | Event-driven multi-asset backtesting, execution and liquidity models, collateral, financing, futures, multi-currency accounting, corporate actions and contract settlement. | Event-driven options engine and a separate long-only multi-currency ledger; explicit spreads, fees, FX conversion, dividends, splits and settlement. |
| **03 / Research and risk analytics** | Portfolio construction, Greek and performance attribution, exposure/timing/compounding analysis, full-revaluation stress, strategy comparisons and statistical inference. | Dynamic reserve allocation, delta-replication benchmarks, wealth attribution, multi-factor stress, PSR/DSR, holdout experiments and stationary bootstrap. |

### Engineering design principles

- **Rebuildable analytical state.** Source files are the system of record; derived storage can be reconstructed rather than trusted as an opaque mutable database.
- **Quality before analysis.** Explicit data contracts, validation gates, anomaly tracking and reconciliation address silent data errors as well as missing records.
- **Temporal integrity.** Observation time and information availability are distinct. Research must not consume later revisions or future information.
- **Separation of responsibilities.** Data access, pricing, portfolio accounting, execution and statistical experiments are modular. Notebooks use shared package functions rather than duplicate implementation logic.
- **Controlled change.** Reproducible inputs, versioned artifacts, regression checks and recoverable storage support traceable changes to research software.

## Research notebooks

Recommended reading order follows the research pipeline; original notebook identifiers are retained for reproducibility.

| Study | Research question | Notebook |
|---|---|---|
| Data engineering | Can stored observations reproduce the engine exactly without using future revisions? | [Market data infrastructure](notebooks/04_market_data_engineering.ipynb) |
| Backtesting | How do execution, costs, settlement and multi-currency accounting translate into wealth? | [Event-driven portfolio backtesting](notebooks/01_backtesting_engine.ipynb) |
| Volatility analytics | Can noisy option chains reconstruct a known surface and interpolate an unseen maturity? | [Implied volatility surface](notebooks/05_volatility_surface.ipynb) |
| Model risk | Can statistically convincing performance arise from strategies with no predictive skill? | [Quantitative validation](notebooks/02_quantitative_validation.ipynb) |
| Portfolio research | How do convexity, volatility premia and dynamic reserve allocation affect portfolio outcomes? | [LEAPS & liquidity allocation](notebooks/03_leaps_and_liquidity.ipynb) |

The broader private research programme also investigates option-strategy index replication, variance-index reconstruction, volatility-surface methodology, sovereign yield curves, commodity carry, earnings-related volatility and after-tax portfolio evaluation. These are research topics, not a claim that the associated proprietary studies or empirical results are reproduced here.

## Selected research results

All figures and results below are generated from the synthetic Research Lab.

### Point-in-time data engineering

A delayed macro release and a later revision illustrate why observation time must be separated from publication time. Historical queries preserve the original information set; replay through persisted observations reproduces the reference backtest's NAV, positions and events. The experiment links database design directly to research integrity.

![Point-in-time data vintages](figures/22_data_vintages.png)

### Derivatives analytics

Recovering a known volatility surface from synthetic bid/ask quotes demonstrates forward estimation, implied-volatility inversion and weighted calibration. The entire held-out maturity produces materially higher error than the fitted grid, highlighting the difference between calibration and interpolation quality.

![Interpolated implied volatility surface](figures/27_iv_surface.png)

### Portfolio allocation and path risk

Funded dynamic reserve allocation is compared with direct equity, passive call-plus-cash and static/dynamic stock delta benchmarks. Deploying liquidity helps in a recovery scenario but hurts in a persistent decline. Exposure, timing and compounding attribution separate the mechanisms behind the outcome; no empirical alpha is implied.

![Dynamic reserve allocation](figures/29_dynamic_reserve_path.png)

### Statistical validation

Selecting the best strategy from a known zero-alpha universe produces apparently strong in-sample Sharpe ratios. Fresh observations expose the selection effect. Probabilistic and deflated Sharpe ratios, trial dependence and stationary bootstrap are examined together with their assumptions and limitations.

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

Validation is organised by the property being tested, rather than by the number of tests executed.

| Validation dimension | Method and purpose in the Research Lab |
|---|---|
| Numerical correctness | Independent numerical integration, finite-difference Greeks and parity checks challenge pricing and inversion formulas. |
| Financial accounting | Independent cash-flow replay and component-level reconciliation check NAV, FX effects, settlement and wealth attribution. |
| Data quality and recovery | Fault injection, duplicate and conflict handling, hash verification and storage reconstruction test the data lifecycle. |
| Temporal integrity | As-of queries, later revisions and counterexamples to leakage detection establish what the controls do and do not catch. |
| Statistical robustness | Known-null experiments, independent holdout paths, multiple-testing sensitivity and bootstrap calibration expose false discoveries and model dependence. |
| Software regression | Targeted mutation testing and replay of previous experiments check whether tests distinguish incorrect behaviour from correct behaviour. |

The five notebooks contain saved outputs for immediate inspection. For execution, consult [reproducibility and dependency status](docs/reproducibility.md) before installing. Four proposed native dependency locks require platform-specific installation and advisory checks. With a trusted, verified environment in a disposable working copy:

```bash
python scripts/verify_snapshot.py
python scripts/reproduce.py --backend duckdb
```

The runner regenerates notebook and figure outputs; use `--source-only` with the integrity checker afterward. See [validation evidence](docs/validation.md), [release status](docs/release_status.md), [data architecture](docs/data_architecture.md), [financial architecture](docs/advanced_financial_architecture.md), [research architecture](docs/dynamic_research_architecture.md) and [methodology](docs/methodology.md).

## Scope and limitations

The Research Lab contains synthetic data and illustrative strategies, not the original private platform, its proprietary source code or its empirical findings. European pricing, daily execution and bounded corporate-action support are modelling choices. The two portfolio engines are distinct; the dynamic allocation study uses the single-currency engine. No live-trading readiness, empirical investment performance or general arbitrage-free guarantee is claimed.

The release candidate remains private pending rights, security and dependency clearance. The original-platform coverage and aggregate figures are included for private editorial review and must be cleared or removed before publication. No public project license has been selected; third-party dependencies retain their respective licenses.
