# Block I extension

> **Current review status:** a3 native Linux 3.12/3.13 replay verified independently (11/11 native; 267/267 overall), cross-backend equality and complete aggregate replay. a5 reference checks pass; native replay of a5 and Windows remain open. Earlier counts/skip statements below describe historical development runs, not current reviewer status. See [release status](release_status.md).


The 0.5.0a1 reference run passes 193 pytest cases with 8 native/cross-backend skips. The data audit compares exact full normalized rows with raw lineage and rebuilt generation; 504 daily NAVs plus all corresponding events/holdings equal the direct generator. Existing NB01 adds 252 exact daily NAVs. New quality diagnostics and failure tests cover revision visibility, duplicate/conflict handling, corrupt archive/generation, failed commit, stale locks and missing factors. Native and independent review gates remain open. The record below concerns RC1, not a new reviewer rerun.

---

# Validation status

## NB01 baseline

46 pytest cases passed on Linux CPython 3.13.5. The core suite also passed in a local isolated virtual environment populated offline from installed dependency files (not a fresh wheel installation). The notebook ran in a fresh kernel using the provided runtime; its Matplotlib build contains an environment-specific integration, so the isolated notebook environment and a standard upstream installation are not yet certified. No Windows or Python 3.12 execution is claimed.

| Check | Max observed absolute error |
|---|---:|
| BSM vs independent discounted-payoff quadrature (8 cases) | 1.42e-14 premium units |
| Put-call parity | 1.42e-14 premium units |
| IV repricing | 9.24e-14 premium units |
| Delta agreement vs FD oracle (truncation-limited) | 5.55e-8 |
| Gamma agreement vs FD oracle (truncation-limited) | 7.23e-10 |
| Vega agreement vs FD oracle (truncation-limited) | 2.00e-7 |
| Theta agreement vs FD oracle (truncation-limited) | 2.52e-10 |
| Notebook hand-worked NAV and cash | 0 currency units |
| Notebook daily wealth bridge (18 simulations) | 6.31e-12 currency units |
| Notebook lifetime basis bridge (18 simulations) | 1.39e-11 currency units |

The payoff quadrature integrates the risk-neutral terminal distribution from -12 to +12 standard deviations, splitting at the payoff kink. Absolute pricing test target 1e-8; parity 1e-10; finite difference absolute tolerances reflect second-order truncation (delta 2e-7, gamma 2e-8, vega and theta 1e-6). Pytest approximation also uses its default relative tolerance; the actual observed errors above are reported rather than inferred from the thresholds. IV explicitly enforces 1e-8 absolute repricing; near-boundary non-identifiability is rejected. The analytical and finite-difference checks are methodologically distinct but were both authored within the same AI-assisted development process. The audit reuses the test quadrature; it is not a second independent oracle. The subsequent NB01 independent AI-assisted review used a separate high-precision reference (see remediation below).

Tests also cover ITM, OTM and ATM settlement, cash and shares, collateral rejection, spread and fee round-trip, weekend accrual, invalid/missing/late quotes, missing held marks, duplicate observations, deterministic replay, prefix consistency and linked contributions. This is targeted coverage; it is not a comprehensive red-team or release gate. The NB02 validation notebook expands these targeted tests.


## NB02 cumulative validation (provisional)

70 pytest cases passed on Linux CPython 3.13.5, including the 46 NB01 cases; the same suite passed in the isolated local dependency snapshot. Both notebooks executed from fresh kernels in the available runtime (8 code cells each); NB01's four PNGs match the prior candidate byte-for-byte, and all seven NB02 PNGs match on repeated execution. Full standard clean-wheel installation and Windows/3.12 testing remain open. No new runtime dependency was introduced.

| Test | Observed result |
|---|---:|
| Pricing vs payoff quadrature (240 observations) | 4.26326e-14 max absolute premium error |
| Put-call parity | 2.84217e-14 max absolute error |
| IV roots | 192 identified; 48 near-boundary rejected |
| IV repricing / recovery | 1.13687e-12 / 9.37885e-11 max absolute error on identified cases |
| Greek agreement vs FD oracle (72 comparisons, truncation-limited) | delta 4.71051e-8; gamma 1.96849e-9; vega 6.85887e-9; theta 2.45043e-9 |
| Physical short-put oracle (cash / NAV) | 0 / 0 max absolute error |
| Paired fault-stage experiments | 27/27 detected; 27 repeated clean evaluations accepted (3 distinct inputs) |
| Temporal checks | 4 targeted checks passed, including one controlled external closure violation; three measured false negatives added in v0.3.2 |
| Log / compound known answer | 0.01901801 / 0.0192 |
| Expected max of 32 standard normals | quadrature 2.069669; approximation 2.099868 |

