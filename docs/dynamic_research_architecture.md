# Dynamic portfolio research — architecture and financial contracts

> **Current review status:** a3 native Linux 3.12/3.13 replay verified independently (11/11 native; 267/267 overall), cross-backend equality and complete aggregate replay. a5 reference checks pass; native replay of a5 and Windows remain open. Earlier counts/skip statements below describe historical development runs, not current reviewer status. See [release status](release_status.md).


The Block III extension preserves the reviewed single-currency engine and uses the same event, quote, order and account-view contracts. The new policy research is independent of the private platform; it does not copy its signals or portfolio rules. The separate long-only multicurrency ledger from Block II is not silently combined with the original engine. These are complementary engine implementations, not a fully unified production ledger.

## Module boundaries

| Layer | Responsibility | Contract and failure behavior |
|---|---|---|
| `data` | Content-addressed raw archive, quality gate, revision-aware SQL, reconstruction | Explicit backend, immutable derived generation; required same-close inputs or failure |
| `market` / `pricing` | Immutable close observations, European cash-settled option valuation and Greeks | Checked quote, day/availability and nonfinite/invalid input restrictions |
| `engine` | Next-close orders, cash collateral, position lifecycle, marked NAV | Reject unaffordable or invalid orders; fail on missing held marks; reconcile economic/lifetime P&L |
| `dynamic` policies | New tier-based reserve and stock-only delta comparator | Fresh closure per simulation; current view and own state only; no external dataset or future reads |
| `dynamic` analytics | Exposure weights, return/wealth bridge, regime scenarios, strategy search, stationary bootstrap, idealized delta replication | Explicit inputs, deterministic seeds, no implicit native-backend fallback |
| `scripts/dynamic_audit.py` | Conditional independent cash and positions replay, all-scenario comparisons, persistent replay, statistical summaries | Fail on quote/fee/expiry mismatch, negative cash, unfilled required entry or reconciliation error |
| `scripts/dynamic_mutations.py` | Seven exact targeted source substitutions in temporary copies | Require named pytest failure and exit 1; collection errors do not count as kills |
| NB02/NB03 | Research questions, tables, interpretation and visual evidence | Use reusable package; no separate duplicate engine embedded in notebooks |

## Execution policies

- All real engine comparisons use a long European cash-settled call, integer lots, same capital per experiment, current quote and account state; orders execute at the next observation. Initial stock benchmark uses the contract multiplier in shares. The static and dynamic delta comparators target model delta at the **decision** time, not necessarily execution time. Dynamic comparator rebalances every fifth observation, includes bid/ask and fees, and does not borrow. Portfolio marks are midpoint NAV, not proceeds after liquidation.
- The reserve rule captures its starting share budget from actual post-call-fill cash and spot. As observed running drawdown reaches each threshold, cumulative target shares increase to a fixed fraction of that initial budget. Shares are rounded down; affordability is checked at the current quote and actual fills can be rejected at the next quote. It does not roll or sell shares on a rebound. It is not a continuous fraction-of-cash strategy. Lower reserve means the original passive expiry floor no longer applies. Effective delta notional can exceed NAV even with nonnegative cash. Cost-on and cost-off runs are policy counterfactuals, not an isolated fee-only effect, because executed cash and resulting target sizes may differ.
- State is instantiated for every run. Common-prefix perturbation tests demonstrate that these specific policies do not change earlier outputs when future prices change; this is not a general security sandbox or a proof for arbitrary strategies.
- Policy scenario runs use 10,200 initial capital. Stochastic regime and search runs use 11,000 to fund the first stock order despite a one-observation delay. Required initial orders in the regime experiment must fill, or the experiment aborts; no dropping failed paths. The original 126-interval search activated only one rule for the chosen seed; activation is seed-dependent; the final exploratory 252-interval design retains seeds and threshold grid to exercise more tiers. No performance-based seed filtering. An independent synthetic seed is used only after training rule selection; this is not a preregistered or empirical out-of-sample test.

## Two separate performance bridges

For lagged delta weight gap `d` and spot excess over previous cash rate `x`, difference in periodic portfolio returns is average gap times `x` + centered gap times `x` + residual. The average gap is an ex-post descriptive statistic; the timing term is not a causal alpha estimate. The residual contains nonlinear, IV, carry, execution and denominator effects. Unlinked contributions multiplied by initial capital are arithmetic dollar equivalents; the compounding adjustment is the actual wealth difference minus their sum. Alternatively use exact telescoping factors to obtain linked dollar contributions directly; do not add compounding twice. Independently, the ledger dollar P&L bridge sums incremental equity, option, interest, slippage and fees. For active/passive with identical call fills, the option P&L difference is zero.

## Analytical hedge reference

The idealized hedge is a separate mathematical self-financing call sleeve, beginning at the premium, holding fractional delta stock and borrowing/lending cash at the same rate. Rebalancing at an observed midpoint is a frictionless convention, not a feasible execution guarantee. Negative cash is permitted there, unlike the funded policy engine. Common Brownian increments on nested grids give identical terminal spot/payoff across frequencies. This bounded experiment illustrates discrete hedging error under the matched BSM model, not an executable arbitrage or general convergence guarantee.

## Statistical integrity

- Random-walk and mean-reverting log-deviation generators share shocks; OU has exact Gaussian conditional transition. They do not have the same terminal distribution or unconditional arithmetic drift. The same 32 paired seeds at drift inputs −8%, 0% and +4% quantify model sensitivity, not market evidence; the analytical arithmetic expectation difference is reported.
- Search scores are cash-excess periodic Sharpe estimates. DSR uses an explicitly hypothetical IID-normal null dispersion and four or eight independent trials as sensitivity references (four rules across two explored windows), although actual strategies are correlated. No effective-trial inference or calibrated significance is asserted. The bootstrap instead resamples the *paired daily active return versus passive call*; its interval does not conditionally correct post-selection inference, or re-execute policies on resampled prices.
- Stationary bootstrap follows Politis and Romano (1994), [DOI](https://doi.org/10.1080/01621459.1994.10476870). A restart probability `1 / mean_block` produces geometric block lengths; otherwise indices advance circularly. The explicit dependent-control calibration estimates finite-sample mean-SE ratio and coverage for Gaussian AR(1) with known covariance. Results are not nominal-coverage certification. PSR/DSR reference: Bailey and López de Prado (2014), [DOI](https://doi.org/10.3905/jpm.2014.40.5.094).

## Reproduction

Run `python scripts/dynamic_audit.py --backend sqlite` (or `duckdb` when native dependency is available), `python scripts/dynamic_mutations.py`, `python -m pytest -q -rs`, then the NB02/NB03 notebook runner. The audit reconstructs cash conditional on event quantities, verifies quote sides/fees and intrinsic payoff independently of Ledger and compares every marked NAV; the manual tier and hedge tests separately challenge quantity and cash recursion. This is a different calculation pathway, not an independent external reviewer. Full persisted path comparison requires no file from the original project. a3 native Linux independently verified; a5 native recheck remains a gate.
