# Market Data Research Lab

**Multi-asset data engineering · Financial engineering · Quantitative research**

Market Data is a personal financial software platform connecting the market data lifecycle to portfolio simulation, derivatives analytics and statistical validation. This repository is its standalone research companion: a modular Python package, persistent analytical storage and five reproducible research studies built entirely on synthetic observations.

**Version 1.0.0 — research portfolio release.** Verified on Windows with Python 3.12 and DuckDB/Parquet. See [validation and release status](docs/release_status.md) for evidence and scope.

[Architecture](#platform-architecture) · [Market coverage](#market-and-asset-class-coverage) · [Research notebooks](#research-notebooks) · [Research results](#selected-research-results) · [Software structure](#software-structure) · [Validation](#validation-and-reproduction)

## Platform architecture

![Platform architecture: synthetic sources, ingestion, quality gate, persistent storage, point-in-time interface, derivatives analytics, portfolio simulation and research notebooks](docs/assets/platform-architecture.png)

[View the vector diagram](docs/assets/platform-architecture.svg) · [Data architecture](docs/data_architecture.md) · [Financial architecture](docs/advanced_financial_architecture.md)

The diagram shows the architecture of the executable **Research Lab**. It follows the broader Market Data project's separation of data acquisition, persistent storage, financial modelling and research, without exposing its operational implementation or licensed data.

## Market Data at a glance

| 400M+ | ~1,500 | 30+ | 36 | ~30 years |
| :---: | :---: | :---: | :---: | :---: |
| Analytical rows | Instruments and market references | External data sources | Currencies covered | Archived US options and volatility history |

*Original Market Data platform · December 2026 inventory. Analytical rows include archived historical datasets; the instrument universe includes experimental acquisitions.*

## Project report

The [Project & Technical Report — Market Data v3.0.0 (PDF)](https://github.com/marcobeltra/market-data-research-lab/releases/download/v1.0.0/Market_Data_Project_and_Technical_Report_v3.0.0.pdf) describes the original private Market Data software: architecture, data engineering, derivatives analytics and quantitative methods. Version 3.0.0 identifies that software; this repository is the separate synthetic Research Lab, version 1.0.0. Pages 28–30 (printed page numbers) preserve the earlier RC2 evidence snapshot for this demonstrator; current release evidence is in [release status](docs/release_status.md).

## Market and asset class coverage

The original platform spans eight market-data domains, complemented by macroeconomic, fundamental and reference datasets. Coverage includes directly observed instruments and indirect exposures; not every instrument is supported for trading in the engine.

![Original Market Data coverage: equities and ETFs, options, volatility, futures, rates and yield curves, fixed income, FX, commodities and complementary datasets](docs/assets/market-coverage.png)

[Full textual coverage](docs/market_coverage_and_capabilities.md#market-and-asset-class-coverage) · [Full-resolution image](docs/assets/market-coverage.png) · [Vector source](docs/assets/market-coverage.svg)

The executable Research Lab uses a smaller synthetic universe of equities, European options, FX, rates, implied volatility and macro observations. The separate fixed historical corporate research archive is excluded from the platform-scale figures.

## Engineering and research capabilities

The capability map follows the three architectural layers, distinguishing the private Market Data platform from the executable synthetic Research Lab.

![Engineering capability map: data infrastructure, point-in-time research, derivatives analytics, portfolio simulation, research and model risk; original platform and synthetic lab compared](docs/assets/engineering-capabilities.png)

[Detailed capabilities in text](docs/market_coverage_and_capabilities.md#engineering-and-research-capabilities) · [Full-resolution image](docs/assets/engineering-capabilities.png) · [Vector source](docs/assets/engineering-capabilities.svg)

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

- **Numerical correctness.** Independent numerical integration, finite-difference Greeks and parity checks challenge pricing and inversion formulas.
- **Financial accounting.** Independent cash-flow replay and component-level reconciliation check NAV, FX effects, settlement and wealth attribution.
- **Data quality and recovery.** Fault injection, duplicate and conflict handling, hash verification and storage reconstruction test the data lifecycle.
- **Temporal integrity.** As-of queries, later revisions and counterexamples to leakage detection establish what the controls do and do not catch.
- **Statistical robustness.** Known-null experiments, independent holdout paths, multiple-testing sensitivity and bootstrap calibration expose false discoveries and model dependence.
- **Software regression.** Targeted mutation testing and replay of previous experiments check whether tests distinguish incorrect behaviour from correct behaviour.

The five notebooks contain saved outputs for immediate inspection. The saved outputs and figures are the original synthetic snapshot produced with the SQLite reference backend. The 7 December 2026 Windows DuckDB replay and an independent AI-assisted Linux replay reproduced their numerical and scientific meaning; differences include backend labels, synthetic content hashes and last-digit floating-point values. For execution, consult [reproducibility and dependency status](docs/reproducibility.md) before installing. A hash-locked Windows/Python 3.12 environment was installed and replayed end-to-end. Follow the documented bootstrap and installation steps first. In a disposable working copy:

```bash
python scripts/verify_snapshot.py
python scripts/reproduce.py --backend duckdb
```

The runner regenerates notebook and figure outputs; use `--source-only` with the integrity checker afterward. See [validation evidence](docs/validation.md), [release status](docs/release_status.md), [data architecture](docs/data_architecture.md), [financial architecture](docs/advanced_financial_architecture.md), [research architecture](docs/dynamic_research_architecture.md) and [methodology](docs/methodology.md).

## Scope and limitations

The Research Lab contains synthetic data and illustrative strategies, not the original private platform, its proprietary source code or its empirical findings. European pricing, daily execution and bounded corporate-action support are modelling choices. The two portfolio engines are distinct; the dynamic allocation study uses the single-currency engine. No live-trading readiness, empirical investment performance or general arbitrage-free guarantee is claimed.

Original-platform coverage and aggregate figures describe the author’s infrastructure, not data distributed by this repository. No external market-data rights are granted. Copyright © 2026 Marco Beltramin — all rights reserved. See [rights and use](LICENSE.txt); third-party dependencies retain their own licenses.
