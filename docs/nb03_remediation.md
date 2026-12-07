# NB03 independent review — development-side dispositions

> **Historical record:** this file documents development-stage remediation before the 1.0.0 release. “Pending”, “open” and “no publication” statements describe that checkpoint, not the current release. See [release status](release_status.md).

> At the RC1 checkpoint, the independent review confirmed all eight original Medium findings closed.

Cumulative v0.3.3; original reviewed baseline v0.3.0. Review verdict PASS WITH CONDITIONS: no Critical/High, four new Medium, three new Low. The review was AI-assisted and is not human, legal or security certification. Developer dispositions remain subject to independent confirmation.

| Finding | Disposition | Evidence |
|---|---|---|
| NB03-F001 Medium | Remediated using option (a) | 27 common-rate pricing and cash cases, repriced at each rate; reserve below strike in all cells. The legacy `terminal_floor` API key is retained for compatibility and documented as a conditional reserve projection if y differs from r, not a guaranteed floor. No such off-rate projection is presented as a floor in the notebook. |
| NB03-F002 Medium | Remediated | Greek bridge for 4 paths × 3 strategies × 2 horizons, option P&L reconciliation, realized volatility, IV at horizon, same-spot flat-IV counterfactual and corrected captions. Minimum NAV measured after entry; not necessarily maximum-drawdown trough. Dynamic financed delta replication is optional and deferred. |
| NB03-F003 Medium | Remediated | Fixed IV 25%; RV 20/25/30% at drift 3/6%, 40,000 common shocks each, analytic values independently integrated. The conclusion changes sign at 30% RV under 6% drift. NB01's positive gap is explicitly contrasted. |
| NB03-F004 Medium | Remediated | 42/43 exact seeded mutants failed candidate tests initially; L06 geometric interpolation test then failed the remaining mutant. 157 candidate tests and 2,946 independent cases pass. |
| NB03-F005 Low | Documented at table | Mid-marked terminal drag excludes stock exit, unlike cash-settled option; not round-trip cost. |
| NB03-F006 Low | Remediated | Historical v0.3.3 package version and pyproject agreed; explicit test. |
| NB03-F007 Low | Remediated | All nine NB03 figures carry synthetic footer; neutral dotted crossing leader, README alt text. |
| NB02-F005 Low | Withdrawn by reviewer | Reviewer acknowledges HTML tables were complete; local display-width improvements retained. |
| Earlier Medium findings | Prior remediation retained | 17 M and 11 S mutants fail; NB01/NB02 notebooks and all 11 figures unchanged on replay. Prior reviewer confirmations remain pending. |

No new runtime dependencies; no private data or source imported. Python 3.12/Windows, dependency licensing and fresh installation, human review and publication gate remain open. No original project modification or publication.
