# Market coverage and engineering capabilities

Text companion to the two static diagrams in the [README](../README.md). The original-platform information is for private editorial review and remains subject to rights clearance before publication.

## Market and asset class coverage

The original platform integrates eight broad market-data domains, supported by macroeconomic, fundamental and reference datasets. Coverage includes directly observed instruments and indirect exposures through indices and ETFs; it does not imply that every instrument is tradable in the backtesting engine.

### Equities, indices and ETFs

US equities, international listings and European home-market equities; global indices across the Americas, Europe and Asia; sector and thematic ETFs, including AI, robotics, semiconductors and infrastructure. Price and total-return series.

### Options

Equity, ETF and index options; American and European exercise conventions; standard, weekly and long-dated options (LEAPS). Option chains, standardised options, forwards, bid/ask quotes, volume and open interest; selected options on bond and currency futures.

### Volatility

Implied-volatility smiles and surfaces, skew and term structure; realised volatility, volatility indices, volatility futures and volatility risk premia.

### Futures

Equity-index, government-bond, short-rate, currency, energy, metals, agricultural and volatility futures. Continuous and individual contract series, roll-adjusted returns, term structures and carry.

### Interest rates and yield curves

Nominal, real, zero-coupon, par and forward curves across major economies; overnight and interbank rates, OIS and swaps, inflation breakevens, term premia and sovereign spreads.

### Fixed income and money markets

Developed- and emerging-market sovereign bonds, supranational and agency debt; Treasury and short-rate instruments, credit spreads and bond or credit ETF exposures.

### Foreign exchange

Spot exchange rates, official fixings, currency futures and options on currency futures, implied volatility and FX carry.

### Commodities

Energy, precious and industrial metals, agricultural and livestock markets; futures, physical reference prices, inventories, institutional monthly series and commodity ETFs.

### Complementary datasets

Macroeconomic and monetary indicators, inflation, employment, financial conditions, central-bank liquidity, historical data vintages, futures positioning, systematic risk factors, quarterly fundamentals, earnings announcements, dividends and corporate actions.

The wider catalogue describes the original platform. The executable Research Lab uses a smaller synthetic universe of equities, European options, FX, rates, implied volatility and macro observations. The separate fixed historical corporate research archive is excluded from the platform-scale figures.

## Engineering and research capabilities

The capabilities below follow the architecture shown above, with the original platform and its executable synthetic companion distinguished at each stage.

### 01 / Data infrastructure

- **Original Market Data:** multi-source collection, immutable raw records, incremental ETL/ELT, history fingerprints, cross-source reconciliation, quality flags, rebuildable analytical storage and controlled recovery.
- **Executable Research Lab:** versioned data contracts, synthetic adapters, content-addressed batches, quarantine, deduplication, Parquet/DuckDB storage, SQLite reference backend and deterministic recovery.

**Point-in-time research interface**

- **Original Market Data:** publication-date controls, macro vintages, historical identifiers, fenced data access and availability-aware research.
- **Executable Research Lab:** revision-aware SQL, as-of queries, preserved publication times, lineage and persisted-data-to-engine replay.

### 02 / Financial engine

**Derivatives analytics**

- **Original Market Data:** forward-based pricing, American-option adjustments, quality-weighted IV surfaces, volatility-history reconciliation and sovereign yield-curve construction.
- **Executable Research Lab:** European pricing, Greeks, IV inversion, parity-implied forwards, weighted total-variance calibration, bounded interpolation and finite-grid arbitrage diagnostics.

**Portfolio simulation**

- **Original Market Data:** event-driven multi-asset backtesting, execution and liquidity models, collateral, financing, futures, multi-currency accounting, corporate actions and contract settlement.
- **Executable Research Lab:** event-driven options engine and a separate long-only multi-currency ledger, with explicit spreads, fees, FX conversion, dividends, splits and settlement.

### 03 / Research and risk analytics

- **Original Market Data:** portfolio construction, Greek and performance attribution, exposure, timing and compounding analysis, full-revaluation stress, strategy comparisons and statistical inference.
- **Executable Research Lab:** dynamic reserve allocation, delta-replication benchmarks, wealth attribution, multi-factor stress, PSR/DSR, holdout experiments and stationary bootstrap.
