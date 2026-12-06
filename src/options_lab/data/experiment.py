"""Reproducible, bounded end-to-end research experiment; no external data."""
from datetime import date, timedelta
from pathlib import Path
import pandas as pd
from ..market import weekdays, generate, Option, STOCK, close_time
from ..engine import run, Order, fixed_orders, Execution
from .archive import Archive
from .synthetic import snapshot_rows, auxiliary_rows
from .store import materialize
from .bridge import snapshots_from_store
from .quality import daily_diagnostics


def run_pipeline(root,*,backend):
    root=Path(root)
    days=weekdays(date(2031,1,6),84)
    call=Option('call',105,days[-1],settlement='physical'); put=Option('put',95,days[-1])
    market=generate(days,[call,put],seed=913)
    rows=snapshot_rows(market)+auxiliary_rows(days,seed=811)
    rows.sort(key=lambda r:r['available_at'])
    split=next(i for i,r in enumerate(rows) if r['available_at']>=close_time(days[42]).isoformat())
    archive=Archive(root/'archive')
    first,created=archive.ingest(rows[:split]); assert created
    old=materialize(archive,root/'generation_1',backend=backend)
    second,created=archive.ingest(rows[split:]); assert created
    _,duplicate_created=archive.ingest(rows[split:]); assert not duplicate_created
    # An equal normalized row, an invalid quote, a conflicting same-time revision,
    # and a valid later correction to an old observation are distinct outcomes.
    source=next(r for r in rows if r['series']=='DEMO.EQ')
    correction=dict(source,available_at=(close_time(days[-1])+timedelta(days=1)).isoformat(),bid=80.,ask=81.)
    archive.ingest([source,dict(source,bid=-1),dict(source,ask=source['ask']+1),correction])
    replay=archive.replay()
    current=materialize(archive,root/'generation_2',backend=backend)
    recovered=materialize(archive,root/'recovered',backend=backend)
    assert current.manifest['archive_id']==recovered.manifest['archive_id']
    assert current.inventory()==recovered.inventory()
    for series in sorted({a.observation.series for a in replay.accepted}):
        assert current.revisions(series)==recovered.revisions(series)
        expected=[dict(a.observation.record(),batch=a.batch,row_index=a.row,obs_year=int(a.observation.observation[:4])) for a in replay.accepted if a.observation.series==series]
        assert current.revisions(series)==expected
    persisted=snapshots_from_store(current,days)
    assert persisted==market
    comparisons=[]
    for label,orders in [('Buy & hold',[Order(STOCK,100)]),('Covered call',[Order(STOCK,100),Order(call,-1)]),('Protective put',[Order(STOCK,100),Order(put,1)])]:
        strategy=fixed_orders({days[0]:orders})
        for execution in (Execution(),Execution(frictionless=True)):
            direct=run(market,strategy,execution=execution)
            stored=run(persisted,strategy,execution=execution)
            for k in ('daily','events','holdings'):
                pd.testing.assert_frame_equal(getattr(direct,k),getattr(stored,k),check_exact=True)
            comparisons.append({'strategy':label,'execution':'midpoint' if execution.frictionless else 'bid/ask',
                                'daily_rows':len(stored.daily),'events':len(stored.events),'terminal_nav':float(stored.daily.nav.iloc[-1]),
                                'max_abs_nav_difference':float((stored.daily.nav-direct.daily.nav).abs().max())})
    macro=current.revisions('DEMO.MACRO')[0]
    series='DEMO.MACRO'; day=macro['observation']
    vintages=[]
    for label,cutoff in [('Before release',close_time(date.fromisoformat(day)).isoformat()),('First release',macro['available_at']),('After revision',current.revisions(series)[1]['available_at'])]:
        vals=current.as_of(cutoff,start=day,end=day,series=series)
        vintages.append({'knowledge_cutoff':label,'visible_value':vals[0]['value'] if vals else None,'lineage_batch':vals[0]['batch'][:10] if vals else None})
    diag=daily_diagnostics(current,days)
    return {'backend':backend,'raw_rows':len(rows)+4,'first':old.manifest,'current':current.manifest,
            'rejected':[{'row':x.row,'reason':x.reason} for x in replay.rejected],
            'inventory':[{'kind':a,'records':b,'series':c} for a,b,c in current.inventory()],
            'vintages':vintages,'engine':comparisons,'daily_quality':diag,
            'rebuild_logically_equal':True,'exact_batch_retry_committed':duplicate_created}
