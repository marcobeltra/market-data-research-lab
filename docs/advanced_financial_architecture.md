# Advanced financial architecture — Block II

> **Current review status:** a3 native Linux 3.12/3.13 replay verified independently (11/11 native; 267/267 overall), cross-backend equality and complete aggregate replay. a5 reference checks pass; native replay of a5 and Windows remain open. Earlier counts/skip statements below describe historical development runs, not current reviewer status. See [release status](release_status.md).


## Scope and separation

This standalone synthetic implementation retains the independently reviewed single-currency engine for its original experiments. `portfolio/` is a new bounded multi-currency event loop, not a feature-complete replacement. Both consume the shared point-in-time market-data contract through `data/bridge.py`. The surface workflow reads the same archive/store contract. No private source, quote history or strategies are used.

| Module | Responsibility |
|---|---|
| `portfolio/models.py` | Immutable instrument, market, order and dated-action contracts; underlying and FX coverage |
| `portfolio/actions.py` | Content-addressed, schema-versioned synthetic corporate-action bundles, deterministic retry and integrity check |
| `portfolio/ledger.py` | Currency cash books, explicit FX fills, order queue, expiry, action entitlement and accounting bridge; full-revaluation stress |
| `surface.py` | Matched call/put forward intervals, IV inversion, weighted fitting, bounded interpolation, delta coordinate and diagnostics |
| `data/bridge.py` | Same-close SQL adapters for the original engine, USD/EUR market and chain |
| `advanced_experiment.py` | Deterministic scenarios and comparisons, not engine logic |

## Financial event ordering

The base-currency engine supports multiple direct FX pairs at the market contract level; the shipped SQL adapter and experiments use only USD/EUR, quoted USD per EUR. Local currency rates and cash are explicit. There is no implicit funding/conversion. A conversion buys local currency at ask and sells it at bid. The strategy receives immutable current market/account views, not the database, action bundle or future observations; arbitrary external caller code is trusted, not sandboxed. An order submitted at a close is evaluated at the next close. Multi-leg orders are sequential, not atomic. This extension is long-only; the previous engine retains covered shorts and physical assignment support. There is no multi-currency short/margin/physical-settlement model or realized/unrealized basis accounting in the extended ledger.

1. Reprice prior local wealth at current FX and accrue cash interest using previous close rates and ACT/365.
2. Apply ex-date dividend entitlement to carried equity positions. Recognize local face-value receivable; a subsequent pay event converts it into cash, not new income. Accrual is before that day's closing trades. Pay dates within the simulation must appear in its calendar.
3. For an integer forward split, adjust shares and explicitly remap held affected option identifiers, strike and multiplier. In this neutral scenario `K' = K / n`, `m' = m n`, with contract count unchanged, preserving aggregate strike payment and deliverable units. Reject a missing or inconsistent mapping. Pending affected trades are cancelled at the split rather than silently reinterpreted. This is a declared synthetic adjustment convention, not a general OCC rule. No reverse splits, fractional shares, special dividends or complex deliverables.
4. Mark existing positions in current units, pay receivables and settle expiring cash options against the same-close underlying. Execute pending orders with available cash; reject invalid or insufficiently funded orders. Missing held prices abort.
5. Reconcile NAV, record events including submitted day, then ask the strategy for next-close orders.

Synthetic corporate actions live in an immutable, separately hashed JSON bundle; they have an effective day and a timezone-aware known-at time no later than its close. This is not a full point-in-time corporate-action revision or announcement feed. Events are predeclared and scheduled at the effective session; the strategy cannot inspect the future schedule via its interface. The archive hash assumes a trusted root; it is not an authenticated vendor record.

### Exact economic P&L bridge

Let `L_c,t` be the local value of cash, marked holdings and unpaid receivables in currency c; `X_c,t` is base currency per local unit. The identity is

`NAV_t - NAV_(t-1) = Σ L_c,t-1 (X_c,t - X_c,t-1) + Σ X_c,t (L_c,t - L_c,t-1)`.

