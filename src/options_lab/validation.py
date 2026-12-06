"""Auditable synthetic known-answer and adversarial experiments (no external data)."""
from dataclasses import replace
from datetime import date, timedelta
from math import exp, log, sqrt, pi
import numpy as np
import pandas as pd
from scipy.integrate import quad
from .market import STOCK, Option, Quote, Snapshot, close_time, weekdays, from_spots, generate
from .engine import run, Order, Execution, fixed_orders
from .pricing import price, greeks, implied_vol, bounds
from .attribution import link


def snapshot_from_records(day, rate, vol, records, *, expected):
    """Strict adapter for iterable (asset, Quote) records, before dict conversion.

    Expected universe is explicit per observation; no guessing missing instruments.
    No normalization, forward filling or deduplication. This is a demo adapter,
    not an external data ingestion or a complete schema validator.
    """
    required=set(expected)
    if STOCK not in required: raise ValueError('expected universe requires stock')
    quotes={}
    for asset,quote in records:
        if asset in quotes: raise ValueError('duplicate instrument observation')
        if asset not in required: raise ValueError('unexpected instrument')
        if not isinstance(quote,Quote): raise ValueError('invalid quote record')
        quotes[asset]=quote
    if required!=set(quotes): raise ValueError('missing expected instrument')
    snapshot=Snapshot(day,rate,vol,quotes)
    for asset in required: snapshot.quote(asset)
    return snapshot


def fault_matrix():
    """Matched clean/corrupt evaluations: actual outcomes, not hand-filled assertions.

    Three distinct baseline inputs are reused across 27 fault-stage cases."""
    days=weekdays(date(2031,3,3),5); option=Option('put',100,days[-1],10)
    market=from_spots(days,[100,101,99,102,98],[option],rate=0.)
    faults=['crossed','negative','nan','infinite','stale','late','missing','duplicate record','duplicate day','zero stock']
    rows=[]
    for fault in faults:
        idx=2; s=market[idx]; records=list(s.quotes.items()); quotes=dict(records)
        q=quotes[option]
        if fault=='crossed': quotes[option]=replace(q,bid=q.ask+1)
        elif fault=='negative': quotes[option]=replace(q,bid=-1)
        elif fault=='nan': quotes[option]=replace(q,bid=float('nan'))
        elif fault=='infinite': quotes[option]=replace(q,ask=float('inf'))
        elif fault=='stale': quotes[option]=replace(q,observation=days[1],available_at=close_time(days[1]))
        elif fault=='late': quotes[option]=replace(q,available_at=q.available_at+timedelta(seconds=1))
        elif fault=='missing': quotes.pop(option)
        elif fault=='zero stock': quotes[STOCK]=replace(quotes[STOCK],bid=0.)
        records_bad=list(quotes.items())
        if fault=='duplicate record': records_bad.append((option,q))
        def check(faulted,stage):
            seq=list(market)
            if stage=='ingestion':
                snapshot_from_records(s.day,s.rate,s.vol,records_bad if faulted else records,expected=[STOCK,option]); return 'accepted',''
            if faulted:
                if fault=='duplicate day': seq[idx]=seq[idx-1]
                else: seq[idx]=Snapshot(s.day,s.rate,s.vol,quotes)
            submission=days[1] if stage=='order' else days[0]
            result=run(seq,fixed_orders({submission:[Order(option,1)]}),capital=3000)
            rejects=result.events.query("event=='reject'")
            fills=result.events.query("event=='fill'")
            if len(rejects)==1 and len(fills)==0 and (result.daily.nav==3000).all():
                return 'rejected order',str(rejects.reason.iloc[0])
            if len(fills)==1 and not len(rejects): return 'accepted',''
            return 'unexpected order outcome',''
        stages=['ingestion'] if fault=='duplicate record' else (['order','held mark'] if fault=='duplicate day' else ['ingestion','order','held mark'])
        for stage in stages:
            outcomes=[]; reasons=[]
            for bad in [False,True]:
                try:
                    outcome,reason=check(bad,stage); outcomes.append(outcome); reasons.append(reason)
                except (ValueError,RuntimeError,ArithmeticError) as e: outcomes.append('aborted'); reasons.append(str(e))
            expected='rejected order' if stage=='order' and fault not in ['duplicate day','zero stock'] else 'aborted'
            rows.append(dict(fault=fault,stage=stage,clean=outcomes[0],injected=outcomes[1],expected=expected,reason=reasons[1],detected=outcomes==['accepted',expected]))
    return pd.DataFrame(rows)


