from datetime import date,timedelta
from math import exp
import numpy as np
import pytest
from options_lab.market import Option,STOCK,weekdays,from_spots,generate,Quote,Snapshot,close_time
from options_lab.engine import Order,Execution,run,fixed_orders
from options_lab.attribution import link,daily_contributions

D=weekdays(date(2030,1,7),4)
MID=Execution(frictionless=True)

def custom(spots, option=None, premium=2., rate=0.):
    snapshots=[]
    for i,(d,s) in enumerate(zip(D,spots)):
        quotes={STOCK:Quote(d,close_time(d),s,s)}
        if option: 
            mid = premium if i != 2 or option.kind != "call" else max(premium,s-option.strike+1)
            quotes[option]=Quote(d,close_time(d),mid,mid)
        snapshots.append(Snapshot(d,rate,.2,quotes))
    return snapshots

@pytest.mark.parametrize('terminal',[120,90,100])
def test_covered_call_independent(terminal):
    call=Option('call',100,D[3],10,'physical')
    r=run(custom([95,100,105,terminal],call),fixed_orders({D[0]:[Order(STOCK,10),Order(call,-1)]}),capital=2000,execution=MID)
    # Day 1 cash 2000 - 1000 + 20 = 1020; day 2 equity 1050, option -60.
    # Expiry delivers shares for 1000 if ITM; otherwise retains shares.
    expected=[2000,2000,2010,1020+10*min(terminal,100)]
    np.testing.assert_allclose(r.daily.nav,expected,atol=1e-10)
    assert r.daily.cash.iloc[-1]==(2020 if terminal>100 else 1020)
    event=r.events.query("event=='expiry'").iloc[0]
    assert event.stock_delta==(-10 if terminal>100 else 0)
    assert event.cash_delta==(1000 if terminal>100 else 0)
    assert np.abs(r.daily.lifetime_error).max()<1e-10

@pytest.mark.parametrize('kind,terminal',[('call',130),('call',80),('put',130),('put',80)])
def test_long_cash_settlement(kind,terminal):
    o=Option(kind,100,D[3],10)
    r=run(custom([100,100,105,terminal],o),fixed_orders({D[0]:[Order(o,1)]}),capital=1000,execution=MID)
    payoff=max(terminal-100,0) if kind=='call' else max(100-terminal,0)
    assert r.daily.nav.iloc[-1]==980+10*payoff
    assert r.daily.position_value.iloc[-1]==0
    assert r.daily.realized_gross.iloc[-1]==10*(payoff-2)

@pytest.mark.parametrize('settlement',['cash','physical'])
@pytest.mark.parametrize('terminal',[70,110])
def test_secured_put(settlement,terminal):
    o=Option('put',100,D[3],10,settlement)
    r=run(custom([100,100,105,terminal],o),fixed_orders({D[0]:[Order(o,-1)]}),capital=1000,execution=MID)
    assert r.daily.nav.iloc[-1]==1020-10*max(100-terminal,0)
    assert r.daily.cash.iloc[-1]==(20 if settlement=='physical' and terminal<100 else r.daily.nav.iloc[-1])
    e=r.events.query("event=='expiry'").iloc[0]
    assert e.stock_delta==(10 if settlement=='physical' and terminal<100 else 0)


def test_round_trip_cost_and_timing():
    s=from_spots(D,[100]*4,rate=0,stock_half_spread=.2)
    schedule=fixed_orders({D[0]:[Order(STOCK,10)],D[1]:[Order(STOCK,-10)]})
    r=run(s,schedule,capital=2000,execution=Execution(stock_fee=.1))
    fills=r.events.query("event=='fill'")
    assert list(fills.day)==D[1:3]
    assert list(fills.submitted)==D[:2]
    assert r.daily.nav.iloc[-1]==pytest.approx(1994)
    assert r.daily.realized_gross.iloc[-1]==pytest.approx(-4)
    assert r.daily.fees.sum()==-2
    assert run(s,schedule,capital=2000,execution=MID).daily.nav.iloc[-1]==2000


def test_cash_weekend_actual_days():
    d=weekdays(date(2030,1,4),2)
    r=run(from_spots(d,[100,100],rate=.05),fixed_orders({}),capital=1000)
    assert r.daily.nav.iloc[-1]==pytest.approx(1000*exp(.05*3/365))

