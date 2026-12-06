from datetime import date, timedelta
from dataclasses import replace
import json
from pathlib import Path
import pytest
import pandas as pd
from options_lab.data.archive import Archive, canonical, digest
from options_lab.data.contracts import normalize
from options_lab.data.synthetic import snapshot_rows, auxiliary_rows
from options_lab.data.store import materialize, ResearchStore
from options_lab.data.bridge import snapshots_from_store
from options_lab.market import weekdays, generate, Option, STOCK, close_time
from options_lab.engine import run, Order, fixed_orders, Execution


def row(**kw):
    return dict(dict(series='DEMO.EQ',kind='equity',currency='USD',unit='currency/share',
                     observation='2030-01-02',available_at='2030-01-02T16:00:00+00:00',bid=99.,ask=101.),**kw)


@pytest.mark.parametrize('bad',[
    {'bid':-1},{'bid':0},{'bid':102},{'ask':'NaN'},{'bid':True},{'ask':None},
    {'available_at':'2030-01-02T16:00:00'}, {'available_at':'2030-01-01T16:00:00Z'},
    {'available_at':'2030-01-02T15:59:59Z'}, {'observation':'2030-02-31'},
    {'unit':'decimal'},{'currency':'usd'},{'series':'bad/path'}, {'kind':'unknown'},
    {'value':100},{'strike':100},{'extra':1}, {'kind':[]}, {'observation':5},
])
def test_quarantine(tmp_path,bad):
    archive=Archive(tmp_path)
    archive.ingest([row(),row(**bad)])
    replay=archive.replay()
    assert len(replay.accepted)==1 and len(replay.rejected)==1
    assert replay.rejected[0].row==1
    assert replay.accepted[0].observation.bid==99


def test_timezone_normalized():
    assert normalize(row(available_at='2030-01-02T17:00:00+01:00'))==normalize(row())


def test_idempotence_and_lineage(tmp_path):
    a=Archive(tmp_path); first,created=a.ingest([row()]); assert created
    assert a.ingest([row()])==(first,False)
    second,_=a.ingest([row(available_at='2030-01-02T17:00:00+01:00'),row(available_at='2030-01-03T16:00:00Z',bid=98.)])
    r=a.replay(); assert r.duplicates==1 and len(r.accepted)==2
    assert [x.batch for x in r.accepted]==[first,second]
    assert a.replay()==r


def test_conflict_and_identity(tmp_path):
    a=Archive(tmp_path); a.ingest([row(),row(bid=98),row(currency='EUR',available_at='2030-01-03T16:00:00Z')]); r=a.replay()
    assert [x.reason for x in r.rejected]==['revision_conflict','series_identity_conflict']
    assert len(r.accepted)==1


def test_raw_tamper_and_missing(tmp_path):
    a=Archive(tmp_path); key,_=a.ingest([row()]); p=tmp_path/'raw'/f'{key}.json'; p.write_bytes(b'changed')
    with pytest.raises(ValueError,match='hash mismatch'): a.replay()
    with pytest.raises(ValueError,match='hash mismatch'): a.ingest([row(bid=98)])
    p.unlink()
    with pytest.raises(FileNotFoundError): a.replay()


def test_catalog_lost(tmp_path):
    a=Archive(tmp_path); a.ingest([row()]); a.index.unlink()
    with pytest.raises(ValueError,match='catalog missing'): a.replay()


def test_writer_lock(tmp_path):
    a=Archive(tmp_path)
    with a.writer():
        with pytest.raises(RuntimeError,match='writer locked'): a.ingest([row()])
    assert a.ingest([row()])[1]


def test_failed_commit_recovery(tmp_path,monkeypatch):
    import options_lab.data.archive as module
    a=Archive(tmp_path); a.ingest([row()]); before=a.replay(); original=module.atomic_write
    def fail_index(path,payload):
        if path==a.index: raise OSError('injected failure before commit')
        original(path,payload)
    monkeypatch.setattr(module,'atomic_write',fail_index)
    batch=[row(observation='2030-01-03',available_at='2030-01-03T16:00:00Z')]
    with pytest.raises(OSError): a.ingest(batch)
    assert a.replay()==before
    monkeypatch.setattr(module,'atomic_write',original)
    assert a.ingest(batch)[1]; assert len(a.replay().accepted)==2


