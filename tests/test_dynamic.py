import numpy as np
import pandas as pd
import pytest
from options_lab.dynamic import (AllocationRule, allocation_policy, delta_policy, run_policies,
    performance_bridge, exposure_weights, regime_market, paired_regimes, strategy_search, stationary_bootstrap_mean)
from options_lab.leaps import CONTRACT, CAPITAL, scenario_market
from options_lab.engine import Execution, run
from options_lab.market import STOCK, from_spots, weekdays

@pytest.mark.parametrize('bad',[(),(.2,.1,.3),(.1,.1,.3),(.1,.2,1.),(.1,.2,float('nan'))])
def test_invalid_rule(bad):
    with pytest.raises(ValueError): AllocationRule(bad)

@pytest.mark.parametrize('label',['Decline','Decline / rebound','Steady recovery','Rally'])
def test_policies_reconcile(label):
    market=scenario_market(label); runs=run_policies(market,CONTRACT)
    for result in runs.values():
        assert result.daily.cash.min()>=-1e-8
        assert result.daily.reconciliation_error.abs().max()<1e-8
        assert result.daily.lifetime_error.abs().max()<1e-8
        fills=result.events[result.events.event=='fill']; assert (fills.submitted<fills.day).all()
    frame,bridge=performance_bridge(runs['Dynamic reserve'],runs['Passive call'],CONTRACT)
    assert abs(bridge['error'])<1e-8
    np.testing.assert_allclose(frame.exposure+frame.timing+frame.residual,frame.return_difference,atol=1e-15)
    assert bridge['wealth_difference']==pytest.approx(bridge['arithmetic_difference']+bridge['compounding_adjustment'],abs=1e-8)
    if label in ('Steady recovery','Rally'):
        pd.testing.assert_frame_equal(runs['Passive call'].daily,runs['Dynamic reserve'].daily)
    else:
        assert runs['Dynamic reserve'].holdings.query('asset == @STOCK').quantity.max()>0


def test_manual_delayed_tranche():
    days=weekdays(scenario_market('Decline')[0].day,6)
    m=from_spots(days,[100,100,89,85,79,77],(CONTRACT,),rate=0,vols=.25)
    result=run(m,allocation_policy(CONTRACT),capital=CAPITAL,execution=Execution(frictionless=True))
    fills=result.events.query('event == "fill"')
    stock=fills[fills.asset==STOCK]
    budget=int((CAPITAL-fills.iloc[0].price*100)/100)
    assert list(stock.day)==[days[3],days[5]]
    assert list(stock.quantity)==[int(budget*.2),int(budget*.4)-int(budget*.2)]
    assert result.daily.cash.iloc[-1]==pytest.approx(CAPITAL-fills.iloc[0].price*100-stock.iloc[0].quantity*85-stock.iloc[1].quantity*77)


def test_policy_future_perturbation_and_fresh_state():
    a=regime_market(123,periods=30); b=from_spots([s.day for s in a],[s.spot*(1 if i<20 else .5) for i,s in enumerate(a)],(CONTRACT,),rate=.03,vols=.25)
    for factory in (allocation_policy,delta_policy):
        x=run(a,factory(CONTRACT),capital=CAPITAL); y=run(b,factory(CONTRACT),capital=CAPITAL)
        pd.testing.assert_frame_equal(x.daily.iloc[:20],y.daily.iloc[:20],check_exact=False,atol=1e-10)
        z=run(a,factory(CONTRACT),capital=CAPITAL)
        pd.testing.assert_frame_equal(x.daily,z.daily,check_exact=True)


def test_regime_first_transition():
    a=regime_market(123,periods=8); b=regime_market(123,mean_reversion=4.,periods=8)
    dt=(a[1].day-a[0].day).days/365; z=np.random.default_rng(123).standard_normal()
    assert a[1].spot==pytest.approx(100*np.exp((.04-.24**2/2)*dt+.24*np.sqrt(dt)*z))
    assert b[1].spot==pytest.approx(100*np.exp((.04-.24**2/2)*dt+.24*np.sqrt((1-np.exp(-8*dt))/8)*z))


def test_bridge_identical_zero_and_lag():
    m=regime_market(432,periods=20); r=run_policies(m,CONTRACT)
    f,b=performance_bridge(r['Dynamic delta'],r['Dynamic delta'],CONTRACT)
    assert all(v==0 for v in b.values())
    f,b=performance_bridge(r['Dynamic delta'],r['Passive call'],CONTRACT)
    expected=(exposure_weights(r['Dynamic delta'],CONTRACT)-exposure_weights(r['Passive call'],CONTRACT)).shift(1,fill_value=0)
    np.testing.assert_array_equal(f.lagged_delta_gap,expected)


