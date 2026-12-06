from dataclasses import replace
from math import exp
import importlib.util
import numpy as np
import pytest
from options_lab.surface import ChainQuote, estimate_forwards, invert_chain, fit_surface, strike_diagnostics, surface_diagnostics, Smile, Surface
from options_lab.advanced_experiment import surface_case
from options_lab.pricing import price


def exact_chain():
    r=.03; spot=100; out=[]
    for t in (.5,1.,2.):
        for k in (80,90,100,110,120):
            for right in ('call','put'):
                v=price(right,spot,k,t,r,.25)
                out.append(ChainQuote(t,k,right,v,v))
    return out,{t:r for t in (.5,1.,2.)}


def test_exact_forward_iv_and_interpolation():
    q,r=exact_chain(); f=estimate_forwards(q,r); p,rejected=invert_chain(q,r,f)
    assert f.consistent.all() and rejected.empty
    np.testing.assert_allclose(f.forward,[100*exp(r[t]*t) for t in f.index],rtol=0,atol=1e-10)
    np.testing.assert_allclose(p.iv,.25,rtol=0,atol=1e-10)
    s=fit_surface(p)
    assert s.iv(.75,0)==pytest.approx(.25)
    assert s.iv(1.5,.01)==pytest.approx(.25)
    d,c=surface_diagnostics(s,r); assert c==0 and d.drop(columns='tau').to_numpy().sum()==0


def test_parity_interval_detects_inconsistent_pair():
    q,r=exact_chain(); q[0]=replace(q[0],bid=q[0].bid+5,ask=q[0].ask+5)
    f=estimate_forwards(q,r); assert not f.loc[.5,'consistent'] and f.loc[.5,'lower']>f.loc[.5,'upper']


def test_duplicate_contract_rejected():
    q,r=exact_chain()
    with pytest.raises(ValueError,match='duplicate'): estimate_forwards(q+[q[0]],r)


def test_invalid_premium_not_silently_clipped():
    q,r=exact_chain(); f=estimate_forwards(q,r)
    idx=next(i for i,x in enumerate(q) if x.tau==.5 and x.strike==80 and x.right=='put')
    q[idx]=replace(q[idx],bid=200,ask=200)
    p,rej=invert_chain(q,r,f)
    assert len(rej)==1 and len(p)==14


def test_strike_diagnostics_nonuniform_weights_and_spread():
    # K middle 90 has weights 2/3 and 1/3 on 80/110, not 1/2.
    d=strike_diagnostics([80,90,110],[20,15,2],[20,15,2],1)
    assert d['mid_butterfly']==1 and d['executable_butterfly']==1
    d=strike_diagnostics([80,90,110],[19,12,1],[21,18,3],1)
    assert d['mid_butterfly']==1 and d['executable_butterfly']==0


def test_vertical_and_calendar_violation():
    d=strike_diagnostics([80,90,100],[25,10,12],[25,10,12],1)
    assert d['executable_slope']==1 and d['executable_monotonic']==1
    s=Surface((Smile(.5,(.08,0,0),-.2,.2),Smile(1.,(.04,0,0),-.2,.2)))
    _,c=surface_diagnostics(s,{.5:.03,1.:.03},nodes=21)
    assert c==21


@pytest.mark.parametrize('t,k',[(.1,0),(3,0),(1,.5),(1,-.5),(float('nan'),0)])
def test_no_extrapolation(t,k):
    s=Surface((Smile(.5,(.02,0,0),-.2,.2),Smile(2.,(.08,0,0),-.1,.1)))
    with pytest.raises(ValueError): s.iv(t,k)


@pytest.mark.parametrize('backend',['sqlite',pytest.param('duckdb',marks=pytest.mark.skipif(importlib.util.find_spec('duckdb') is None,reason='native DuckDB unavailable'))])
def test_noisy_persistent_chain(tmp_path,backend):
    f,p,r,s,c,raw,d,cal,h=surface_case(tmp_path,backend=backend)
    assert len(p)==68 and r.empty and f.consistent.all()
    assert c.error.abs().max()<.001 and h.error.abs().max()<.006
    assert (p.bid_iv<=p.iv).all() and (p.iv<=p.ask_iv).all()
    assert not cal and d.drop(columns='tau').to_numpy().sum()==0
    assert raw.filter(like='executable').to_numpy().sum()==0


def test_inconsistent_forward_not_used_to_calibrate():
    q,r=exact_chain(); q[0]=replace(q[0],bid=q[0].bid+5,ask=q[0].ask+5)
    f=estimate_forwards(q,r); p,rejected=invert_chain(q,r,f)
    assert len(rejected)==5 and .5 not in set(p.tau)


def test_delta_coordinate_with_support():
    from options_lab.surface import delta_slice
    from scipy.special import ndtr
    s=Surface((Smile(.5,(.02,0,0),-.2,.2),Smile(2.,(.08,0,0),-.1,.1)))
    d=delta_slice(s,1.,[.01,.5,.99])
    assert list(d.supported)==[False,True,False]
    assert d.iv.iloc[1]==pytest.approx(.2)
    assert ndtr((-d.k.iloc[1]+.5*.04)/.2)==pytest.approx(.5)