@pytest.fixture(params=['sqlite','duckdb'])
def backend(request):
    if request.param=='duckdb': pytest.importorskip('duckdb')
    return request.param


def test_asof_revisions(tmp_path,backend):
    a=Archive(tmp_path/'raw'); a.ingest([row(),row(available_at='2030-01-04T16:00:00Z',bid=90),row(observation='2030-01-03',available_at='2030-01-03T16:00:00Z')])
    s=materialize(a,tmp_path/'s',backend=backend)
    def lookup(cutoff): return s.as_of(cutoff,start='2030-01-02',end='2030-01-04',series='DEMO.EQ')
    assert lookup('2030-01-02T15:59:59Z')==[]
    early=lookup('2030-01-02T16:00:00Z'); assert len(early)==1 and early[0]['bid']==99
    late=lookup('2030-01-04T16:00:00Z'); assert len(late)==2 and late[0]['bid']==90
    assert lookup('2030-01-03T16:00:00Z')[0]['bid']==99
    assert s.as_of('2030-01-05T16:00:00Z',start='2030-01-02',end='2030-01-04',series="' OR 1=1 --")==[]
    assert len(s.revisions('DEMO.EQ'))==3
    with pytest.raises(ValueError): lookup('2030-01-03T16:00:00')
    if backend=='duckdb':
        paths=list((s.root/'parquet').rglob('*.parquet')); assert paths and all(p.read_bytes()[:4]==b'PAR1' for p in paths)


def test_rebuild_and_corruption(tmp_path,backend):
    a=Archive(tmp_path/'raw'); a.ingest([row(),row(bid=-1)])
    s=materialize(a,tmp_path/'s',backend=backend); old=s.inventory()
    assert s.manifest['rejected']==1 and old==[('equity',1,1)]
    with pytest.raises(FileExistsError): materialize(a,s.root,backend=backend)
    s.path.write_bytes(b'corrupted')
    with pytest.raises(ValueError,match='integrity'): ResearchStore(s.root,backend=backend)
    t=materialize(a,tmp_path/'recovered',backend=backend)
    assert t.inventory()==old and t.manifest['archive_id']==s.manifest['archive_id']


def test_no_implicit_backend(tmp_path):
    a=Archive(tmp_path/'raw'); a.ingest([row()]); s=materialize(a,tmp_path/'s',backend='sqlite')
    with pytest.raises(ValueError): ResearchStore(s.root,backend='duckdb')
    with pytest.raises(ValueError): materialize(a,tmp_path/'x',backend='auto')


def test_engine_roundtrip_and_future_revision(tmp_path,backend):
    days=weekdays(date(2030,1,7),24); call=Option('call',105,days[-1],settlement='physical'); put=Option('put',95,days[-1]); market=generate(days,[call,put])
    rows=snapshot_rows(market)+auxiliary_rows(days); a=Archive(tmp_path/'raw'); a.ingest(rows)
    s=materialize(a,tmp_path/'s',backend=backend); got=snapshots_from_store(s,days)
    assert got==market
    for orders in ([Order(STOCK,100)],[Order(STOCK,100),Order(call,-1)],[Order(STOCK,100),Order(put,1)]):
        strat=fixed_orders({days[0]:orders})
        for execution in (Execution(),Execution(frictionless=True)):
            x,y=run(market,strat,execution=execution),run(got,strat,execution=execution)
            for k in ('daily','events','holdings'): pd.testing.assert_frame_equal(getattr(x,k),getattr(y,k),check_exact=True)
    revision=dict(rows[0],available_at=close_time(days[-1]).isoformat(),bid=80.,ask=81.)
    a.ingest([revision]); t=materialize(a,tmp_path/'new',backend=backend)
    assert snapshots_from_store(t,days)==market
    assert t.as_of(close_time(days[-1]).isoformat(),start=days[0].isoformat(),end=days[0].isoformat(),series='DEMO.EQ')[0]['bid']==80


def test_missing_required_mark(tmp_path,backend):
    days=weekdays(date(2030,1,7),3); rows=snapshot_rows(generate(days)); rows=[r for r in rows if not(r['series']=='DEMO.EQ' and r['observation']==days[1].isoformat())]
    a=Archive(tmp_path/'raw'); a.ingest(rows); s=materialize(a,tmp_path/'s',backend=backend)
    with pytest.raises(ValueError,match='missing'): snapshots_from_store(s,days)


