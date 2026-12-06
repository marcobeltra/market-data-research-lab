# Current reproducibility status — 1.0.0rc1

The 1.0 presentation candidate retains a5 computations and outputs. The evidence below is version-specific; the proposed native locks and outstanding platform checks are unchanged.

Independent Block III review of a3 completed the Linux native gate on 3.12 and 3.13 (DuckDB 1.4.5, 267 tests, all 11 native cases, uninterrupted aggregate replay). See [release status](release_status.md). This is evidence for a3, not an executed patched environment for a5. Local a5 validation uses the installed Linux 3.13 reference environment (262 passed, 11 native skips). NB02/NB03 re-executed; other notebooks retain previously executed outputs. Windows has not been run.

## Proposed native locks

Four target-specific files in `locks/` combine the native reviewer locks and the four corrected package blocks from the RC1 patched lock. They are **proposals**, not freshly resolved or installed locks. They retain source index hashes reported by the reviewer, not attestations. The old RC1 snapshot and proposed reference lock are historical. Re-resolve and independently check all target wheels and their advisories before use; obtain a trusted wheelhouse and enforce binary-only and hash verification, then install offline:

```bash
python -m pip install --no-index --find-links /path/to/verified-wheelhouse --only-binary=:all: --require-hashes -r locks/proposed_native_linux_py313.txt
python scripts/verify_snapshot.py
python scripts/reproduce.py --backend duckdb
```

Run on a disposable working copy. Bootstrap pip from trusted artifacts; no third-party wheels shipped. Do not treat lock assembly as an advisory audit or guarantee of availability. Real Windows and a5 native verification are still gates.

## Historical development record (superseded for current status)

# Block I extension note

For the data package use the explicit `--backend sqlite` reference or `--backend duckdb` native target. `scripts/reproduce.py` now requires this argument and runs the additional data audit and notebook. The existing 53-distribution snapshot describes RC1, not the new native dependency. Install `.[data,research]` only in a trusted environment after checking the new dependency. Native execution is pending, and no new hash-locked wheel distribution is asserted. See [data architecture](data_architecture.md).

---

# Reproducibility, dependencies and distribution boundary

## Tested environment

The v0.4.0rc1 development replay used Linux CPython 3.13.5, 53 exact package versions listed in `requirements-tested-linux-py313.txt`, and an isolated local copy of installed packages. The copied Matplotlib initializer had an appended environment-specific modification. The original prefix matched the length and SHA-256 declared by its local installed RECORD; restoring that prefix in the separate environment enabled normal Matplotlib import without the sandbox helper. No such modification, environment helper, binary package or virtual environment is shipped. This is not proof of upstream authenticity or a freshly downloaded wheel installation.

A local RECORD audit matched 14,255 hashed entries across the 53 distributions, with no missing or mismatched hashed files; 1,276 un-hashed entries were not integrity-verified. `pip check` passed. The [inventory](dependency_inventory.csv) records version, license metadata, observed notice paths and file counts. It is not a complete legal or vulnerability audit. The notice paths are relative to the installed distributions, not bundled files in this repository. Matplotlib and compiled scientific wheels include additional fonts/native libraries and their notices; review their upstream artifacts and redistribution obligations separately if packaging them. No third-party wheel or font file is redistributed here.

## Reproduction

The old version snapshot is historical only; use the proposed patched RC1 lock only after trusted artifact and advisory checks. Extended replay and native lock remain pending. Do not mix the version snapshot with an unrelated environment. For historical RC1 the original runner took no arguments; in Block I run `python scripts/verify_snapshot.py` before replay and choose `python scripts/reproduce.py --backend sqlite` or `--backend duckdb` on a working copy. The latter runs source-hash validation, pip consistency, all candidate tests, three mathematical audits and three fresh notebooks. It sets an Agg backend and single-thread BLAS settings, and each notebook runner uses temporary config/runtime directories. It does not sandbox arbitrary notebook code; inspect before running. Execute in a separate OS-level environment without external network if required. The development replay used a Linux network namespace containing loopback only.

