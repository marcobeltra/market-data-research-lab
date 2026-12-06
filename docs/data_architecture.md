# Synthetic market data infrastructure — Block I

> **Current review status:** a3 native Linux 3.12/3.13 replay verified independently (11/11 native; 267/267 overall), cross-backend equality and complete aggregate replay. a5 reference checks pass; native replay of a5 and Windows remain open. Earlier counts/skip statements below describe historical development runs, not current reviewer status. See [release status](release_status.md).

**Bounded reviewer benchmark (a3, 756 sessions, 6,124 raw records):** median query 0.81 ms SQLite vs 23.80 ms DuckDB; materialization 0.158 vs 5.101 s. The per-query connection and row-wise loading dominate this small workload; no production performance inference. Optimization deferred.


## Purpose and evidence boundary

The shared data package is an independent demonstration of data-engineering and research infrastructure. It is not a reproduction of private collectors, schemas, storage topology or production operations. All inputs are generated locally. The target backend uses DuckDB to create ZSTD-compressed Parquet files partitioned by kind and observation year, then reconstructs a persisted DuckDB table from those files. SQLite is an explicit reference backend for the same logical contract. **The native backend is implemented but not yet executed at this checkpoint**: installation was unavailable in the development environment. Native dependency, round-trip and platform checks are release gates. No automatic backend substitution occurs.

## Design and responsibility boundaries

```text
src/options_lab/data/
  contracts.py   typed observation, identity, normalization and row-level rules
  synthetic.py   independent generic data adapters
  archive.py     raw batch identity, commit boundary, replay and quarantine
  store.py       immutable derived generations, native/reference SQL adapters
  quality.py     cross-record coverage and simple economic diagnostics
  bridge.py      bounded historical snapshots for the existing financial engine
  experiment.py  repeatable integration experiment (not a storage implementation)
  __main__.py    persistent-workspace seed, verify, build and query commands
```

The original finance package is retained; the bridge is the only dependency from the data pipeline to the engine input contract. The original engine is single-currency. Block II adds separate SQL adapters for a USD/EUR long-only ledger and option-chain analytics; macro series remain storage/query demonstrations, not trading signals. See [advanced financial architecture](advanced_financial_architecture.md). The existing engine never receives the unrestricted research database or a future-observation accessor. In-process Python strategy code remains trusted rather than sandboxed.

### Data model

| Field group | Meaning |
|---|---|
| `series`, `kind`, `currency`, `unit` | Stable generic instrument/series identity and unit convention |
| `observation` | ISO date represented by the record |
| `available_at` | Timezone-aware knowledge time, normalized to UTC microseconds |
| `bid`, `ask` or `value` | Finite normalized numeric observation; quote and scalar mutually exclusive |
| Option fields | Underlying series, strike, expiry, right, multiplier and settlement convention |
| `batch`, `row_index` | Content hash of original batch and zero-based row pointer |
| `obs_year` | Derived partition key |

Observation revision key: `(series, observation, available_at)`. Series identity metadata is immutable within this schema. Exact repeats are counted, same-key unequal revisions are quarantined (the first committed observation remains), and genuinely later revisions are retained. The generic synthetic close convention is 16:00 UTC, not an actual exchange calendar. FX is quoted USD per EUR for the example series. Scalar macro observations may arrive after the observation date, with multiple vintages. Rates are decimals; negative rates are allowed. JSON batch serialization rejects non-finite numeric literals before committing; malformed but serializable records can be quarantined. No vendor-specific mappings or empirical data.

### Commit, replay and recovery

1. Serialize a batch canonically and compute SHA-256. These bytes represent the input adapter's records, not an original vendor wire payload.
2. Acquire a local single-writer directory lock. Verify already committed batch hashes, write an immutable batch object and atomically replace the catalog. An identical batch does not add another catalog entry.
3. Replay catalog order, apply row contracts and identity constraints, and retain accepted record lineage, duplicate counts and quarantine reasons. New derived generations are built in a staging directory and moved to a fresh destination after completion.
4. Verify the derived file manifest on store open; if a generation is altered or lost, rebuild it into a new destination from the raw archive. No silent overwrite, fallback or repair of a corrupted canonical archive.
5. A crash before catalog replacement may leave an uncommitted content-addressed object. The next identical ingestion can reuse it after hash verification. The supplied test injects an exception at this boundary, not a physical power failure. A stale writer lock requires inspection and manual removal.

