# Reproducibility — 1.0.0

## Verified target

Windows x64, CPython 3.12.7, pip 26.3 and DuckDB 1.4.5. The 7 December 2026 audit installed the locked wheels from PyPI, verified hashes, ran `pip check`, audited 57 installed distributions and completed the native replay (273 tests, five notebooks, numerical and data audits). The pip bootstrap is separate from the research dependency lock. No wheels or virtual environments are distributed.

## Windows PowerShell

Clone the repository into a disposable working copy, inspect its contents and use a trusted Python 3.12 installation. Execute from its root:

```powershell
py -3.12 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip --isolated --disable-pip-version-check install --index-url https://pypi.org/simple --only-binary=:all: --require-hashes --no-deps -r locks/pip-bootstrap.txt
& $python -m pip --isolated --disable-pip-version-check download --index-url https://pypi.org/simple --only-binary=:all: --require-hashes -r locks/windows-py312.txt -d ..\market-data-wheelhouse
& $python -m pip --isolated --disable-pip-version-check install --no-index --find-links ..\market-data-wheelhouse --only-binary=:all: --require-hashes -r locks/windows-py312.txt
& $python -m pip check
& $python scripts/verify_snapshot.py
& $python scripts/reproduce.py --backend duckdb
& $python scripts/verify_snapshot.py --source-only
```

Stop on any nonzero exit code. This is the documented sequence of the verified installation, with the pip remediation moved before research-package installation. The entire reordered bootstrap sequence was not separately replayed. Use a fresh wheelhouse and environment. The runner imports the package from the working tree; no editable installation is necessary. The scripts do not sandbox arbitrary notebook code. Inspect before execution; use OS-level isolation where required.

Full snapshot hashes validate delivered files before replay. The source-only manifest and notebook-source fingerprints validate invariant content after replay. Generated output bytes may differ from the delivered reference snapshot across backends and systems; compare numerical meaning rather than PNG compression bytes. The release preserves the existing reference snapshot.

## Scope

The previous Linux target locks and development snapshots are not promoted to supported final environments; their historical record remains in Git. Earlier independent native Linux tests were performed on candidate a3. The final independent AI-assisted review also replayed 1.0.0 offline on Linux CPython 3.12.3 with the same dependency versions and native DuckDB; see [release status](release_status.md). This is separate evidence, not a supported Linux lock or a verification of the reordered Windows bootstrap sequence. Other Python versions have not undergone the same final audit. The audited dependency set is a dated observation, not an assurance of future availability or absence of vulnerabilities. Recheck advisories and upstream notices before installation or redistribution. Third-party dependencies retain their own licenses. See [release status](release_status.md) and [rights and use](../LICENSE.txt).
