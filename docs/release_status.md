# Release status — 1.0.0

## Current release evidence (7 December 2026)

The portfolio release retains the validated financial implementation, research notebooks and figures from the audited candidate. Changes after that audit are editorial, dependency-file organization and version metadata only. The audited candidate commit was `e2cae38123733e2c7fc12d5726ff70ff58793a45`.

| Check | Result |
|---|---|
| Windows x64, CPython 3.12.7 | Clean upstream binary-wheel installation with hash enforcement |
| DuckDB 1.4.5 / Parquet | Complete native end-to-end reproduction |
| Candidate automated suite | 273 passed, no skips |
| Targeted dynamic mutations | 7/7 deliberately introduced defects detected |
| Notebooks | Five completed; code cells unchanged; one historical Markdown cell subsequently updated |
| Saved results | 128 outputs and 34 figures compared; no substantive regression found; 30 figures pixel-identical, four differences explained by backend labels or small numerical variation |
| Dependency advisory audit | 57 installed distributions; no known vulnerabilities reported after upgrading pip 24.2 to 26.3 on 7 December 2026 |
| Dependency licences | Declared package metadata reviewed; no third-party wheels distributed |
| Git integrity and confidentiality | Six reachable candidate commits and 140 distinct blob/path pairs scanned; no pattern/file-type findings; not a comprehensive IP or security certification |

Windows/Python 3.12 is the documented, hash-locked installation target. In the 7 December 2026 final independent AI-assisted review, the 1.0.0 snapshot was also replayed offline on Linux CPython 3.12.3 with DuckDB 1.4.5, pip 26.3 and the same 56 dependency versions using Linux wheels. The reviewer reported 273 tests passed without skips, 7/7 targeted mutations detected, five notebooks executed and no known vulnerabilities in 57 distributions. The separate oracle suite reported 3,136 passed, one PyArrow-dependent skip and one stale version-literal failure. This does not establish a supported Linux installation lock. The checked-in notebook outputs are the original SQLite synthetic reference snapshot; backend names, platform metadata and last-bit numeric differences need not be byte-identical on replay. Content-addressed synthetic archive and batch identifiers can differ when generated floating-point values differ in their last digits. The project is not certified for live trading. AI-assisted independent reviews are not human certification.

The author approved publication of the aggregate infrastructure metrics and selected all rights reserved for original protected material. This is not an independent contractual determination of external data-provider rights. No original licensed observations or private empirical findings are intentionally distributed. See [rights and use](../LICENSE.txt) and [reproduction](reproducibility.md).

## Historical development evidence

The following record describes the earlier candidate and its then-open gates; it is retained for traceability. The current evidence above supersedes its Windows installation, native replay and advisory status. Reviewer rechecks not actually performed remain unclaimed.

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
