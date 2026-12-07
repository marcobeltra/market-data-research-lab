# Independent NB01 review — development-side dispositions

> **Historical record:** this file documents development-stage remediation before the 1.0.0 release. “Pending”, “open” and “no publication” statements describe that checkpoint, not the current release. See [release status](release_status.md).

> At the RC1 checkpoint, the independent review confirmed all eight original Medium findings closed.

Cumulative candidate v0.3.1; original reviewed candidate v0.1.0. Reviewer verdict: PASS WITH CONDITIONS, 0 Critical/High, 2 Medium, 9 Low. The review was AI-assisted and is not a human, security or legal certification. The statuses below are developer dispositions, not a new reviewer verdict.

| Finding | Development disposition | Evidence / remaining work |
|---|---|---|
| NB01-F001 Medium | Remediated, confirmation pending | 13 new targeted regressions, including component-wise Greeks, rate timing, continuous interest, basis, fees, day count, Sharpe and non-proportional linking. All 17 exact reviewer mutations produce pytest failures on cumulative candidate; 112 baseline cases pass. |
| NB01-F002 Medium | Remediated, confirmation pending | NB01 paired controls on three original and 400 additional fixed seeds; IV level assumption disclosed in notebook, methodology and README. Paired paths identical; direction and magnitude reproduce review. Not a calibrated zero-VRP model. |
| NB01-F003 Low | Fixed, confirmation pending | Upper-bound guard mirrors lower; 2,557 independent tests pass, zero wrong returned IVs in reviewer scan vs 89 before. |
| NB01-F004 Low | Documented convention | Retain 252 reporting scale, explicitly distinguish ~261 synthetic weekdays and calendar-time variance. |
| NB01-F005 Low | Remediated | NB01 cost table separates entry drag on mid-marked NAV from hypothetical stock exit fee/spread and liquidation NAV. |
| NB01-F006 Low | Fixed within declared schedule | In-horizon non-session expiry rejected at fill; beyond-horizon expiry allowed (needed for partial histories). A held skipped expiry aborts with the documented diagnostic. Supplied calendar must be a predeclared schedule, not future quote availability. |
| NB01-F007 Low | Remediated | FD comparisons identified as truncation-limited; reuse of quadrature disclosed; independent high-precision grid rerun recorded. |
| NB01-F008 Low | Partial, NB04 gate open | Stable source manifest separate from full snapshot, timing metadata disabled. Linux 3.12 lock and retest, upstream clean install and cross-platform checks remain open. |
| NB01-F009 Low | Deferred to NB04 | Accounting core readability/formatting, rerun mutation checks after formatting. |
| NB01-F010 Low | Documented and regression tested; scope limitation | State-factor Greek bridge explicitly uses common IV; off-state quote fixture verifies residual treatment. Per-contract quote-implied IV or explicit surface consistency checks required before extending to non-flat IV inputs. |
| NB01-F011 Low | Accepted limitation, exercised | Supplemental NB02 matrix tests missing stock with empty portfolio; clean comparison accepted, missing quote aborts. No change to fail-closed policy. |

Open: NB02/NB03 review results, NB01 reviewer confirmation, Python 3.12/Windows rerun of current version, full dependency and publication gates, author's final review. No publication authorized. Earlier candidates were already sent for review; their findings must be mapped to this new baseline rather than assumed resolved.
