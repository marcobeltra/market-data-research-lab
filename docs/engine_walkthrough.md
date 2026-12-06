# Reading the engine

A close-only observation is the unit of time. The research package has no acquisition layer. Begin with `market.py`, `engine.py` and `pricing.py`, then follow the accounting bridge to `attribution.py`, `analytics.py`, `statistics.py` and the experiment modules `validation.py` and `leaps.py`.

## Event sequence and ledger

1. Accrue prior cash at the prior continuously compounded rate for elapsed ACT/365 time.
2. Revalue previous holdings, including expiry intrinsic value; calculate the change in their marks and the local option Greek bridge.
3. Settle expiring positions. Physical delivery combines intrinsic option closure and a stock transfer at spot into the actual strike cash flow.
4. Process queued orders from the preceding supplied observation. First validate timing, quote and collateral; then mutate cash, basis and holdings only for accepted orders.
5. Calculate marked wealth, realized/unrealized results, costs and the two reconciliation errors.
6. Provide the strategy with current available quotes and an immutable view of cash and positions; queue its orders for the next observation. Reject unsupported position types or insufficient collateral.

The daily and lifetime accounting bridges are complementary internal identities, not independent evidence. The known-answer tests and discounted-payoff quadrature provide separate oracles. The two-year NB03 oracle reconstructs dated NAV without calling the engine to generate the expected result.

## Where to inspect

| Component | Functions or types | Main evidence |
|---|---|---|
| Market | `Option`, `Quote`, `Snapshot`, `generate` | NB02 fault matrix and common-history tests |
| Pricing | `price`, `greeks`, `implied_vol` | NB01 numerical audit, NB02 bounded grids |
| Execution / accounting | `Order`, `Execution`, `Ledger`, `run` | Hand-worked covered call and cash-secured put, test mutations |
| Attribution | `link`, `daily_contributions` | Independent known answer and component checks |
| Statistical inference | `estimate_sharpe`, `expected_max_sharpe`, `deflated_sharpe` | IID null, correlated trials, holdout and AR(1) experiments |
| Long-dated study | `Substitution`, `scenario_runs`, `terminal_experiment` | Payoff identity, independent NAV oracle, sensitivity experiments |

## Important interpretation boundaries

- Greeks use a common synthetic IV state, not the IV inferred separately from each quote. The balancing residual is not evidence that the Taylor approximation is exact.
- The supplied schedule is treated as known; external Python strategy code remains trusted. Common-history checks can miss leaks.
- NAV is marked at mid. Spread and fee drag is not an all-in liquidation or round-trip cost.
- A static delta-matched comparator aligns initial exposure only; it is not dynamic replication. European long-dated calls are not a full reproduction of American LEAPS contracts.
- The research assumes no actual tradeability, market calibration, alpha or generalizable performance.

## Block II extension
The original event loop remains unchanged. For the new long-only multi-currency event loop, dated actions, data bridge, accounting convention, stress and surface modules see [advanced financial architecture](advanced_financial_architecture.md). It is a separate bounded engine, not a claim that the original ledger now supports every multi-currency feature.
