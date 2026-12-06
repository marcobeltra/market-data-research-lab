from math import exp, sqrt, log, pi
import numpy as np
import pytest
from scipy.integrate import quad
from options_lab.leaps import (Substitution, STRATEGIES, SCENARIOS, ENTRY, EXPIRY, OBSERVATION, CAPITAL,
    scenario_runs, scenario_summary, terminal_experiment, expected_terminal_wealth)


def oracle_call(spot=100.,strike=100.,t=2.,r=.03,sigma=.25):
    # Discounted expectation, with the payoff kink split out analytically.
    z=(log(strike/spot)-(r-sigma*sigma/2)*t)/(sigma*sqrt(t))
    return exp(-r*t)*quad(lambda x: (spot*exp((r-sigma*sigma/2)*t+sigma*sqrt(t)*x)-strike)*exp(-x*x/2)/sqrt(2*pi),z,14,epsabs=1e-10)[0]

@pytest.mark.parametrize('vol',[.15,.25,.40])
@pytest.mark.parametrize('t',[1.,2.,3.])
def test_parity_and_reserve(vol,t):
    m=Substitution(volatility=vol,maturity=t)
    assert m.call == pytest.approx(oracle_call(t=t,sigma=vol),abs=1e-9)
    assert m.decomposition()['reserve_shortfall_vs_strike_bond']==pytest.approx(m.put,abs=1e-10)
    s=np.array([0.,60.,100.,180.]); w=m.wealth(s)
    assert np.allclose(w[:,1],np.maximum(s,m.strike)-m.put*exp(m.rate*t),atol=1e-10,rtol=0)
    assert np.allclose(w[:,2],m.delta*s+(1-m.delta)*m.spot*exp(m.rate*t),atol=1e-10,rtol=0)

@pytest.mark.parametrize('y',[0.,.03,.06])
def test_yield_distinct(y):
    m=Substitution(yield_=y)
    assert m.call==Substitution().call
    assert m.wealth(0)[1]==pytest.approx((100-oracle_call())*exp(y*2),abs=1e-9)

@pytest.fixture(scope='module')
def runs(): return scenario_runs()

@pytest.mark.parametrize('scenario',list(SCENARIOS))
@pytest.mark.parametrize('mode',['midpoint','bid/ask'])
def test_engine_terminal_oracle(runs,scenario,mode):
    # Independent cash flows: initial cash accrued for three days before entry;
    # then no trade until expiry, so exact cash compounding and payoff.
    initial=CAPITAL*exp(.03*(ENTRY-OBSERVATION).days/365)
    growth=exp(.03*(EXPIRY-ENTRY).days/365)
    st=SCENARIOS[scenario][0][-1]; c=oracle_call()
    # Delta oracle from finite difference of quadrature, not engine Greeks.
    d=(oracle_call(spot=100.001)-oracle_call(spot=99.999))/.002
    q=round(100*d)
    stock_cost=100. if mode=='midpoint' else 100.04
    option_cost=c if mode=='midpoint' else c+.08
    stock_fee=0. if mode=='midpoint' else .005
    option_fee=0. if mode=='midpoint' else .65
    expected=[(initial-100*(stock_cost+stock_fee))*growth+100*st,
              (initial-100*option_cost-option_fee)*growth+100*max(st-100.,0.),
              (initial-q*(stock_cost+stock_fee))*growth+q*st]
    for label,value in zip(STRATEGIES,expected):
        result=runs[scenario,label,mode]
        assert result.daily.nav.iloc[-1]==pytest.approx(value,abs=2e-8,rel=0)
        assert result.daily.cash.min()>=0
        assert result.daily.lifetime_error.abs().max()<1e-7
        assert len(result.events[result.events.event=='fill'])==1
        if label==STRATEGIES[1]:
            assert len(result.events[result.events.event=='expiry'])==1
            assert result.daily.position_value.iloc[-1]==0


def test_path_endpoint_invariance(runs):
    for label in STRATEGIES:
        a=runs['Decline / rebound',label,'bid/ask'].daily.nav
        b=runs['Steady recovery',label,'bid/ask'].daily.nav
        assert a.iloc[-1]==pytest.approx(b.iloc[-1],abs=1e-8)
        assert not np.allclose(a,b)
    assert (scenario_summary(runs).terminal_cost_drag>0).all()


def test_risk_neutral_expectation():
    m=Substitution()
    assert np.allclose(expected_terminal_wealth(m,m.rate),m.spot*exp(m.rate*m.maturity),atol=1e-10,rtol=0)

@pytest.mark.parametrize('drift',[.03,.06])
def test_monte_carlo_reference(drift):
    table,w=terminal_experiment(drift=drift)
    assert np.all(np.abs(table['mean']-table.analytic_mean)<4*table.mean_se)
    assert np.all(np.abs(table.mean_diff_equity-table.analytic_diff)<=4*table.diff_se+1e-10)
    assert np.array_equal(w,terminal_experiment(drift=drift)[1])

@pytest.mark.parametrize('kwargs',[{'volatility':0},{'maturity':0},{'spot':-1},{'yield_':float('nan')}])
def test_invalid(kwargs):
    with pytest.raises(ValueError): Substitution(**kwargs)