def temporal_experiment():
    days=weekdays(date(2031,4,7),36); o=Option('put',100,days[-1],10)
    market=generate(days,[o],seed=883,rate=0.)
    cut=18
    alternative=tuple(market[:cut])+from_spots(days[cut:],[market[cut-1].spot*(1+.02*(i+1)) for i in range(len(days)-cut)],[o],rate=0.)
    # Genuine adaptive current-close rule: keep 10 shares when spot >= 102.5; otherwise flat. The fixture is chosen to exercise both branches.
    def honest(view,account):
        want=10 if view.spot>=102.5 else 0; delta=want-account.positions.get(STOCK,0)
        return [Order(STOCK,delta)] if delta else []
    full=run(market,honest); prefix=run(market[:cut],honest); changed=run(alternative,honest)
    def common(a,b):
        pd.testing.assert_frame_equal(a.daily.iloc[:cut],b.daily.iloc[:cut],check_exact=True)
        for field in ('events','holdings'):
            x=getattr(a,field); y=getattr(b,field)
            def restrict(z):
                z=z[z.day.isin(days[:cut])]
                if field=='events': z=z[z.event!='unfilled']
                return z.reset_index(drop=True)
            pd.testing.assert_frame_equal(restrict(x),restrict(y),check_exact=True)
        return True
    assert len(prefix.events.query("event=='fill'"))>2  # nontrivial adaptive fixture
    checks=[('Honest: truncated history',common(full,prefix)),('Honest: perturbed future',common(full,changed))]
    def prohibited(view,account):
        view.quote_at(STOCK,view.day+timedelta(days=1)); return []
    try: run(market,prohibited); rejected=False
    except ValueError as e: rejected='future observation prohibited' in str(e)
    checks.append(('Future date request rejected',rejected))
    # The caller can still close over future data; engine is not a Python sandbox.
    # At day zero, deliberately choose position based on final spot. Changing only
    # the future reverses the action by choosing the threshold between endpoints.
    threshold=(market[-1].spot+alternative[-1].spot)/2
    assert market[-1].spot!=alternative[-1].spot
    def leaky(seq):
        def strategy(view,account):
            return [Order(STOCK,10)] if view.day==days[0] and seq[-1].spot>threshold else []
        return strategy
    a=run(market,leaky(market)); b=run(alternative,leaky(alternative))
    # Cash/holdings differ even if NAV coincidentally matches.
    mismatch=not a.daily.iloc[:cut].equals(b.daily.iloc[:cut]); checks.append(('External closure leakage detected by prefix test',mismatch))
    return pd.DataFrame(checks,columns=['check','passed']),pd.DataFrame({'honest original':full.daily.cash,'honest perturbed':changed.daily.cash,'leaky original':a.daily.cash,'leaky perturbed':b.daily.cash}).iloc[:cut]


def payoff_oracle(kind,s,k,t,r,v):
    """Discounted terminal payoff integration over a 14-sigma truncated normal.

    Split at payoff kink; independent of analytic BSM implementation.
    Grid intentionally bounded; not an extreme floating-point domain certificate.
    """
    if t==0 or v==0:
        terminal=s*exp(r*t); return exp(-r*t)*max(0,terminal-k if kind=='call' else k-terminal)
    drift=(r-v*v/2)*t; diffusion=v*sqrt(t)
    kink=(log(k/s)-drift)/diffusion
    lower=max(-14.,kink) if kind=='call' else -14.
    upper=14. if kind=='call' else min(14.,kink)
    if lower>=upper: return 0.
    def f(z):
        terminal=s*exp(drift+diffusion*z)
        payoff=max(0.,terminal-k if kind=='call' else k-terminal)
        return payoff*exp(-r*t-z*z/2)/sqrt(2*pi)
    return quad(f,lower,upper,epsabs=1e-10,epsrel=1e-11)[0]