def test_bootstrap_manual_iid_reference():
    x=np.array([1.,2.,3.,5.,8.]); seed=4; reps=50
    rng=np.random.default_rng(seed); idx=rng.integers(len(x),size=reps); sums=x[idx].copy()
    for _ in range(1,len(x)):
        rng.random(reps); sums+=x[rng.integers(len(x),size=reps)]
    res=stationary_bootstrap_mean(x,mean_block=1,replications=reps,seed=seed)
    assert res['se']==pytest.approx((sums/len(x)).std(ddof=1))
    assert stationary_bootstrap_mean(np.ones(10),mean_block=4)['se']==0

@pytest.mark.parametrize('block',[0,11,float('nan')])
def test_bootstrap_rejects_bad_block(block):
    with pytest.raises(ValueError): stationary_bootstrap_mean(np.arange(10),mean_block=block)


def test_search_holdout_not_used_for_selection():
    a,h,x,y=strategy_search(); b,j,z,w=strategy_search(holdout_seed=9302)
    pd.testing.assert_frame_equal(a,b); np.testing.assert_array_equal(x,z)
    assert h['winner']==j['winner']==a.periodic_sr.idxmax()
    assert not np.array_equal(y,w)
    with pytest.raises(ValueError): strategy_search(holdout_seed=9201)


def test_regime_pair_count():
    frame=paired_regimes((123,124),periods=15)
    assert len(frame)==20 and len(frame.groupby(['seed','k','policy']))==20


def test_hedge_nested_grid_and_financing():
    from options_lab.dynamic import discrete_hedge_experiment
    table=discrete_hedge_experiment(paths=512)
    assert (table.min_financing_balance<0).all()
    assert table.rmse.iloc[0]>table.rmse.iloc[-1]
    pd.testing.assert_frame_equal(table,discrete_hedge_experiment(paths=512))
    with pytest.raises(ValueError): discrete_hedge_experiment(steps=(3,))


def test_hedge_one_interval_manual():
    from scipy.special import ndtr
    from options_lab.pricing import price
    from options_lab.dynamic import discrete_hedge_experiment
    seed=37; paths=12
    st=100*np.exp((.03-.25**2/2)*2+.25*np.sqrt(2)*np.random.default_rng(seed).standard_normal(paths))
    delta=ndtr((.03+.25**2/2)*2/(.25*np.sqrt(2)))
    error=(price('call',100,100,2,.03,.25)-delta*100)*np.exp(.06)+delta*st-np.maximum(st-100,0)
    result=discrete_hedge_experiment(seed=seed,paths=paths,finest=1,steps=(1,)).iloc[0]
    assert result.rmse==pytest.approx(np.sqrt(np.mean(error**2)))
    assert result.mean_error==pytest.approx(error.mean())


def test_delta_initial_decision():
    from options_lab.pricing import greeks
    m=regime_market(123,periods=10); r=run(m,delta_policy(CONTRACT,rebalance_every=5),capital=CAPITAL)
    first=r.events.query('event == "fill"').iloc[0]
    assert first.day==m[1].day and first.submitted==m[0].day
    assert first.quantity==round(100*greeks('call',m[0].spot,CONTRACT.strike,CONTRACT.tau(m[0].day),m[0].rate,m[0].vol).delta)


def test_cash_bridge_arithmetic_components():
    r=run_policies(scenario_market('Decline / rebound'),CONTRACT)
    frame,b=performance_bridge(r['Dynamic reserve'],r['Passive call'],CONTRACT)
    assert sum(b['arithmetic_'+k] for k in ('exposure','timing','residual'))==pytest.approx(b['arithmetic_difference'])
    assert b['wealth_difference']==pytest.approx(sum(b['arithmetic_'+k] for k in ('exposure','timing','residual'))+b['compounding_adjustment'])


def test_cash_oracle_and_storage_reference(tmp_path):
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
    from dynamic_audit import cash_oracle,persisted_policy_audit
    market=scenario_market('Decline / rebound'); execution=Execution()
    result=run_policies(market,CONTRACT)['Dynamic reserve']
    audit=cash_oracle(market,result,CONTRACT,execution)
    assert audit.nav_error.abs().max()<1e-8
    assert persisted_policy_audit(tmp_path,'sqlite')['max_nav_difference']==0


def test_storage_native(tmp_path):
    pytest.importorskip('duckdb')
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
    from dynamic_audit import persisted_policy_audit
    assert persisted_policy_audit(tmp_path,'duckdb')['max_nav_difference']==0


