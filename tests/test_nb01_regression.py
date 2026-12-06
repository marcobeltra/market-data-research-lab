"""Regression oracles for the NB01 adversarial review (not identity-only tests)."""
from datetime import date, timedelta
from math import exp, log1p, expm1, sqrt
import numpy as np
import pandas as pd
import pytest
from options_lab.market import Option, STOCK, Quote, Snapshot, close_time, from_spots, weekdays
from options_lab.engine import Ledger, Order, Execution, run, fixed_orders
from options_lab.pricing import implied_vol, bounds
from options_lab.analytics import summarize
from options_lab.attribution import link
from test_pricing import integral


def test_bridge_components_from_payoff_integral():
    days = weekdays(date(2030, 1, 10), 4)  # Thu/Fri/Mon/Tue
    option = Option('call', 100, days[-1], 10)
    market = from_spots(days, [99, 100, 104, 105], [option], rate=.03, vols=[.24,.25,.30,.27])
    result = run(market, fixed_orders({days[0]: [Order(option, 2)]}), capital=5000)
    t = (days[-1]-days[1]).days/365
    s,v,r=100.,.25,.03
    f=lambda x,y,z: integral('call',x,100,y,r,z)
    h=.005; dv=1e-5; dt=1e-6
    delta=(f(s+h,t,v)-f(s-h,t,v))/(2*h)
    gamma=(f(s+h,t,v)-2*f(s,t,v)+f(s-h,t,v))/h**2
    vega=(f(s,t,v+dv)-f(s,t,v-dv))/(2*dv)
    theta=(f(s,t-dt,v)-f(s,t+dt,v))/(2*dt)
    expected=[20*delta*4,20*.5*gamma*16,20*vega*.05,20*theta*3/365]
    np.testing.assert_allclose(result.daily.iloc[2][['delta','gamma','vega','theta']].to_numpy(dtype=float),expected,rtol=2e-6,atol=2e-5)


def test_interest_previous_rate_and_continuous_weekend():
    days=weekdays(date(2030,1,11),3)  # Fri/Mon/Tue
    market=[Snapshot(d,r,.25,{STOCK:Quote(d,close_time(d),100,100)}) for d,r in zip(days,[.19,-.02,.08])]
    result=run(market,fixed_orders({}),capital=10000)
    np.testing.assert_allclose(result.daily.cash,[10000,10000*exp(.19*3/365),10000*exp((.19*3-.02)/365)],rtol=0,atol=1e-10)


def test_average_basis_add_partial_flip_and_expiry():
    days=weekdays(date(2030,1,7),7)
    o=Option('put',100,days[-1],10)
    # Trades at prices 2, 4, 5, 6; +2 +1 -1 -3 leaves short 1, settles ITM at 3.
    market=[Snapshot(d,0,.2,{STOCK:Quote(d,close_time(d),97,97),o:Quote(d,close_time(d),p,p)}) for d,p in zip(days,[2,2,4,5,6,4,3])]
    schedule={d:[Order(o,q)] for d,q in zip(days,[2,1,-1,-3])}
    result=run(market,fixed_orders(schedule),capital=10000,execution=Execution(frictionless=True))
    h=result.holdings.set_index('day')
    assert h.loc[days[2],'basis']==pytest.approx(8/3,rel=0,abs=1e-12)
    assert h.loc[days[3],'basis']==pytest.approx(8/3,rel=0,abs=1e-12)
    assert h.loc[days[4],'basis']==6
    assert result.daily.realized_gross.iloc[-1]==pytest.approx((5-8/3)*10+2*(6-8/3)*10+(6-3)*10,rel=0,abs=1e-10)
    assert result.daily.cash.iloc[-1]==10120
    assert result.daily.position_value.iloc[-1]==0


@pytest.mark.parametrize('capital,accepted',[(100.66,True),(100.64,False)])
def test_collateral_includes_fee(capital,accepted):
    days=weekdays(date(2030,1,7),3)
    o=Option('put',11,days[-1],10)
    market=[Snapshot(d,0,.2,{STOCK:Quote(d,close_time(d),12,12),o:Quote(d,close_time(d),1,1)}) for d in days]
    result=run(market,fixed_orders({days[0]:[Order(o,-1)]}),capital=capital)
    assert bool((result.events.event=='fill').any())==accepted


