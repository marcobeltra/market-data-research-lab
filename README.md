# Options Research Lab

**Synthetic market infrastructure · Financial engineering · Quantitative research**

Options Research Lab is a standalone research companion to the private Market Data project. It studies how option exposure, execution costs and contract lifecycle affect portfolio wealth, and how numerical and statistical assumptions can distort the interpretation of a backtest. The implementation uses independently constructed synthetic observations, not historical market data or proprietary strategies.

> **0.5.0a5 — cumulative review remediation candidate.** Native DuckDB/Parquet verified independently on Linux for a3. a5 adds drift and trial-ledger sensitivity plus component tests; local reference validation passed. Patched native locks, Windows, current native replay, final reviewer and author clearance remain open. Not authorized for publication.

## Research notebooks

| Study | Research question | Start here |
|---|---|---|
| 01 · Backtesting | How do trades, spreads, fees and expiry translate into wealth? | [Event-driven options backtesting](notebooks/01_backtesting_engine.ipynb) |
| 02 · Model risk | Can correct accounting still produce misleading financial evidence? | [Quantitative validation & model risk](notebooks/02_quantitative_validation.ipynb) |
| 03 · Long-dated options | What are the cost, path risk and trade-offs of static and dynamic liquidity allocation? | [Convexity & liquidity allocation](notebooks/03_leaps_and_liquidity.ipynb) |
| 04 · Data engineering | Can persisted point-in-time observations reproduce the engine exactly? | [Market data infrastructure](notebooks/04_market_data_engineering.ipynb) |
| 05 · Volatility surface | How accurately can noisy chains recover a known surface and interpolate an excluded maturity? | [IV surface & derivatives analytics](notebooks/05_volatility_surface.ipynb) |

### 01 — From trades to wealth

Buy-and-hold, covered call and protective put use the same starting capital and stock quantity, but different delta exposure. The shared engine tracks fills, collateral, interest, marked NAV and expiry. The study also varies the IV centre from 26% to 22% against a 22% spot-process volatility on the same synthetic paths; its 400-seed paired control exposes the economic effect of the assumed premium rather than claiming strategy superiority.

![Mid-marked wealth across three synthetic option portfolios](figures/01_wealth.png)

### 02 — From validation to statistical inference

A bounded independent pricing grid, a known-answer assignment oracle, fault injection and common-history comparisons challenge the engine. A separate experiment selects the highest Sharpe of 32 zero-mean strategies; 81.6% of selected in-sample strategies exceed PSR 0.95 versus 6.5% on fresh observations. A larger IID null calibration returns 5.10%. The notebook also demonstrates three deliberately leaky strategies that evade the particular temporal test. DSR trial dependence and serial correlation are explicitly treated as model risks.

![Selection bias under a known zero-skill synthetic null](figures/09_selection_bias.png)

### 03 — From convexity to portfolio economics

European long-dated calls and cash are compared with equity and a static initial-delta-matched equity benchmark. Put-call parity identifies the implicit insurance cost. Four deterministic paths separate terminal wealth from path risk; a flat-IV counterfactual and local Greek attribution expose the roles of delta, gamma and vega. Under 6% physical drift, at fixed paid IV of 25%, the theoretical mean call-plus-reserve difference versus equity moves from −4.94 to +0.62 per 100 when realized volatility rises from 20% to 30%. These are conditional synthetic results, not forecasts or evidence of alpha.

![Same-capital theoretical wealth at expiry on synthetic inputs](figures/12_leaps_payoff.png)

### 04 — From observations to reproducible research

A modular data package introduces versioned contracts, content-addressed raw batches, deterministic quarantine, revision-aware SQL queries, immutable derived generations and a bridge to the financial engine. The DuckDB/partitioned Parquet backend was independently executed on Linux for a3, with cross-backend parity. Saved outputs use the SQLite reference; native a5 replay remains open. 683 accepted revisions, two quarantines and one duplicate reconcile to 686 raw rows. Six backtests reproduce every daily ledger, event and holding exactly. See [architecture, data contracts and recovery](docs/data_architecture.md).

![Synthetic observation inventory](figures/21_data_inventory.png)

### 05 — From option chains to a volatility surface

Matched call/put intervals estimate the forward; OTM inversion and spread-weighted total-variance fits reconstruct a known synthetic smile. The 136 quotes yield 68 identifiable OTM mids. The fitted grid RMSE is 1.81 volatility bp, against 43.80 bp when withholding the entire 180-day maturity. Finite-grid vertical, convexity and calendar diagnostics distinguish midpoint anomalies from conservative executable spread conditions; they do not prove global arbitrage freedom. A bounded delta-coordinate view is included.

![Synthetic implied volatility surface](figures/27_iv_surface.png)

### Extended engine and engineering evidence

NB01 now exercises a separate long-only multi-currency ledger consuming the same point-in-time SQL adapter, with explicit FX conversion, dividends (ex-date and pay date), integer forward splits, option term replacement, cash settlement, exact FX/local P&L bridge and full-revaluation stress. A separately content-addressed action bundle preserves the synthetic event inputs. The eight-day reference scenario reconciles against independently declared holdings and cash arithmetic. See [advanced financial architecture](docs/advanced_financial_architecture.md) for contracts, event order, responsibilities and limitations. The baseline engine is preserved, rather than silently changing the meaning of its reviewed tests.