A trusted catalog/manifest hash is necessary to detect replacement of the trust root; the system does not authenticate a maliciously rewritten archive. The current model assumes a local trusted directory, single writer and bounded datasets. It does not claim network-filesystem semantics, multi-process read/write stress resilience, directory-fsync/power-loss durability, or protection against privileged filesystem mutation. Raw ingest is incremental, but validation and materialization replay the archive; no claim of incremental partition compaction or production-scale throughput. File integrity verification occurs at open, not continuously during concurrent mutation.

### Query semantics

`ResearchStore.as_of(cutoff, start, end, series)` uses parameter-bound date and availability predicates and SQL `ROW_NUMBER()` over each series/date to select the latest eligible revision. An exact cutoff is inclusive. A record with a future observation date is excluded even if malformed availability bypassed the row gate. There is no implicit forward fill; the engine bridge requires same-day stock, rate and IV and rejects a missing required factor. Missing option quotes remain visible as an absence and are handled by the engine's existing rules. The explicit `revisions()` method is an audit/research accessor and must not be handed to strategies.

### Quality and financial diagnostics

The row gate covers schema, numeric finiteness, units, identifiers, timezone, close timing, crossed/invalid prices, contract metadata, duplicates and revision conflicts. Separate point-in-time diagnostics test required-factor coverage, option-underlying linkage and conservative executable European zero-dividend USD price bounds. These diagnose, rather than automatically repair or reject, economic violations. They do not prove a full absence of arbitrage across strikes or maturities. That extension belongs to Block II.

## Verification

The saved notebook and `scripts/data_audit.py --backend sqlite` use 84 synthetic sessions and six asset/factor categories. 686 input rows yield 683 accepted revisions, two quarantines and one normalized duplicate. An exact second-batch retry does not commit again. Initial generation: 340 accepted rows. Macro index vintage: absent before publication, 100.00 on first publication, 100.35 after revision. Rebuilt rows including lineage match exactly. Six engine runs compare all 504 daily records, events and holdings with the direct generator, with zero absolute NAV difference. NB01 adds 252 daily rows across three strategies, with exact events/holdings. The eight native/cross-backend pytest cases are skipped in this environment, not passed.

`benchmark_data.py` is a small local diagnostic at 84, 252 and 756 sessions. It separately measures ingest, complete materialization and 40 bounded queries (including connection opening). Timings and bytes are environment-dependent; no comparative or native performance claim is made. A native run is required before reporting Parquet storage or DuckDB performance.

## Reproduction

Use a trusted environment. The existing tested Linux dependency snapshot describes the original financial core, not the new native data extra. DuckDB 1.4.5 is a provisional compatibility target, not a security certification or current-version recommendation. The candidate must complete dependency review and upstream hash verification before publication.

```bash
# target backend (requires native dependency)
python -m pip install -e '.[data,research]'
python -m pytest -q -rs
python scripts/data_audit.py --backend duckdb
python scripts/benchmark_data.py --backend duckdb
python scripts/reproduce.py --backend duckdb
# explicit reference-only replay (no native backend evidence)
python scripts/reproduce.py --backend sqlite
```

Confirm that no native test is skipped when closing the native gate. Compare all normalized rows and lineage across both engines, verify Parquet file headers/partitions, review recovery and execute notebooks with `OPTIONS_LAB_DATA_BACKEND=duckdb`. Reference outputs are visibly labeled until the native replay is complete.

## Persistent workspace example

After installing the package, the operational CLI can keep the raw archive and derived generation outside the repository. Repeat `seed` with identical parameters to verify the idempotent retry; use a distinct workspace for materially different synthetic designs.

```bash
python -m options_lab.data seed demo-work/raw --sessions 84 --batch-size 200
python -m options_lab.data verify demo-work/raw
python -m options_lab.data build demo-work/raw demo-work/generation-1 --backend duckdb
python -m options_lab.data query demo-work/generation-1 --backend duckdb --cutoff 2031-01-06T16:00:00Z --start 2031-01-06 --end 2031-01-06 --series DEMO.EQ
```
The analogous explicit SQLite workflow was tested locally. Use a fresh generation destination for each rebuild. Never point this demonstration at a private or production storage root.
