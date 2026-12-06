"""Rebuildable research snapshots: DuckDB/Parquet target, SQLite reference.

Backend is mandatory and explicit. There is no silent fallback. The archive is
canonical; SQL stores are immutable derived generations. No network access.
"""
from datetime import date
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
from .archive import canonical, digest
from .contracts import FIELDS, utc_text, Observation, SCHEMA_VERSION

COLUMNS=FIELDS+('batch','row_index','obs_year')
TYPES={'bid':'DOUBLE','ask':'DOUBLE','value':'DOUBLE','strike':'DOUBLE',
       'multiplier':'INTEGER','row_index':'INTEGER','obs_year':'INTEGER'}
DDL='CREATE TABLE observations ('+', '.join(f'"{c}" {TYPES.get(c,"VARCHAR")}' for c in COLUMNS)+')'
INSERT='INSERT INTO observations VALUES ('+','.join('?' for _ in COLUMNS)+')'
SELECT=', '.join(f'"{c}"' for c in COLUMNS)


def connection(path,backend,readonly=False):
    if backend=='sqlite':
        if readonly:
            return sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
        return sqlite3.connect(path)
    if backend=='duckdb':
        try:
            import duckdb
        except ImportError as exc:
            raise RuntimeError('DuckDB not installed; install the data extra explicitly') from exc
        return duckdb.connect(str(path),read_only=readonly,config={'autoload_known_extensions':'false','autoinstall_known_extensions':'false','threads':'1'})
    raise ValueError('unknown backend')


def files(root):
    return {p.relative_to(root).as_posix():digest(p.read_bytes()) for p in sorted(root.rglob('*')) if p.is_file() and p.name!='manifest.json'}


def sql_literal(path):
    return "'"+str(path).replace("'","''")+"'"


def materialize(archive, target, *, backend):
    if backend not in {'sqlite','duckdb'}:
        raise ValueError('unknown backend')
    target=Path(target)
    if target.exists():
        raise FileExistsError('derived generation exists; choose a fresh target')
    target.parent.mkdir(parents=True,exist_ok=True)
    replay=archive.replay()
    stage=Path(tempfile.mkdtemp(prefix='.generation-',dir=target.parent))
    db=stage/('research.duckdb' if backend=='duckdb' else 'reference.sqlite')
    try:
        con=connection(db,backend)
        try:
            con.execute('BEGIN TRANSACTION')
            con.execute(DDL)
            rows=[tuple(getattr(a.observation,c) for c in FIELDS)+(a.batch,a.row,int(a.observation.observation[:4])) for a in replay.accepted]
            if rows:
                con.executemany(INSERT,rows)
            if backend=='duckdb' and rows:
                destination=sql_literal(stage/'parquet')
                con.execute(f'COPY (SELECT * FROM observations ORDER BY series, observation, available_at) TO {destination} (FORMAT PARQUET, PARTITION_BY (kind, obs_year), COMPRESSION ZSTD)')
                # Parquet is a real interchange layer; rebuild SQL table from files.
                pattern=sql_literal(stage/'parquet'/'**'/'*.parquet')
                con.execute('DROP TABLE observations')
                con.execute(DDL)
                con.execute(f'INSERT INTO observations SELECT {SELECT} FROM read_parquet({pattern}, hive_partitioning=true)')
            con.execute('CREATE UNIQUE INDEX revision_key ON observations(series, observation, available_at)')
            if con.execute('SELECT COUNT(*) FROM observations').fetchone()[0]!=len(rows):
                raise RuntimeError('materialization count mismatch')
            con.commit()
        finally:
            con.close()
        (stage/'quarantine.json').write_bytes(canonical([{'batch':x.batch,'row':x.row,'reason':x.reason} for x in replay.rejected]))
        manifest={'schema_version':SCHEMA_VERSION,'backend':backend,'archive_id':replay.archive_id,
                  'accepted':len(rows),'rejected':len(replay.rejected),'duplicates':replay.duplicates,'files':files(stage)}
        (stage/'manifest.json').write_bytes(canonical(manifest))
        stage.rename(target)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    return ResearchStore(target,backend=backend)


class ResearchStore:
    def __init__(self,root,*,backend):
        self.root=Path(root); self.backend=backend
        self.manifest=json.loads((self.root/'manifest.json').read_bytes())
        if (self.manifest.get('schema_version')!=SCHEMA_VERSION or self.manifest.get('backend')!=backend
                or self.manifest.get('files')!=files(self.root)):
            raise ValueError('derived generation integrity or backend mismatch')
        self.path=self.root/('research.duckdb' if backend=='duckdb' else 'reference.sqlite')

    def _query(self,sql,params=()):
        con=connection(self.path,self.backend,readonly=True)
        try:
            return con.execute(sql,params).fetchall()
        finally:
            con.close()

    def as_of(self, cutoff, *, start, end, series=None):
        """One latest eligible revision per series and observation date.

        Observation day and knowledge time are independent predicates. No fill.
        Returns full lineage plus the contract. Cutoff is timezone-aware UTC.
        """
        cutoff=utc_text(cutoff)
        start=date.fromisoformat(start).isoformat(); end=date.fromisoformat(end).isoformat()
        if start>end:
            raise ValueError('reversed window')
        where='observation BETWEEN ? AND ? AND available_at <= ? AND observation <= ?'
        params=[start,end,cutoff,cutoff[:10]]
        if series is not None:
            where+=' AND series = ?'; params.append(series)
        sql=f'''SELECT {SELECT} FROM (
            SELECT {SELECT}, ROW_NUMBER() OVER (PARTITION BY series, observation ORDER BY available_at DESC) AS revision_rank
            FROM observations WHERE {where}
        ) ranked WHERE revision_rank=1 ORDER BY observation, series'''
        return [dict(zip(COLUMNS,row)) for row in self._query(sql,params)]

    def inventory(self):
        return self._query('SELECT kind, COUNT(*), COUNT(DISTINCT series) FROM observations GROUP BY kind ORDER BY kind')

    def revisions(self,series):
        """Explicit research/audit access, never pass into strategy callbacks."""
        return [dict(zip(COLUMNS,row)) for row in self._query(f'SELECT {SELECT} FROM observations WHERE series=? ORDER BY observation,available_at',(series,))]
