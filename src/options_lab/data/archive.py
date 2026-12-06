"""Content-addressed raw archive and deterministic quality gate.

Single local writer; atomic manifest replacement is the commit boundary.
Derived SQL/Parquet snapshots are disposable. No automatic repair of corruption.
"""
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import tempfile
from .contracts import normalize, SCHEMA_VERSION, Observation


def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def atomic_write(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        temporary=Path(f.name)
        try:
            f.write(data); f.flush(); os.fsync(f.fileno())
        except BaseException:
            temporary.unlink(missing_ok=True); raise
    try:
        os.replace(temporary,path)
    finally:
        temporary.unlink(missing_ok=True)


@dataclass(frozen=True)
class Accepted:
    observation: Observation
    batch: str
    row: int


@dataclass(frozen=True)
class Rejected:
    batch: str
    row: int
    reason: str


@dataclass(frozen=True)
class Replay:
    accepted: tuple
    rejected: tuple
    duplicates: int
    archive_id: str


class Archive:
    def __init__(self, root):
        self.root=Path(root)
        self.root.mkdir(parents=True,exist_ok=True)
        self.index=self.root/'catalog.json'

    @contextmanager
    def writer(self):
        lock=self.root/'writer.lock'
        try:
            lock.mkdir()
        except FileExistsError as exc:
            raise RuntimeError('writer locked; inspect before manual recovery') from exc
        try:
            yield
        finally:
            lock.rmdir()

    def catalog(self):
        if not self.index.exists():
            if any((self.root/'raw').glob('*.json')):
                raise ValueError('catalog missing with raw batches; manual recovery required')
            return {'schema_version':SCHEMA_VERSION,'batches':[]}
        result=json.loads(self.index.read_bytes())
        batches=result.get('batches')
        if (result.get('schema_version')!=SCHEMA_VERSION or not isinstance(batches,list)
                or any(not isinstance(b,str) or len(b)!=64 or any(c not in '0123456789abcdef' for c in b) for b in batches)
                or len(set(batches))!=len(batches)):
            raise ValueError('invalid catalog')
        return result

    def _batch(self, key):
        path=self.root/'raw'/f'{key}.json'
        payload=path.read_bytes()
        if digest(payload)!=key:
            raise ValueError('raw batch hash mismatch')
        data=json.loads(payload)
        if data.get('schema_version')!=SCHEMA_VERSION or not isinstance(data.get('rows'),list):
            raise ValueError('raw batch schema mismatch')
        return data['rows']

    def ingest(self, rows):
        payload=canonical({'schema_version':SCHEMA_VERSION,'rows':list(rows)})
        key=digest(payload)
        with self.writer():
            index=self.catalog()
            for previous in index['batches']:
                self._batch(previous)
            if key in index['batches']:
                return key,False
            # Create the empty catalog before the first raw object so a crash leaves
            # an uncommitted orphan, not a missing-catalog ambiguity.
            if not self.index.exists():
                atomic_write(self.index,canonical(index))
            path=self.root/'raw'/f'{key}.json'
            if path.exists():
                self._batch(key)
            else:
                atomic_write(path,payload)
            index['batches'].append(key)
            atomic_write(self.index,canonical(index))
            return key,True

    def replay(self):
        index=self.catalog()
        accepted={}; identities={}; rejected=[]; duplicates=0
        for batch in index['batches']:
            for row,raw in enumerate(self._batch(batch)):
                try:
                    obs=normalize(raw)
                    if obs.series in identities and identities[obs.series]!=obs.identity:
                        raise ValueError('series_identity_conflict')
                    if obs.key in accepted:
                        if accepted[obs.key].observation!=obs:
                            raise ValueError('revision_conflict')
                        duplicates+=1; continue
                    identities[obs.series]=obs.identity
                    accepted[obs.key]=Accepted(obs,batch,row)
                except (ValueError,TypeError,KeyError,OverflowError) as exc:
                    rejected.append(Rejected(batch,row,str(exc)))
        return Replay(tuple(sorted(accepted.values(),key=lambda x:x.observation.key)),tuple(rejected),duplicates,digest(canonical(index)))