@pytest.mark.parametrize('order,reason',[('naked','stock collateral'),('put','cash collateral'),('large','cash collateral'),('short stock','stock collateral'),('physical long','unsupported'),('short cash call','unsupported')])
def test_rejection(order,reason):
    call=Option('call',100,D[-1],10,'physical'); put=Option('put',100,D[-1],10); cash_call=Option('call',100,D[-1],10)
    orders={'naked':Order(call,-1),'put':Order(put,-1),'large':Order(STOCK,1000),'short stock':Order(STOCK,-1),'physical long':Order(call,1),'short cash call':Order(cash_call,-1)}
    r=run(from_spots(D,[100]*4,[call,put,cash_call],rate=0),fixed_orders({D[0]:[orders[order]]}),capital=100)
    assert reason in r.events.query("event=='reject'").reason.iloc[0]
    assert r.daily.nav.iloc[-1]==100

@pytest.mark.parametrize('fault',['missing','crossed','stale','future','negative'])
def test_invalid_option_quote_rejects(fault):
    o=Option('call',100,D[-1]); snapshots=list(from_spots(D,[100]*4,[o],rate=0)); s=snapshots[1]; q=dict(s.quotes)
    replacements={'crossed':Quote(s.day,close_time(s.day),3,2),'stale':Quote(D[0],close_time(D[0]),1,2),'future':Quote(s.day,close_time(s.day)+timedelta(seconds=1),1,2),'negative':Quote(s.day,close_time(s.day),-1,2)}
    if fault=='missing': q.pop(o)
    else: q[o]=replacements[fault]
    snapshots[1]=Snapshot(s.day,s.rate,s.vol,q)
    r=run(snapshots,fixed_orders({D[0]:[Order(o,1)]}),capital=2000)
    assert len(r.events.query("event=='reject'"))==1
    assert r.daily.nav.iloc[-1]==2000


def test_missing_held_mark_fails_closed():
    o=Option('call',100,D[-1]); s=list(from_spots(D,[100]*4,[o])); q=dict(s[2].quotes); q.pop(o)
    s[2]=Snapshot(s[2].day,s[2].rate,s[2].vol,q)
    with pytest.raises(ValueError,match='missing quote'): run(s,fixed_orders({D[0]:[Order(o,1)]}))


def test_duplicate_and_final_unfilled():
    s=from_spots(D,[100]*4)
    with pytest.raises(ValueError,match='duplicate'): run([s[0],s[0]],fixed_orders({}))
    r=run(s,fixed_orders({D[-1]:[Order(STOCK,1)]}))
    assert len(r.events.query("event=='unfilled'"))==1


def test_determinism_and_prefix():
    d=weekdays(date(2030,1,7),60); o=Option('put',100,d[-1])
    s=generate(d,[o]); prefix=generate(d[:30],[o]); strategy=fixed_orders({d[0]:[Order(STOCK,100),Order(o,1)]})
    r=run(s,strategy); second=run(generate(d,[o]),strategy); truncated=run(prefix,strategy)
    assert r.daily.equals(second.daily)
    assert r.daily.iloc[:30].equals(truncated.daily)
    c=daily_contributions(r.daily,20000); linked=link(r.daily.return_,c)
    assert linked.compounded_contribution.sum()==pytest.approx(r.daily.nav.iloc[-1]/20000-1,abs=1e-12)


def test_linking_known_answer():
    result=link([.04,-.02],[[.03,.01],[-.015,-.005]])
    assert result.log_contribution.sum()==pytest.approx(np.log(1.0192))
    assert result.compounded_contribution.tolist()==pytest.approx([.0144,.0048])
    assert link([0],[[.02,-.02]]).compounded_contribution.tolist()==pytest.approx([.02,-.02])
    with pytest.raises(ValueError): link([-1],[[-1]])
    with pytest.raises(ValueError): link([.1],[[.2]])


def test_strategy_cannot_observe_late_quote_in_view():
    o=Option('call',100,D[-1]); snapshots=list(from_spots(D,[100]*4,[o])); s=snapshots[0]; q=dict(s.quotes)
    q[o]=Quote(s.day,close_time(s.day)+timedelta(seconds=1),1,2)
    snapshots[0]=Snapshot(s.day,s.rate,s.vol,q)
    def strategy(view, account):
        if view.day==D[0]:
            assert o not in view.quotes
            with pytest.raises(ValueError): view.quote(o)
            with pytest.raises(TypeError): view.quotes[o]=q[o]
        return []
    run(snapshots,strategy)