## Shared engine

```text
Synthetic observations ──> point-in-time strategy view ──> queued orders
          │                                                   │
          └──> pricing / Greeks ──> event loop <── next-close execution
                                         │
                              cash, positions, settlement
                                         │
                              NAV, P&L, attribution, risk
                                         │
                              research notebooks / audits
```

The original engine is deliberately single-currency, daily and European; the separate extended ledger is daily, long-only and multi-currency (USD/EUR demonstrated). Covered physical calls, secured puts and cash-settled long options are supported within explicit collateral constraints; no borrowing or naked short calls. The financial engine remains independent of the synthetic ingestion/storage package; neither is a live trading system, an American-exercise model or a full market simulator. Quotes are checked for syntactic and temporal validity; the engine is not an exhaustive economic arbitrage validator or security sandbox. See [methodology](docs/methodology.md), [engine walkthrough](docs/engine_walkthrough.md) and [capability map](docs/capability_map.md).

## Reproduce the research

The independent review of a3 completed the native replay on Linux Python 3.12 and 3.13, with 267 tests and no skips. Local a5 uses the reference backend. See [reproducibility and dependency status](docs/reproducibility.md) before installation.

Four proposed patched native locks are provided in `locks/`. They require trusted wheel verification, fresh resolution/installation and advisory review before release. For example, after verifying the Linux 3.13 wheelhouse:

```bash
python -m pip install --no-index --find-links /path/to/verified-wheelhouse --only-binary=:all: --require-hashes -r locks/proposed_native_linux_py313.txt
python scripts/verify_snapshot.py
python scripts/reproduce.py --backend duckdb
```

The reproduction command checks source hashes, dependency consistency, tests and numerical audits, then executes all notebooks from fresh kernels. It requires no external data or credentials. Local derived database generations are built on demand; the native run requires the DuckDB dependency. It rewrites notebook and figure outputs; use a working copy. See `scripts/verify_snapshot.py --source-only` after execution. For OS-level offline execution use an isolated environment; the runner does not itself enforce network isolation. Full snapshot hashes verify the delivered bytes, not upstream authenticity. Output bytes may vary with platform/font/rendering versions.

## Evidence

| Check | Evidence and scope |
|---|---:|
| Local a5 pytest | 262 passed; 11 native/cross-backend skips |
| Independent a3 native Linux | 267/267, all 11 native cases; aggregate replay completed |
| Independent a3 regression of earlier suites | 3,058/3,059; stale RC1 version literal only |
| Prior reviewer-seeded mutants (independent a3) | 43/43 |
| Notebooks individually re-executed in Block III | 5 / 46 code cells |
| Prior figures unchanged byte-for-byte | 28 / 28 |
| Extended ledger oracle | 8 dated NAVs, zero difference |
| IV grid RMSE / withheld maturity RMSE | 1.81 / 43.80 volatility bp |
| Stored-data NAV comparisons (reference) | 756, zero difference |
| Dated NAV comparisons in long-dated baseline | 12,576 |
| Dynamic policy cash oracle | 20,960 dated NAVs; max absolute difference 1.82e-12 |
| Dynamic persisted replay | 2,620 NAVs; exact equality (SQLite reference) |
| Developer Block III mutations (a3) | 7/7 detected |
| Reviewer Block III mutations (a5 focused suite) | 23/23 detected, no collection errors |
| Reviewer Block III oracle (a5 reference) | 71 passed; 8 native/PyArrow skips |

See the [validation record](docs/validation.md), [release review status](docs/release_status.md), [provenance](docs/provenance.md), and [dependency inventory](docs/dependency_inventory.csv). Test counts describe targeted cases; they do not certify general numerical correctness, absence of leakage or investment skill. The original independent reviews issued PASS WITH CONDITIONS; NB04 independent review confirmed all eight original Medium findings closed on RC1 only. The extension remediation and release conditions remain subject to recheck; see release status.

## Contribution and rights boundary

Marco Beltramin defined the original private Market Data research project, financial questions, public demonstration scope and confidentiality constraints. The separate demonstration's code, notebooks, tests and documentation were developed with AI assistance; adversarial review was also AI-assisted. No personal implementation or independent human verification is implied. This is not a release of, or claim of numerical equivalence to, the original private platform.

All market observations and study parameters are synthetic and independently constructed. No original empirical outcomes, provider schema, source code, operational configuration or Git history are included. No public license grant has been selected; publication requires author approval and rights/security clearance. Third-party dependencies retain their respective licenses and are not vendored here.

## Advanced portfolio research (Block III)

NB03 now compares five funded portfolios with delayed fills, plus a separate idealized self-financing hedge. NB02 extends the known-null experiments with actual strategy selection and stationary-bootstrap uncertainty, including an AR(1) calibration that exposes finite-sample failure. See the [dynamic research architecture](docs/dynamic_research_architecture.md) for precise policy contracts, attribution identities, data-to-engine replay, statistical assumptions and reproducibility. The same package—not notebook-local copies of the motor—implements the policies and diagnostics.

A difference in synthetic wealth is not evidence of investable alpha. The two portfolio engines are distinct, and the final allocation research uses the single-currency engine. No production parity or general arbitrage-free surface guarantee is claimed.