For an offline wheel installation after obtaining a verified platform-specific lock and wheelhouse, the intended procedure is `python -m pip install --no-index --find-links <wheelhouse> --require-hashes -r <verified-lock>`. Neither that wheelhouse nor a cryptographic wheel lock is included. The installed RECORD hashes are **not** substitute wheel hashes. Platform markers and platform-dependent dependencies must be resolved separately, including Windows-specific packages.

## Open publication gates

- Clean installation from upstream wheels with SHA-256 distribution lock for each supported OS/interpreter; run the suite and three notebooks on Python 3.12 and Windows, comparing values, not necessarily PNG compression bytes.
- Obtain current vulnerability advisory results (e.g. pip-audit with a trusted database) and evaluate applicable findings; no current advisory scan was possible in the offline development environment.
- Confirm notices, transitive/bundled native-library obligations and rights of use. No grant of rights in the demonstration is made here; dependency licenses retain their terms.
- Independent NB04 reviewer confirmation, author review of all public claims, privacy/IP review and explicit release authorization.

These gates are not waived by a successful Linux test run.

The local demonstration wheel (pure-Python, `py3-none-any`) was built offline using installed setuptools, then installed without resolving dependencies and imported from outside the repository. This smoke check concerns the demonstration package only, not a clean dependency installation. The wheel is intentionally not shipped. The stable manifest includes a separate fingerprint file for all notebook cell sources (Markdown and code), verified independently of saved outputs by `verify_snapshot.py`.

## Block II
The new modules require only existing core dependencies. `scripts/advanced_audit.py --backend sqlite` reports the reference-case cash-flow oracle and surface errors. `scripts/reproduce.py` now includes NB05 and that audit. All native checks remain open, not satisfied by the SQLite reference. No new upstream lock or platform validation is asserted.

Environment caveat: the shared environment's `pip check` found an unrelated MoviePy/Pillow conflict. A separate local virtual environment linked only the installed 53 declared distributions plus pip; `pip check` and all tests/audits passed. Matplotlib's sandbox-appended code was removed only in a local copy after verifying the original prefix against the installed RECORD hash. This is not a trusted upstream wheel installation. The aggregate replay stopped at an intermittent nbclient assertion; each notebook was separately executed successfully in the available environment. No claim of uninterrupted aggregate replay or newly verified supply chain is made.

## Block III
The reproduction runner includes the dynamic audit and targeted mutation script, followed by all five notebooks. No new external dependency was added. The stationary-bootstrap and search seeds are in the package; no original market data is required. Native backend, Windows/Python 3.12 and trusted wheel/advisory verification are still open.

Block III aggregate command was stopped by the host command time limit during the dynamic audit. The preceding stages completed, and the dynamic audit, mutation runner and five fresh notebook runs passed separately. No fresh upstream installation or uninterrupted aggregate run is claimed.

## Independent RC1 review update (2026-12-06)

RC1 independently replayed on Linux Python 3.12 and 3.13 with 157 candidate tests, 3,059 independent cases and 43/43 seeded mutants. Reviewer pip-audit (PyPI/OSV, 14:43 UTC) flagged Pillow 12.3.0, tornado 6.5.6, setuptools 82.0.1 and pytest 9.0.2. Patched versions 13.0.0, 6.6.1, 84.1.0 and 9.0.3 gave identical RC1 outputs; reviewer reported no known advisories for the patched set at that time. The supplied proposed RC1 Linux 3.13 hash lock is unmodified reviewer evidence, excludes DuckDB and is not yet a tested extended-platform lock. Windows wheel resolution was successful for RC1, not Windows execution. Complete locks, fresh install, native replay and current advisory audit remain open. `.gitattributes` preserves byte hashes.