def test_cross_backend_equal_if_installed(tmp_path):
    pytest.importorskip('duckdb')
    days=weekdays(date(2030,1,7),24); a=Archive(tmp_path/'raw'); a.ingest(snapshot_rows(generate(days))+auxiliary_rows(days))
    a1=materialize(a,tmp_path/'sqlite',backend='sqlite'); a2=materialize(a,tmp_path/'duckdb',backend='duckdb')
    assert a1.inventory()==a2.inventory()
    for day in days:
        params=dict(start=days[0].isoformat(),end=day.isoformat()); cutoff=close_time(day).isoformat()
        assert a1.as_of(cutoff,**params)==a2.as_of(cutoff,**params)


def test_economic_diagnostics(tmp_path,backend):
    from options_lab.data.quality import daily_diagnostics
    days=weekdays(date(2030,1,7),3); opt=Option('call',100,days[-1]); rows=snapshot_rows(generate(days,[opt]))
    opt_row=next(r for r in rows if r['kind']=='option')
    a=Archive(tmp_path/'raw'); a.ingest(rows); s=materialize(a,tmp_path/'s',backend=backend)
    assert sum(x['bound_violations'] for x in daily_diagnostics(s,days))==0
    altered=[dict(r,bid=500,ask=501) if r is opt_row else r for r in rows]
    altered=[r for r in altered if not(r['series']=='DEMO.EQ' and r['observation']==days[1].isoformat())]
    b=Archive(tmp_path/'altered'); b.ingest(altered); t=materialize(b,tmp_path/'t',backend=backend)
    d=daily_diagnostics(t,days); assert d[0]['bound_violations']==1 and d[1]['orphan_options']==1 and d[1]['missing_required']==1


def test_older_generation_unchanged(tmp_path,backend):
    a=Archive(tmp_path/'a'); a.ingest([row()]); s=materialize(a,tmp_path/'old',backend=backend)
    first=s.manifest['archive_id']; a.ingest([row(available_at='2030-01-03T16:00:00Z',bid=98)])
    t=materialize(a,tmp_path/'new',backend=backend)
    assert first!=t.manifest['archive_id']; assert len(s.revisions('DEMO.EQ'))==1; assert len(t.revisions('DEMO.EQ'))==2


def test_raw_nonfinite_and_contract_fields(tmp_path):
    a=Archive(tmp_path)
    with pytest.raises(ValueError): a.ingest([row(bid=float('nan'))])
    assert not a.index.exists()
    days=weekdays(date(2030,1,7),3)
    option=next(r for r in snapshot_rows(generate(days,[Option('call',100,days[-1])])) if r['kind']=='option')
    for bad in [dict(option,expiry='2030-01-01'),dict(option,multiplier=True),dict(option,strike=0),dict(option,right='x'),dict(option,underlying=None)]:
        with pytest.raises((ValueError,TypeError)): normalize(bad)


def test_recovery_exact_lineage_and_payload(tmp_path,backend):
    a=Archive(tmp_path/'a'); a.ingest([row(),row(bid=98,available_at='2030-01-03T16:00:00Z')]); s=materialize(a,tmp_path/'s',backend=backend); t=materialize(a,tmp_path/'t',backend=backend)
    expected=[dict(x.observation.record(),batch=x.batch,row_index=x.row,obs_year=2030) for x in a.replay().accepted]
    assert s.revisions('DEMO.EQ')==t.revisions('DEMO.EQ')==expected


def test_operations_cli(tmp_path,capsys):
    from options_lab.data.__main__ import main
    archive=str(tmp_path/'raw'); generation=str(tmp_path/'generation')
    seed=['seed',archive,'--sessions','3','--batch-size','4']
    main(seed); first=json.loads(capsys.readouterr().out)
    main(seed); second=json.loads(capsys.readouterr().out)
    assert first['new_batches']>1 and second['new_batches']==0
    assert first['archive_id']==second['archive_id']
    main(['verify',archive]); assert json.loads(capsys.readouterr().out)['accepted']==first['raw_rows_submitted']
    main(['build',archive,generation,'--backend','sqlite']); assert json.loads(capsys.readouterr().out)['archive_id']==first['archive_id']
    main(['query',generation,'--backend','sqlite','--cutoff','2031-01-06T16:00:00Z','--start','2031-01-06','--end','2031-01-06','--series','DEMO.EQ'])
    assert len(json.loads(capsys.readouterr().out))==1