The first term is FX P&L. The second is split into local market changes (aggregate across split-adjusted units), dividends, interest, execution spread and fees. FX conversions are self-financing at midpoint and the spread is booked as execution cost. Cross terms are assigned to the local component by this convention, not a unique causal attribution. Dividends are gross, without tax; receivables are valued at face, without discount or default risk. No external cash flows, borrowing or shorts. The extended ledger's hand-constructed oracle checks eight dated NAVs with independent cash/share arithmetic using the shared pricing function; a separate quadrature test checks full stress repricing independently.

Full-revaluation stress shocks spot, implied volatility, FX and rate in a simultaneous instantaneous scenario, with maturity held fixed. It uses model-to-model P&L, zero-dividend European BSM, unchanged cash face values and no guarantee of executable quotes. The main 18-scenario grid fixes +100 bp rate shock; a separate zero-shock test verifies a zero model change. No empirical VaR or calibrated stress probabilities.

## Option-chain workflow

1. Generate a separate deterministic European call/put chain on 17 strikes and four maturities from a known synthetic IV function. Add bounded bid/ask and midpoint noise; persist all observations, use same-close query and explicit underlying/currency filter.
2. With known discount factor `D`, infer forward `F = K + (C - P)/D`. For a matched pair the interval is `[K+(C_bid-P_ask)/D, K+(C_ask-P_bid)/D]`. Intersection of pairs is required for IV inversion. Inverse squared widths weight the midpoint estimates, clipped to the common interval. The spread-based bounds are not confidence intervals and assume identical European contract terms and known discount factors.
3. Use OTM mid premiums and the existing BSM solver with synthetic prepaid forward `D*F`. Preserve unidentified endpoint IVs as NaN. No extrapolation or silently clamped root. Fit quadratic total variance by weighted least squares with curvature penalty, inverse squared width of total-variance bid/ask interval. Fit only identifiable endpoints. Reject insufficient support, nonpositive fitted variance, and out-of-domain requests.
4. Interpolate total variance linearly between maturities at fixed log-forward moneyness, within common support. For zero dividend unadjusted call delta, solve the delta coordinate numerically after a finite monotonicity check; unsupported targets are NaN. No premium-adjusted delta or FX option convention.
5. Use known synthetic truth to measure fit error and withhold the 180-day maturity entirely to measure interpolation. This is not temporal out-of-sample market evidence.

Raw finite-grid diagnostics test call monotonicity, discounted vertical slope and unequal-strike convexity. Midpoint and conservative executable spread tests are distinguished. The fitted grid checks normalized forward call prices at calibrated expiries and adjacent-maturity total variance on 81 common moneyness nodes. It is not a globally arbitrage-free surface or a proof between nodes and maturities. Full arbitrage-free parametric SVI/SSVI fitting is out of scope (see Gatheral and Jacquier, 2014, https://arxiv.org/abs/1204.0646). For actual option adjustments, exchange/clearing terms govern; the neutral split convention here is not a substitute (see https://www.optionseducation.org/news/splits-happen).

## Reproduction and limits

`python scripts/advanced_audit.py --backend sqlite` uses only the explicit reference backend. Native DuckDB is not available in the development environment; the two new native integration tests and eight pre-existing native/cross-backend tests are skipped, not passed. `python scripts/advanced_audit.py --backend duckdb` and `python scripts/reproduce.py --backend duckdb` are required native gates. No new dependency is introduced. Use `pytest -q -rs` for the full targeted suite. NB01, NB02 and NB05 are extended/new; NB03 and NB04 are unchanged in source. All five notebooks were executed individually with the reference backend (40 code cells); 23 prior PNGs are byte-identical. An aggregate replay attempt stopped at a Jupyter client assertion after successful audits and NB01. Individual replays succeeded. The next block is dynamic allocation and integrated research. Public release remains unauthorized.