Pricing/Greek tolerances are absolute, justified in notebook 02 for the bounded grid and chosen finite-difference steps. The trial maximum is an approximation, not an equality. The statistical simulation outcomes are recorded as counts, not assertions of a desired result.

| Scenario | Selected mean annualized SR | Selected PSR >= .95 | Selected DSR >= .95 (N=32) | Holdout PSR >= .95 |
|---|---:|---:|---:|---:|
| Independent trials | 2.086 | 979/1200 | 4/1200 | 78/1200 |
| Correlated trials (rho=.7) | 1.180 | 345/1200 | 5/1200 | 78/1200 |

The DSR benchmark assumes 32 independent trials in both rows; the correlated row is a sensitivity scenario, not calibrated DSR. In the separate AR(1) experiment, unadjusted IID PSR >= .95 occurs in 54/1200 IID runs versus 144/1200 autocorrelated runs. Every series in these experiments has zero population mean. Confidence scores are model-dependent and are not guarantees; no claim of investment alpha or calibrated familywise error rate is made.

Known gaps: raw duplicate checking is opt-in before mapping conversion; there is no separate market-factor availability timestamp; economically implausible but syntactically valid quotes can pass; external Python closures can use future data, as demonstrated. Common-history checks do not prove absence of all leakage. This historical baseline predated the NB01/NB02 independent reviews; see the remediation sections below. Block bootstrap is omitted (no coverage test). No release clearance, rights determination or license grant is claimed.

## NB03 cumulative validation (provisional)

99 pytest cases passed on Linux CPython 3.13.5, including 70 NB02 and 29 new NB03 cases; the same suite passed in the isolated local dependency snapshot. All three notebooks ran from fresh kernels (8, 8, 7 code cells); 18 PNGs match their replay SHA-256. No core engine source or runtime dependency changed. NB03 checks parity and the reserve funding gap over nine IV/maturity pairs, reserve-yield independence, independent payoff quadrature, fixed-order terminal wealth, expiry, no borrowing, matched endpoint invariance, invalid parameters and analytic Monte Carlo expectations.

| Test | Observed result |
|---|---:|
| Engine runs (4 paths x 3 portfolios x 2 modes) | 24 |
| Independent dated NAV comparisons | 12,576 |
| Maximum absolute dated NAV error | 9.4587449e-11 currency units |
| Maximum internal accounting error (bid/ask) | 7.73070497e-12 currency units |
| Equal initial capital parity error | 7.10542736e-15 currency units |
| Terminal-only simulation draws | 40,000 per drift; paired shocks |

The initial quadrature audit failed its 2e-8 absolute NAV tolerance on one date (approximately 1.83e-6 NAV error). Splitting the integration domain at fixed normal-score breakpoints and tightening absolute/relative quadrature tolerances to 1e-12 resolved the integration reference discrepancy; no engine pricing change was made. Both the failed and final run are retained privately. The daily oracle independently reconstructs spot and IV, cash compounding and option payoff integration from public scenario knots; it is not external peer review.

The baseline theoretical call costs 16.7284, put 10.9049, delta 0.63551, initial reserve 83.2716 and expiry floor 88.4208 per unit of 100 initial capital. Expected wealth under risk-neutral drift is 106.1837 for all three portfolios. Under a 6% physical drift, the expected call-plus-reserve difference vs equity is -2.1864 per 100, Monte Carlo estimate -2.1220 (paired standard error .0723). These outcomes are model-conditioned, not predictions. Limitations: fixed static exposures, integer-share rounding in the engine, no risky reserve/roll or American exercise, terminal-only simulation, midpoint marking and no stock liquidation. All prior limitations and external review gates remain open.

## NB01 remediation on cumulative v0.3.1

112 candidate tests passed in Linux CPython 3.13.5 and in the local isolated dependency snapshot (13 additions). Replaying the 17 exact seeded mutants from the review on temporary copies of the cumulative candidate produced 17 actual pytest test failures (exit code 1), versus the original NB01 candidate's 7/17. This targeted mutation set is not exhaustive; NB02/NB03 tests also contribute. The baseline and the separately rerun 2,557 independent NB01 cases passed without failure. No third-party test code is bundled in this repository.

New component-test tolerances: payoff-integral FD Greek bridge rtol 2e-6, atol 2e-5 currency units (FD-resolution limited); interest cash atol 1e-10 currency units, rtol 0; basis atol 1e-12, realized P&L atol 1e-10; summary rtol/atol 1e-12; non-proportional link atol 1e-14. Collateral boundary checks 0.01 currency units on either side of the fee-adjusted threshold.