def test_invalid_terminal_spot():
    with pytest.raises(ValueError): Substitution().wealth([-1,100])

@pytest.mark.parametrize('y',[0.,.06])
def test_conditional_reserve_and_comparator(y):
    m=Substitution(yield_=y)
    expected=(100-oracle_call())*exp(y*2)
    assert m.decomposition()['terminal_floor']==pytest.approx(expected,abs=1e-9)
    d=(oracle_call(spot=100.001)-oracle_call(spot=99.999))/.002
    assert m.wealth(73)[2]==pytest.approx(d*73+(1-d)*100*exp(y*2),abs=1e-7)

@pytest.mark.parametrize('rate',[0.,.03,.06])
@pytest.mark.parametrize('vol',[.15,.25,.40])
@pytest.mark.parametrize('t',[1.,2.,3.])
def test_consistent_rate_floor(rate,vol,t):
    m=Substitution(rate=rate,yield_=rate,volatility=vol,maturity=t)
    assert 0<m.decomposition()['terminal_floor']<m.strike
    assert m.decomposition()['terminal_floor']==pytest.approx(m.strike-m.put*exp(rate*t),abs=1e-9)

@pytest.mark.parametrize('drift',[.03,.06])
@pytest.mark.parametrize('rv',[.20,.25,.30])
def test_expectation_independent_integral(drift,rv):
    m=Substitution(); t=m.maturity; s=m.spot; k=m.strike
    z=(log(k/s)-(drift-rv*rv/2)*t)/(rv*sqrt(t))
    payoff=quad(lambda x: (s*exp((drift-rv*rv/2)*t+rv*sqrt(t)*x)-k)*exp(-x*x/2)/sqrt(2*pi),z,14,epsabs=1e-11)[0]
    mean=s*exp(drift*t); c=oracle_call(); d=(oracle_call(spot=100.001)-oracle_call(spot=99.999))/.002
    actual=expected_terminal_wealth(m,drift,realized_vol=rv)
    assert actual[1]==pytest.approx(payoff+(s-c)*exp(.06),abs=1e-9,rel=0)
    assert actual[0]==pytest.approx(mean,abs=1e-9,rel=0)
    assert actual[2]==pytest.approx(d*mean+(1-d)*s*exp(.06),abs=1e-7,rel=0)
    if rv==m.volatility:
        assert np.allclose(actual,expected_terminal_wealth(m,drift),rtol=0,atol=1e-12)


def test_paired_statistics_and_quantiles():
    m=Substitution(); n=40000
    table,w=terminal_experiment(m,drift=.06,paths=n)
    for i,row in table.iterrows():
        x=w[:,i]; equity=w[:,0]; covariance=np.cov(x,equity,ddof=1)
        variance=max(0,covariance[0,0]+covariance[1,1]-2*covariance[0,1])
        assert row.diff_se==pytest.approx(sqrt(variance/n),abs=1e-11)
        ordered=np.sort(x)
        for p,col in [(.05,'p05'),(.5,'median'),(.95,'p95')]:
            index=p*(n-1); k=int(index); expected=ordered[k]+(index-k)*(ordered[k+1]-ordered[k])
            assert row[col]==pytest.approx(expected,abs=1e-10)
        assert row.probability_above_equity==sum(a>b for a,b in zip(x,equity))/n
    assert table.iloc[0].probability_above_equity==0
    # independent terminal law: P(call > equity) = P(S_T < floor), floor < K
    from scipy.special import ndtr
    floor=(100-oracle_call())*exp(.06)
    prob=ndtr((log(floor/100)-(.06-.25**2/2)*2)/(.25*sqrt(2)))
    assert abs(table.iloc[1].probability_above_equity-prob)<4*sqrt(prob*(1-prob)/n)


def test_path_diagnostics(runs):
    from options_lab.leaps import path_diagnostics
    flat=scenario_runs(flat_iv=True); d=path_diagnostics(runs,flat)
    assert len(d)==24 and d.bridge_error.abs().max()<1e-8
    row=d[(d.scenario=='Decline / rebound') & (d.strategy==STRATEGIES[1]) & (d.horizon=='NAV minimum')].iloc[0]
    assert row.vega>900 and abs(row.gamma)<20 and row.delta<-1800
    assert row.flat_iv_nav<row.nav
    assert np.allclose(d[d.horizon=='expiry'].nav,d[d.horizon=='expiry'].flat_iv_nav,atol=1e-8,rtol=0)


def test_package_version():
    import tomllib
    from pathlib import Path
    from options_lab import __version__
    assert __version__==tomllib.loads((Path(__file__).resolve().parents[1]/'pyproject.toml').read_text())['project']['version']


def test_spot_interpolation_is_geometric():
    from options_lab.leaps import scenario_market
    for name,(spots,_) in SCENARIOS.items():
        obs=next(x for x in scenario_market(name) if (x.day-ENTRY).days==91)
        fraction=4*91/(EXPIRY-ENTRY).days
        expected=spots[0]**(1-fraction)*spots[1]**fraction
        assert obs.spot==pytest.approx(expected,abs=1e-10,rel=0)
