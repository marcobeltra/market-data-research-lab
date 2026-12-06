# Release status — 1.0.0rc1

The 1.0 presentation candidate is an editorial/metadata update of a5, not a new independent native validation or authorization to publish. Historical test results below refer to their actual versions.

**Not authorized for publication.** Current status overrides historical development observations in other documents. Independent AI-assisted review is not human certification.

## Independent evidence (candidate 0.5.0a3, 2026-12-06)

Claude reported implementation correctness PASS; Block III technical PASS WITH CONDITIONS (2 Medium, 3 Low); native Linux PASS on CPython 3.12 and 3.13 with DuckDB 1.4.5. All 267 candidate tests including 11 native cases passed; complete aggregate replay and cross-backend output parity, independent PyArrow read and tamper detection. Earlier reviewer suite 3,058/3,059, with the sole failure a stale RC1 version literal. 43/43 prior mutations, 7/7 developer mutations, 11/23 new reviewer mutations detected by the candidate before remediation. No separate Block I/II independent review was available; their scope was regressed in this review, not certified exhaustively.

## Remediation status (0.5.0a5)

| Finding | Current disposition |
|---|---|
| BLOCK-III-F001 | NB03 adds three drift rows, Monte Carlo SEs and analytical expected terminal spots; non-matched arithmetic drift explicitly disclosed. Original model and seeds retained. Reviewer recheck pending. |
| BLOCK-III-F002 | Independent component and transition tests, non-flat rate checks, affordability boundary and rejection/abort tests added. All 23 reviewer B mutants detected locally with focused dynamic tests; full native mutation replay pending. |
| BLOCK-III-F003 | Eight attempted rule/window combinations and 1/4/8/32 independent-trial DSR sensitivity shown. Reviewer recheck pending. |
| BLOCK-III-F004 | Bounded benchmark trade-off documented; no performance optimization or claim of production throughput. |
| BLOCK-III-F005 | Current vs historical evidence separated; DuckDB inventoried. |
| NB04-F001 | Four proposed patched native per-target locks assembled from reviewer evidence. No fresh resolution, installation or advisory scan on those combined locks. Open. |
| NB04-F002 | Byte-exact `.gitattributes` inherited from a4; real Windows replay open. |
| NB04-F003/F004 | Drawdown definition and review status documented. |
| NB01-F008 | Partial: prior native Linux/3.12 replay verified independently; current candidate and patched locks still need verification. |
| NB01-F009 | Readability improvement remains nonblocking; no large refactor. |

Local a5 checks: 262 passed / 11 native skips with preinstalled Linux 3.13 dependencies; NB02 and NB03 freshly executed on reference backend. 71/71 executed Block III independent oracle cases pass; 8 native/PyArrow-dependent cases skipped locally. Remaining notebook outputs retained from a3/a4. Native verification of a5, actual Windows execution, combined lock verification and current advisory audit, reviewer closure, human review of claims, rights, privacy, licence selection and explicit authorization remain open. No repository published.