def pricing_grid():
    rows=[]
    for s in (65.,85.,100.,115.,150.):
        for t in (1/365, .25, 1., 3.):
            for v in (.12,.30,.70):
                for r in (-.02,.04):
                    for kind in ('call','put'):
                        k=100.; p=price(kind,s,k,t,r,v); ref=payoff_oracle(kind,s,k,t,r,v)
                        lo,hi=bounds(kind,s,k,t,r); status='identified'; repricing=np.nan; vol_error=np.nan
                        # Tiny time value: root deliberately non-identifiable within price tolerance.
                        if p-lo<=1e-8:
                            try: implied_vol(kind,s,k,t,r,p); status='unexpected root'
                            except ValueError: status='non-identifiable (rejected)'
                        else:
                            try:
                                iv=implied_vol(kind,s,k,t,r,p); repricing=abs(price(kind,s,k,t,r,iv)-p); vol_error=abs(iv-v)
                            except (ValueError,ArithmeticError): status='unexpected rejection'
                        parity=price('call',s,k,t,r,v)-price('put',s,k,t,r,v)-(s-k*exp(-r*t))
                        rows.append(dict(kind=kind,spot=s,tau=t,vol=v,rate=r,premium=p,reference=ref,price_error=abs(p-ref),parity_error=abs(parity),iv_status=status,reprice_error=repricing,iv_error=vol_error))
    return pd.DataFrame(rows)


def greek_grid():
    rows=[]
    for kind in ('call','put'):
        for s in (85.,100.,115.):
            for t in (.25,1.,3.):
                v=.30; r=.025; k=100.
                g=greeks(kind,s,k,t,r,v); h=.015; dv=1e-5; dt=1e-5
                f=lambda x,y,z:payoff_oracle(kind,x,k,y,r,z)
                base=f(s,t,v)
                ref={'delta':(f(s+h,t,v)-f(s-h,t,v))/(2*h),'gamma':(f(s+h,t,v)-2*base+f(s-h,t,v))/h**2,'vega':(f(s,t,v+dv)-f(s,t,v-dv))/(2*dv),'theta':(f(s,t-dt,v)-f(s,t+dt,v))/(2*dt)}
                for metric,y in ref.items(): rows.append(dict(kind=kind,spot=s,tau=t,metric=metric,analytic=getattr(g,metric),reference=y,abs_error=abs(getattr(g,metric)-y)))
    return pd.DataFrame(rows)


def cash_oracle():
    days=weekdays(date(2031,5,5),4); opt=Option('put',100,days[-1],10,'physical')
    spots=[101.,100.,95.,80.]; mids=[3.,4.,8.,20.]
    market=[Snapshot(d,0.,.25,{STOCK:Quote(d,close_time(d),s,s),opt:Quote(d,close_time(d),p,p)}) for d,s,p in zip(days,spots,mids)]
    result=run(market,fixed_orders({days[0]:[Order(opt,-1)]}),capital=1500.,execution=Execution(frictionless=True))
    # Sell one put for 40, mark liability -40 then -80; assignment pays 1000,
    # receives ten shares worth 800. No interest/fees; no reliance on engine formulas.
    expected_cash=[1500.,1540.,1540.,540.]; expected_nav=[1500.,1500.,1460.,1340.]
    out=pd.DataFrame({'expected_cash':expected_cash,'engine_cash':result.daily.cash.to_numpy(),'expected_nav':expected_nav,'engine_nav':result.daily.nav.to_numpy()},index=days)
    out['nav_error']=out.engine_nav-out.expected_nav; out['cash_error']=out.engine_cash-out.expected_cash
    assert result.events.query("event=='expiry'").stock_delta.iloc[0]==10
    return out


def calendar_boundary_matrix():
    """Paired boundary checks outside the original 27-stage quote matrix."""
    days=weekdays(date(2030,1,10),4)
    m=from_spots(days,[100]*4,rate=0.)
    clean=run(m,fixed_orders({}),capital=1000.)
    damaged=list(m); s=damaged[1]; damaged[1]=Snapshot(s.day,s.rate,s.vol,{})
    try:
        run(damaged,fixed_orders({}),capital=1000.)
        observed='unexpected acceptance'
    except ValueError as exc:
        observed='aborted: '+str(exc)
    rows=[dict(fault='missing stock, empty book',clean='accepted' if len(clean.daily)==4 else 'unexpected',
               injected=observed,detected=observed=='aborted: missing quote' and len(clean.daily)==4)]
    for missing in (False,True):
        option=Option('call',100,days[1]+timedelta(days=1) if missing else days[-1],10)
        market=from_spots(days,[100]*4,[option],rate=0.)
        result=run(market,fixed_orders({days[0]:[Order(option,1)]}),capital=1000.)
        events=result.events.query("event in ['fill','reject']")
        if missing: bad=events.iloc[0]
        else: good=events.iloc[0]
    rows.append(dict(fault='missing in-horizon expiry',clean='accepted' if good.event=='fill' else 'unexpected',
                     injected='rejected: '+str(bad.reason),detected=good.event=='fill' and bad.event=='reject' and bad.reason=='expiry missing from simulation calendar'))
    return pd.DataFrame(rows)