def test_bootstrap_dependent_reference():
    x=np.arange(12.)**2; seed=81; reps=40; n=len(x); block=4
    rng=np.random.default_rng(seed)
    indices=np.empty((reps,n),dtype=int); indices[:,0]=rng.integers(n,size=reps)
    for t in range(1,n):
        u=rng.random(reps); fresh=rng.integers(n,size=reps)
        for p in range(reps):
            indices[p,t]=fresh[p] if u[p]<1/block else (indices[p,t-1]+1)%n
    means=x[indices].mean(axis=1)
    result=stationary_bootstrap_mean(x,mean_block=block,replications=reps,seed=seed)
    assert result['se']==pytest.approx(means.std(ddof=1))
    assert result['low']==pytest.approx(np.quantile(means,.025))


def test_hedge_two_intervals_manual():
    from scipy.special import ndtr
    from options_lab.pricing import price
    from options_lab.dynamic import discrete_hedge_experiment
    seed=37; paths=12
    zs=np.random.default_rng(seed).standard_normal((paths,2))
    s1=100*np.exp(.03-.25**2/2+.25*zs[:,0]); st=s1*np.exp(.03-.25**2/2+.25*zs[:,1])
    d0=ndtr((.03+.25**2/2)*2/(.25*np.sqrt(2)))
    d1=ndtr((np.log(s1/100)+.03+.25**2/2)/.25)
    cash=(price('call',100,100,2,.03,.25)-100*d0)*np.exp(.03)+(d0-d1)*s1
    error=cash*np.exp(.03)+d1*st-np.maximum(st-100,0)
    result=discrete_hedge_experiment(seed=seed,paths=paths,finest=2,steps=(2,)).iloc[0]
    assert result.rmse==pytest.approx(np.sqrt(np.mean(error**2)))


def test_rule_immutable_tuple():
    thresholds=[.1,.2,.3]; rule=AllocationRule(thresholds)
    thresholds[0]=.9
    assert rule.thresholds==(.1,.2,.3)


def test_ar1_exact_mean_variance():
    from options_lab.dynamic import ar1_bootstrap_calibration
    r=ar1_bootstrap_calibration(samples=8,periods=12,replications=30,blocks=(1,4))
    assert r.query('phi==0').exact_se.iloc[0]==pytest.approx(1/np.sqrt(12))
    covariance=.35**np.abs(np.arange(12)[:,None]-np.arange(12)[None,:])
    assert r.query('phi>0').exact_se.iloc[0]==pytest.approx(np.sqrt(covariance.sum())/12)
    assert (r.coverage.between(0,1)).all()

# Component oracles: a balanced residual alone cannot validate exposure or timing.
def test_bridge_component_oracle_variable_rates():
    from scipy.special import ndtr
    days=weekdays(regime_market(123,periods=8)[0].day,9)
    spots=[100,99,89,85,79,77,85,95,101]
    rates=[.01,.04,.02,.07,.03,.01,.06,.02,.05]
    m=tuple(from_spots([d],[s],(CONTRACT,),rate=r,vols=.25)[0] for d,s,r in zip(days,spots,rates))
    results=run_policies(m,CONTRACT)
    a,b=results['Dynamic reserve'],results['Passive call']
    def weights(result):
        ans=[]
        for d,row in result.daily.iterrows():
            h=result.holdings[result.holdings.day==d]
            q=h.loc[h.asset==STOCK,'quantity'].sum()
            c=h.loc[h.asset==CONTRACT.label,'quantity'].sum()
            t=(CONTRACT.expiry-d).days/365
            delta=ndtr((np.log(row.spot/CONTRACT.strike)+(row.rate+.25**2/2)*t)/(.25*np.sqrt(t)))
            ans.append((q+c*CONTRACT.multiplier*delta)*row.spot/row.nav)
        return np.array(ans)
    wa,wb=weights(a),weights(b)
    np.testing.assert_allclose(exposure_weights(a,CONTRACT),wa,atol=1e-13)
    np.testing.assert_allclose(exposure_weights(b,CONTRACT),wb,atol=1e-13)
    g=np.r_[0.,(wa-wb)[:-1]]
    x=np.r_[0.,[spots[i]/spots[i-1]-1-np.expm1(rates[i-1]*(days[i]-days[i-1]).days/365) for i in range(1,len(days))]]
    avg=np.mean(g[1:]); frame,total=performance_bridge(a,b,CONTRACT)
    for key,expected in [('lagged_delta_gap',g),('spot_excess',x),('exposure',avg*x),('timing',(g-avg)*x)]:
        np.testing.assert_allclose(frame[key],expected,atol=1e-13)
    for key in ('exposure','timing'):
        expected=sum(CAPITAL*frame[key].iloc[i]*np.prod(1+a.daily.return_.iloc[:i])*np.prod(1+b.daily.return_.iloc[i+1:]) for i in range(len(days)))
        assert total[key]==pytest.approx(expected,abs=1e-9)
    static=results['Static delta'].events.query('event == "fill"').iloc[0]
    t=(CONTRACT.expiry-days[0]).days/365
    assert static.quantity==round(CONTRACT.multiplier*ndtr((np.log(spots[0]/CONTRACT.strike)+(rates[0]+.25**2/2)*t)/(.25*np.sqrt(t))))