def test_act365_known_calendar():
    o=Option('call',100,date(2032,3,1))
    assert o.tau(date(2032,2,28))==2/365
    assert o.tau(date(2032,3,2))==0


def test_summary_against_scalar_formulas():
    dates=[date(2030,1,11),date(2030,1,14),date(2030,1,15),date(2030,1,16)]
    wealth=[100,104,101,108]; rates=[.12,.05,-.03,.01]
    frame=pd.DataFrame({'nav':wealth,'rate':rates},index=dates)
    returns=np.array([b/a-1 for a,b in zip(wealth,wealth[1:])])
    excess=returns-np.array([expm1(r*(b-a).days/365) for r,a,b in zip(rates,dates,dates[1:])])
    expected={'total_return':.08,'cagr':1.08**(365/5)-1,'annual_vol':returns.std(ddof=1)*sqrt(252),
              'max_drawdown':101/104-1,'annual_sharpe':excess.mean()/excess.std(ddof=1)*sqrt(252)}
    for key,value in expected.items():
        assert summarize(frame)[key]==pytest.approx(value,rel=1e-12,abs=1e-12)


def test_nonproportional_link():
    returns=[.04,-.02,0]; components=[[.05,-.01],[-.04,.02],[.01,-.01]]
    log_total=sum(log1p(r) for r in returns)
    expected=[sum((log1p(r)/r if r else 1)*a[j] for r,a in zip(returns,components)) for j in range(2)]
    result=link(returns,components)
    np.testing.assert_allclose(result.log_contribution,expected,rtol=0,atol=1e-14)
    np.testing.assert_allclose(result.compounded_contribution,np.array(expected)*expm1(log_total)/log_total,rtol=0,atol=1e-14)


@pytest.mark.parametrize('kind',['call','put'])
def test_iv_near_upper_bound(kind):
    _,hi=bounds(kind,100,100,30,.1)
    with pytest.raises(ValueError,match='upper bound'):
        implied_vol(kind,100,100,30,.1,hi-1e-10)


def test_missing_in_horizon_expiry_rejected_but_future_expiry_allowed():
    days=weekdays(date(2030,1,10),4)
    weekend=Option('call',100,days[1]+timedelta(days=1),10)
    beyond=Option('call',100,days[-1]+timedelta(days=30),10)
    market=from_spots(days,[100]*4,[weekend,beyond],rate=0)
    result=run(market,fixed_orders({days[0]:[Order(weekend,1),Order(beyond,1)]}),capital=5000)
    assert result.events.query("event=='reject'").reason.tolist()==['expiry missing from simulation calendar']
    assert result.events.query("event=='fill'").asset.tolist()==[beyond.label]
    assert len(result.daily)==len(days)


def test_missing_stock_without_positions_fails_closed():
    day=date(2030,1,7)
    with pytest.raises(ValueError,match='missing quote'):
        run([Snapshot(day,0,.2,{})],fixed_orders({}),capital=1000)


def test_state_iv_bridge_with_off_state_quote_residual():
    """The synthetic state attribution deliberately does not invert observed quotes."""
    days=weekdays(date(2030,1,7),4)
    o=Option('call',100,days[-1],10)
    market=[Snapshot(d,0,.2,{STOCK:Quote(d,close_time(d),100,100),o:Quote(d,close_time(d),p,p)}) for d,p in zip(days,[2,2,4,0])]
    result=run(market,fixed_orders({days[0]:[Order(o,1)]}),capital=1000,execution=Execution(frictionless=True))
    row=result.daily.iloc[2]
    t=(days[-1]-days[1]).days/365
    dt=(days[2]-days[1]).days/365
    h=1e-6
    theta=(integral('call',100,100,t-h,0,.2)-integral('call',100,100,t+h,0,.2))/(2*h)
    assert row.option_pnl==20
    assert row.vega==row.delta==row.gamma==0
    assert row.theta==pytest.approx(10*theta*dt,rel=1e-6,abs=1e-6)
    assert row.greek_residual==pytest.approx(20-10*theta*dt,rel=1e-6,abs=1e-6)