def leakage_counterexamples():
    """Measure detection and misses; this is not an estimate of detector recall.

    The engine is not a sandbox. The harness must control every relevant source
    of future information and actually perturb the decision-driving feature.
    """
    days=weekdays(date(2031,4,7),36); o=Option('put',100,days[-1],10)
    market=generate(days,[o],seed=883,rate=0.)
    cut=18
    alternative=tuple(market[:cut])+from_spots(days[cut:],
        [market[cut-1].spot*(1+.02*(i+1)) for i in range(len(days)-cut)],[o],rate=0.)
    threshold=(market[-1].spot+alternative[-1].spot)/2
    def terminal(source): return source[-1].spot>threshold
    def maximum(source): return max(s.spot for s in source[cut:])>source[cut-1].spot
    def evaluate(path,source,feature):
        def strategy(view,account):
            return [Order(STOCK,10)] if view.day==days[0] and feature(source) else []
        return run(path,strategy)
    def prefix_equal(a,b):
        if not a.daily.iloc[:cut].equals(b.daily.iloc[:cut]): return False
        for field in ('events','holdings'):
            def restrict(x):
                if x.empty: return x.reset_index(drop=True)
                x=x[x.day.isin(days[:cut])]
                if field=='events': x=x[x.event!='unfilled']
                return x.reset_index(drop=True)
            if not restrict(getattr(a,field)).equals(restrict(getattr(b,field))): return False
        return True
    cases=[('Controlled terminal feature',alternative,alternative,terminal,True),
           ('Unperturbed external copy',alternative,market,terminal,False),
           ('Unchanged future maximum feature',alternative,alternative,maximum,False),
           ('Truncation with full-history closure',market[:cut],market,terminal,False)]
    rows=[]
    for name,path,source,feature,expected in cases:
        a=evaluate(market,market,feature); b=evaluate(path,source,feature)
        detected=not prefix_equal(a,b)
        rows.append(dict(case=name,feature_original=feature(market),feature_counterfactual=feature(source),
                         detected=detected,expected_detection=expected))
    return pd.DataFrame(rows)


def quote_coverage_limits():
    """Measure known misses and valid edge cases outside the core fault matrix.

    These are syntactic/temporal checks, not a pricing or feed-provenance audit.
    The close-only convention requires availability at exactly 16:00 UTC.
    """
    from datetime import timezone
    days=weekdays(date(2031,3,3),5); option=Option('put',100,days[-1],10)
    base=from_spots(days,[100,101,99,102,98],[option],rate=0.)
    s=base[1]; q=s.quotes[option]; t=close_time(s.day)
    cases=[('Above hard upper bound','fault',Quote(s.day,t,150.,151.)),
           ('Below model fair value','model discrepancy',Quote(s.day,t,.01,.02)),
           ('Frozen quote with relabelled timestamp','fault',replace(base[0].quotes[option],observation=s.day,available_at=t)),
           ('Zero option bid','valid',Quote(s.day,t,0.,.05)),
           ('Locked quote','valid',Quote(s.day,t,q.mid,q.mid)),
           ('Same instant in UTC+01:00','valid',replace(q,available_at=t.astimezone(timezone(timedelta(hours=1))))),
           ('One second before synthetic close','outside close-only contract',replace(q,available_at=t-timedelta(seconds=1)))]
    rows=[]
    for name,kind,quote in cases:
        seq=list(base); seq[1]=Snapshot(s.day,s.rate,s.vol,{**s.quotes,option:quote})
        result=run(seq,fixed_orders({days[0]:[Order(option,1)]}),capital=3000)
        event=result.events.query("event in ['fill','reject']").iloc[0]
        rows.append(dict(case=name,kind=kind,outcome=event.event,detail=str(event.reason)))
    records=[(STOCK,s.quotes[STOCK]),(option,Quote(s.day,t,2.,2.2)),(option,Quote(s.day,t,9.,9.2))]
    snap=Snapshot(s.day,s.rate,s.vol,dict(records))
    rows.append(dict(case='Duplicates lost before mapping validation',kind='fault',outcome='last wins',detail=f'{snap.quote(option).bid:g}/{snap.quote(option).ask:g}'))
    return pd.DataFrame(rows)