Independent high-precision reference rerun (6,468 grid cases): maximum price absolute error 6.597e-13; scaled errors delta 4.607e-15, gamma 4.982e-15, vega 2.635e-14, theta 7.324e-14 (scaled by max(1, abs(reference))). Max IV repricing 3.863e-12; max returned IV absolute recovery error 3.526e-9; separate identifiability scan returned zero wrong IVs above 1e-6 versus 89 before remediation. The guard now rejects premiums near either bound.

The three notebooks re-executed (9, 8, 7 code cells); all 18 PNGs match the v0.3.0 snapshot byte-for-byte in this environment. NB03 text/numeric output is identical; NB01 and NB02 include additional tables. This is not a cross-platform byte reproducibility promise. NB01's independent review ran the original candidate on Python 3.12; the remediated version has not yet been tested there or on Windows. The source manifest is distinct from the delivered snapshot manifest; timing metadata is disabled for new notebook executions.

The 400 predeclared review seeds 1000–1399 reproduce the review result: covered call minus equity +39.123 at IV centre 26% versus -48.156 at 22%; protective put -139.555 versus -61.183. The paired changes are +87.279 (SE .134) and -78.372 (SE .150). This is a model-level sensitivity, not empirical performance evidence. Two additional paired boundary cases in NB02 cover missing stock with an empty portfolio and missing in-horizon expiry. See `nb01_remediation.md` for finding-level dispositions.

## NB02 remediation on cumulative v0.3.2

118 candidate tests passed in Linux CPython 3.13.5 and in the local isolated installed-dependency snapshot. The independent NB02 review suite (including NB01 regression tests) passed 2,615/2,615 after the NB01/NB02 fixes. The 28 exact seeded mutations (17 engine, 11 statistics/validation) each produced an actual candidate test failure (pytest exit code 1) on throwaway copies. Not an exhaustive mutation score. Three notebooks re-executed from fresh kernels (9, 8, 7 code cells); all 18 PNGs match the v0.3.1 snapshot byte-for-byte, and all saved NB01/NB03 code-cell outputs are identical. NB02 cash/NAV table shows all columns; revised tables expose coverage limits. One NB03 replay encountered a Jupyter client/kernel assertion; a separate fresh replay passed.

Additional fixed seed 7083 calibration: 2,040/40,000 IID Gaussian samples (252 periods) exceed PSR 0.95, 5.10% (Wilson 95% 4.89–5.32%). The original seed 7081 and all selection results are unchanged. Standardized second moments of the original IID and AR(1) experiments are 1.002573 and 1.000701 respectively. Three distinct clean inputs in the core matrix are evaluated repeatedly; three new edge-valid quote controls pass. A pre-close quote falls outside the exact synthetic close contract. The hard-bound violation, relabelled observation and duplicate lost during mapping conversion are not detected; deviation from model fair value alone is not necessarily an arbitrage. These limitations are measured, not fixed by changing the core acceptance policy.

Both original baseline reviews ran Linux Python 3.12 and 3.13, but this remediated candidate has only been rerun on 3.13. Windows, hash-pinned dependencies, supply chain and publication clearance remain open. Cross-platform displayed output equality has not been verified. See `nb02_remediation.md`.

## NB03 remediation on cumulative v0.3.3

157 candidate tests passed in Linux CPython 3.13.5 and the local isolated installed-dependency snapshot. The independent NB01–NB03 review suite passed 2,946/2,946 (including the earlier IV failure). 42 of 43 exact review mutations failed candidate tests in the initial run; L06 (linear rather than geometric interpolation) failed after adding an explicit geometric interpolation test. This is coverage of specified faults, not an exhaustive mutation score. Three notebooks re-executed (9, 8, 9 cells); all 11 NB01/NB02 figures and their saved code-cell outputs matched the v0.3.2 snapshot. NB03 figures changed intentionally, including consistent-rate sensitivity, synthetic footers, flat-IV and realized-volatility plots.

The 27 common-rate grid cells all have terminal reserve below strike. Six physical/risk-neutral drift and realized-vol combinations are compared using 40,000 common shocks each; analytic call expectations are tested against independent Gaussian integration at absolute tolerance 1e-9. A 24-row Greek diagnostic reconciles option P&L to the NAV minimum and expiry (entry trade excluded), with a flat-IV rerun. The dated NAV reference on the 24 baseline engine runs remains at 9.46e-11 maximum absolute error. The reviewer withdrew NB02-F005 (display truncation) as reviewer error. See `nb03_remediation.md`.