def test_ou_full_transition():
    from math import exp,sqrt,log
    k=4.;rv=.24;drift=-.08;seed=127
    m=regime_market(seed,mean_reversion=k,drift=drift,periods=13)
    z=np.random.default_rng(seed).standard_normal(len(m)-1)
    # Closed-form convolution of independent shocks, not the recursive implementation.
    for i in range(1,len(m)):
        T=(m[i].day-m[0].day).days/365
        noise=sum(rv*sqrt((1-exp(-2*k*(m[j+1].day-m[j].day).days/365))/(2*k))*z[j]*exp(-k*(m[i].day-m[j+1].day).days/365) for j in range(i))
        assert log(m[i].spot/100)==pytest.approx((drift-rv**2/2)*T+noise,abs=1e-13)


def test_search_dsr_and_lagged_cash_hurdle(monkeypatch):
    import options_lab.dynamic as d
    from options_lab.statistics import deflated_sharpe
    original=d.regime_market
    def variable(seed,**kwargs):
        m=original(seed,**kwargs)
        return tuple(from_spots([s.day],[s.spot],(CONTRACT,),rate=.01+.02*(i%4),vols=s.vol)[0] for i,s in enumerate(m))
    monkeypatch.setattr(d,'regime_market',variable)
    table,h,x,y=d.strategy_search(periods=30)
    rule=d.AllocationRule(((.04,.08,.12),(.08,.14,.20),(.12,.20,.28),(.16,.24,.32))[h['winner']])
    m=variable(9201,mean_reversion=0.,periods=30)
    r=run(m,allocation_policy(CONTRACT,rule),capital=d.REGIME_CAPITAL).daily
    expected=np.array([r.return_.iloc[i]-np.expm1(m[i-1].rate*(m[i].day-m[i-1].day).days/365) for i in range(1,len(m))])
    np.testing.assert_allclose(x,expected,atol=1e-14)
    n=len(expected);sd=np.sqrt((n-1)/(n*(n-3)))
    assert table.loc[table.rule==h['winner'],'dsr_iid_reference'].iloc[0]==pytest.approx(deflated_sharpe(expected,4,sd)[0],abs=1e-12)


def test_affordability_threshold_and_mid_budget():
    from options_lab.engine import AccountView
    from options_lab.dynamic import _affordable
    days=weekdays(regime_market(123,periods=8)[0].day,3)
    m=from_spots(days,[100,100,75],(CONTRACT,),stock_half_spread=1.,rate=0.)
    assert _affordable(m[1],AccountView(102.,{}),Execution(stock_fee=2.))==0
    # Exactly 25% drawdown, budget fixed at midpoint, not ask.
    policy=allocation_policy(CONTRACT,AllocationRule((.25,),(.5,)),execution=Execution(frictionless=True))
    assert policy(m[0],AccountView(1000.,{}))[0].asset==CONTRACT
    assert policy(m[1],AccountView(1000.,{CONTRACT:1}))==[]
    assert policy(m[2],AccountView(1000.,{CONTRACT:1}))[0].quantity==5


def test_initial_rejection_aborts(monkeypatch):
    import options_lab.dynamic as d
    monkeypatch.setattr(d,'REGIME_CAPITAL',1.)
    with pytest.raises(RuntimeError,match='initial order not filled'):
        d.paired_regimes((123,),periods=8)
    with pytest.raises(RuntimeError,match='initial call order not filled'):
        d.strategy_search(periods=8)


def test_ar1_innovation_scale(monkeypatch):
    import options_lab.dynamic as d
    seen=[]
    def capture(values,**kwargs):
        seen.append(np.array(values));return {'low':-1.,'high':1.,'se':1.}
    monkeypatch.setattr(d,'stationary_bootstrap_mean',capture)
    d.ar1_bootstrap_calibration(seed=71,samples=3,periods=6,replications=5,phis=(.35,),blocks=(1,))
    z=np.random.default_rng(71).normal(size=(3,6))
    expected=np.array([[.35**t*row[0]+np.sqrt(1-.35**2)*sum(.35**(t-j)*row[j] for j in range(1,t+1)) for t in range(6)] for row in z])
    np.testing.assert_allclose(seen,expected,atol=1e-14)
