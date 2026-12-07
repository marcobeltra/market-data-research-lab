# Independent NB02 review — development-side dispositions

> **Historical record:** this file documents development-stage remediation before the 1.0.0 release. “Pending”, “open” and “no publication” statements describe that checkpoint, not the current release. See [release status](release_status.md).

> At the RC1 checkpoint, the independent review confirmed all eight original Medium findings closed.

Cumulative candidate v0.3.2. Original reviewed candidate v0.2.0. Reviewer verdict PASS WITH CONDITIONS; no Critical/High findings; two new Medium and three new Low findings; two Medium conditions carried from NB01. AI-assisted independent review is not human, legal or security certification. The following are developer dispositions, pending reviewer confirmation.

| Finding | Disposition | Evidence and remaining work |
|---|---|---|
| NB02-F001 Medium | Remediated | Actual detection/miss rows in `leakage_counterexamples()` and NB02; one controlled terminal feature detected, three deliberately leaky alternatives not detected. Compare NAV/cash, events and holdings over common dates. Explicit source-control and feature-change conditions; test asserts observed outcomes. Not a recall estimate. |
| NB02-F002 Medium | Remediated | Exact expected-maximum formula with scalar normal inverse CDF; explicit holdout RNG reference and independently calculated DSR; marginal second moment for stationary AR(1). All 11 exact S mutants now produce test failures; all 17 M mutants still fail. |
| NB02-F003 Low | Reporting remediated; acceptance policy unchanged | 27 paired clean evaluations use three distinct baseline inputs. Additional three edge-valid controls filled. Hard-bound violation and frozen relabelled quote fill; duplicates lost before mapping collapse last-wins; below-model fair value quote fills (not necessarily arbitrage). One-second pre-close observation rejects under exact-close contract. These are explicit coverage limits; optional hard-bound check deferred because this is a syntactic/temporal validator, not a complete quote-economic validator. |
| NB02-F004 Low | Remediated | Seed 7081 unchanged. Separate seed 7083, 40,000 Gaussian null replications: 2,040 passes (5.10%; Wilson 95% 4.89–5.32%). This is not a universal PSR calibration. |
| NB02-F005 Low | Withdrawn by reviewer; local display improvements retained | Explicit pandas display width and maximum columns; cash/NAV table now displays all six columns. Linux 3.12/Windows display equality not independently verified on v0.3.2. |
| NB01-F001/F002 carried Medium | Previously remediated in v0.3.1; regression passed | 17/17 engine mutations detected again, NB01 complete notebook output identical including 400-seed control. See NB01 dispositions. |
| NB01-F003 through F011 carried Low | Existing v0.3.1 dispositions retained | 2,615 independent NB01/NB02 cases pass including prior IV failure; no engine/pricing changes. NB01-F008/F009 remain open for NB04; F010/F011 remain documented scope limits. |

Optional option-overlay search was not added: the mandatory remediation does not require extending the research experiment or selecting new settings. Reserve further work for NB03 review and NB04. No new runtime dependency. No private source or data imported, no original-project modification or publication. All independent recheck and release gates remain open.