Prior hashes refer to the specific historic snapshots/environments. PNG byte hashes may differ with zlib builds; decoded pixel comparison is appropriate for cross-environment replay. The current review has not yet been rerun on Python 3.12 or Windows. No final publication gate is closed.

## NB04 development release replay (v0.4.0rc1)

157 candidate cases passed in the isolated local Linux 3.13.5 environment, 2,946 reviewer-authored cases passed on development rerun, and all 43 exact review mutations caused actual pytest failures. The engine readability changes preserved its syntax tree and mutation anchors. All three notebooks ran from fresh kernels with no external network interface. Prior tables and figures represent earlier development results; the final notebook outputs and release logs control current claims. The runner was changed to explicitly clean up the kernel and use temporary configuration directories after an initial Jupyter client failure and temporary-directory warning. Full upstream install, Python 3.12/Windows and independent RC review remain open.

## Block II validation (0.5.0a2)
228 pytest cases pass; 10 DuckDB-dependent cases skip explicitly. The eight-day USD/EUR oracle reproduces NAV exactly with maximum reconciliation error 2.56e-12 across midpoint and cost cases. Full-revaluation stress is independently checked by quadrature in a targeted test. The 68 OTM inversions, 4 parity intersections and synthetic known-truth surface experiment give RMSE 1.81 vol bp (fitted expiry grids) and 43.80 vol bp (withheld maturity). Targeted negative examples cover convexity, executable verticals, inconsistent parity, calendar violation, split adjustments, action bundle corruption and insufficient funds. These are bounded tests, not global arbitrage or production correctness certification. Prior reviewer cases and mutations are RC1 evidence, not rerun here.

All five notebooks were individually re-executed (40 code cells), 23 previous PNGs remain byte-identical, and five new figures were visually reviewed at contact-sheet scale. All four prior audits and the new advanced audit passed in the isolated local package environment. Aggregate runner remains a separate open gate because of the Jupyter client assertion.

## Block III validation (0.5.0a3)

In the existing isolated Linux CPython 3.13.5 dependency environment, `pip check` passed and 256 pytest cases passed with 11 explicitly native DuckDB-dependent skips (28 new passing cases and one new skip). Seven targeted developer mutations (peak, allocation sizing, hedge delta, compounding, holdout reuse, block continuation and hedge financing sign) each produced a named pytest failure, not a collection error. These are new targeted cases, not a rerun of the 43 earlier reviewer mutations or the 2,946 reviewer cases. The three prior mathematical audits and both infrastructure/advanced audits completed before the aggregate command timeout; the new dynamic audit was rerun separately and passed.

Forty dynamic scenario/policy/execution runs produce 20,960 conditional event-log NAV comparisons: maximum NAV error 1.819e-12, maximum cash error zero, maximum internal reconciliation error 1.432e-11. The exact linked wealth difference bridge has maximum absolute error 2.683e-11. The SQLite roundtrip uses 2,096 normalized observations and compares all five portfolios (2,620 dated NAVs) with exact daily/events/holdings equality. Native parity is not verified. These are conditional cash-flow checks, not independent strategy implementations or independent reviewer results.

The active reserve policy differs from passive call by -1,192.30 in persistent decline and +1,337.42 in decline/rebound on prescribed paths. With 32 paired random-walk versus mean-reverting seeds, the respective average differences are -15.92 (MC SE 79.86) and +63.38 (MC SE 28.12); neither implies actual skill. The idealized fractional hedge RMSE is 2.9483, 1.5678 and 0.7995 per option unit across 16, 64 and 256 nested hedge intervals. The four-rule training winner has periodic cash-excess Sharpe 0.056107 versus -0.040306 on independent synthetic holdout, where its terminal difference from passive is -559.90. Mean trial-return correlation is 0.99633; IID DSR is a sensitivity only. Stationary bootstrap intervals span zero at all tested expected block lengths. The known-mean Gaussian AR(1) control gives mean-SE ratios 0.684, 0.865 and 0.791 at lengths 1, 5 and 20 for phi=0.35; all finite-sample observed coverage rates are below nominal. No post-selection coverage or general calibration is claimed.

All five notebooks were independently re-executed from fresh kernels in the local environment, 46 code cells in total; 28 prior figure files remain byte-identical to Block II and six new figures were inspected visually at contact-sheet scale. Saved notebook structure, execution counts, and absence of error outputs were checked; full HTML visual rendering was not inspected. Aggregate runner stopped at command time limit while executing dynamic audit; that audit, mutation runner and notebook steps passed separately. All publication, rights, supply-chain and native backend gates remain open.
