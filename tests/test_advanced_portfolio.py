from datetime import date, timedelta
from dataclasses import replace
from math import exp
import importlib.util
import numpy as np
import pytest
from options_lab.market import Quote, close_time, weekdays
from options_lab.portfolio import Instrument, MarketDay, Trade, Convert, Dividend, Split, run_portfolio, stress_portfolio
from options_lab.advanced_experiment import portfolio_case
from options_lab.pricing import price

D=weekdays(date(2024,1,8),5); US=Instrument('US','USD'); EU=Instrument('EU','EUR')
def market(i, *, usd=100, eur=80, fx=1.1, rate=0., option=None, opt_price=0., half=0.):
    day=D[i]
    def q(v,spread=0.): return Quote(day,close_time(day),v-spread,v+spread)
    quotes={US:q(usd,half),EU:q(eur,half)}
    if option is not None: quotes[option]=q(opt_price)
    return MarketDay(day,quotes,{'EUR':q(fx,half/100)}, {'USD':rate,'EUR':rate})


def first(*orders): return lambda m,a: orders if m.day==D[0] else ()


@pytest.mark.parametrize('backend',['sqlite',pytest.param('duckdb',marks=pytest.mark.skipif(importlib.util.find_spec('duckdb') is None,reason='native DuckDB unavailable'))])
def test_end_to_end(tmp_path,backend):
    r,a,o,s=portfolio_case(tmp_path,backend=backend)
    assert np.max(np.abs(o.engine-o.oracle))<1e-8
    assert r.final.cash['EUR']==1880
    assert r.daily.receivable_base.iloc[3]==96 and r.daily.receivable_base.iloc[5]==0
    assert r.daily.fx_pnl.iloc[2]==pytest.approx(500)
    assert r.daily.dividends.sum()==pytest.approx(96)
    assert a.daily.nav.iloc[-1]<r.daily.nav.iloc[-1]
    assert len(s)==18 and r.daily.reconciliation_error.abs().max()<1e-8
    assert r.events[r.events.event=='reject'].reason.str.contains('split').all()
    assert len(r.events[r.events.event=='expiry'])==1
    assert r.events[r.events.event=='expiry'].amount.iloc[0]==1400


def test_fx_cash_and_exact_bridge():
    ms=[market(0),market(1),market(2,fx=1.2)]
    r=run_portfolio(ms,first(Convert('EUR',1000)),capital=2000,frictionless=True)
    assert list(r.daily.nav)==pytest.approx([2000,2000,2100])
    assert r.final.cash==pytest.approx({'EUR':1000,'USD':900})
    assert r.daily.fx_pnl.iloc[-1]==pytest.approx(100)
    assert r.daily.market_pnl.sum()==0


def test_cross_term_attribution():
    r=run_portfolio([market(0),market(1),market(2,eur=90,fx=1.2)],first(Convert('EUR',800),Trade(EU,10)),capital=2000,frictionless=True)
    assert r.daily.fx_pnl.iloc[-1]==pytest.approx(80)
    assert r.daily.market_pnl.iloc[-1]==pytest.approx(120)
    assert r.daily.nav.iloc[-1]==pytest.approx(2200)


def test_interest_previous_rate_actual_days():
    r=run_portfolio([market(0,rate=.1),market(1,rate=.2),market(2,rate=.3)],first(),capital=1000)
    assert r.daily.nav.iloc[-1]==pytest.approx(1000*exp(.3/365))


def test_round_trip_fx_spread_and_fees():
    def strategy(m,a):
        return [Convert('EUR',1000)] if m.day==D[0] else [Convert('EUR',-1000)] if m.day==D[1] else []
    r=run_portfolio([market(i,half=.02) for i in range(3)],strategy,capital=2000)
    assert r.daily.nav.iloc[-1]==pytest.approx(1999.6)
    assert r.daily.execution_cost.sum()==pytest.approx(-.4)


def test_dividend_entitlement_and_payment_not_double_counted():
    ms=[market(0),market(1),market(2,eur=78),market(3,eur=78)]
    action=Dividend(EU,D[2],D[3],close_time(D[0]),2)
    r=run_portfolio(ms,first(Convert('EUR',800),Trade(EU,10)),actions=[action],capital=2000,frictionless=True)
    assert r.daily.nav.to_list()==pytest.approx([2000]*4)
    assert r.daily.dividends.iloc[2]==pytest.approx(22)
    assert r.daily.market_pnl.iloc[2]==pytest.approx(-22)
    assert r.daily.receivable_base.iloc[2]==pytest.approx(22)
    assert r.final.cash['EUR']==20


def test_ex_date_buy_not_entitled():
    action=Dividend(EU,D[1],D[2],close_time(D[0]),2)
    r=run_portfolio([market(i) for i in range(3)],first(Convert('EUR',800),Trade(EU,10)),actions=[action],capital=2000,frictionless=True)
    assert r.daily.dividends.sum()==0


def test_split_invariant_and_option_adjustment():
    old=Instrument('OLD','USD','option','US',100,D[4],100,'call'); new=replace(old,symbol='NEW',strike=50,multiplier=200)
    ms=[market(0,option=old,opt_price=4),market(1,option=old,opt_price=4),market(2,usd=50,option=new,opt_price=2)]
    r=run_portfolio(ms,first(Trade(US,10),Trade(old,1)),capital=2000,actions=[Split(US,D[2],close_time(D[0]),2,((old,new),))],frictionless=True)
    assert r.daily.nav.to_list()==pytest.approx([2000]*3)
    assert r.final.positions=={US:20,new:1}
    with pytest.raises(ValueError,match='missing held option'):
        run_portfolio(ms,first(Trade(old,1)),capital=2000,actions=[Split(US,D[2],close_time(D[0]),2,())],frictionless=True)


@pytest.mark.parametrize('changes',[dict(multiplier=100),dict(strike=49),dict(right='put'),dict(currency='EUR')])
def test_invalid_split_contract(changes):
    old=Instrument('OLD','USD','option','US',100,D[4],100,'call'); new=replace(old,symbol='NEW',strike=50,multiplier=200)
    with pytest.raises(ValueError): Split(US,D[2],close_time(D[0]),2,((old,replace(new,**changes)),))


def test_late_action_and_absent_pay_date():
    with pytest.raises(ValueError): Dividend(EU,D[1],D[2],close_time(D[2]),2)
    with pytest.raises(ValueError): run_portfolio([market(0),market(1),market(3)],first(),actions=[Dividend(EU,D[1],D[2],close_time(D[0]),2)])


def test_insufficient_cash_and_no_shorting():
    r=run_portfolio([market(0),market(1)],first(Trade(US,1000),Trade(EU,-1),Convert('EUR',10000)),capital=2000)
    assert len(r.events[r.events.event=='reject'])==3
    assert not r.final.positions and r.daily.nav.iloc[-1]==2000


def test_option_expiry_cash_payoff_and_no_future_orders():
    opt=Instrument('C','USD','option','US',100,D[2],100,'call')
    r=run_portfolio([market(0,option=opt,opt_price=2),market(1,option=opt,opt_price=2),market(2,usd=110)],first(Trade(opt,1)),capital=2000,frictionless=True)
    assert r.daily.nav.iloc[-1]==pytest.approx(2800)
    assert not r.final.positions
    assert r.events[r.events.event=='expiry'].amount.iloc[0]==1000


def test_missing_held_quote_aborts():
    m=market(2); m=MarketDay(m.day,{EU:m.quotes[EU]},m.fx,m.rates)
    with pytest.raises(KeyError): run_portfolio([market(0),market(1),m],first(Trade(US,1)),capital=2000)


def test_market_views_immutable_and_late_quote_rejected():
    m=market(0)
    with pytest.raises(TypeError): m.quotes[US]=None
    with pytest.raises(ValueError): MarketDay(m.day,{US:Quote(m.day,close_time(D[1]),100,100)},m.fx,m.rates)
    with pytest.raises(ValueError): MarketDay(m.day,m.quotes,{},m.rates)


def test_stress_full_repricing():
    opt=Instrument('C','USD','option','US',100,D[4],100,'call')
    tau=(D[4]-D[1]).days/365
    premium=price('call',100,100,tau,0,.25)
    m=market(1,option=opt,opt_price=premium)
    r=run_portfolio([market(0,option=opt,opt_price=2),m],first(Trade(opt,1)),capital=2000,frictionless=True)
    zero=stress_portfolio(m,r.final,vols={opt:.25})
    assert zero['pnl']==0 and zero['model_nav']==pytest.approx(2000)
    shock=stress_portfolio(m,r.final,spot_shock=.1,vol_shock=.05,vols={opt:.25})
    assert shock['pnl']==pytest.approx(100*(price('call',110,100,tau,0,.30)-premium))
    with pytest.raises(ValueError): stress_portfolio(m,r.final,spot_shock=-1,vols={opt:.25})


def test_action_bundle_integrity(tmp_path):
    from options_lab.portfolio.actions import write_actions, read_actions
    old=Instrument('OLD','USD','option','US',100,D[4],100,'call'); new=replace(old,symbol='NEW',strike=50,multiplier=200)
    actions=(Split(US,D[2],close_time(D[0]),2,((old,new),)),Dividend(EU,D[2],D[3],close_time(D[0]),2))
    key=write_actions(tmp_path,actions)
    assert write_actions(tmp_path,actions)==key and len(list(tmp_path.glob('*.json')))==1
    assert read_actions(tmp_path,key)==actions
    (tmp_path/f'{key}.json').write_text('{}')
    with pytest.raises(ValueError,match='hash mismatch'): read_actions(tmp_path,key)
    with pytest.raises(ValueError,match='content mismatch'): write_actions(tmp_path,actions)


def test_fx_and_trade_order_timestamp():
    r=run_portfolio([market(0),market(1)],first(Convert('EUR',1000),Trade(EU,1)),capital=2000)
    fills=r.events[r.events.event.isin(['fx_fill','trade_fill'])]
    assert len(fills)==2 and all(fills.submitted==D[0]) and all(fills.day==D[1])


def test_stress_against_independent_quadrature():
    from scipy.integrate import quad
    from math import sqrt, pi
    opt=Instrument('C','USD','option','US',100,D[4],100,'call'); tau=(D[4]-D[1]).days/365
    m=market(1,option=opt,opt_price=price('call',100,100,tau,0,.25))
    r=run_portfolio([market(0,option=opt,opt_price=2),m],first(Trade(opt,1)),capital=2000,frictionless=True)
    def ref(s,v,rate):
        payoff=lambda z:max(s*exp((rate-v*v/2)*tau+v*sqrt(tau)*z)-100,0)*exp(-z*z/2)/sqrt(2*pi)
        return exp(-rate*tau)*quad(payoff,-12,12,epsabs=1e-10,limit=300)[0]
    actual=stress_portfolio(m,r.final,spot_shock=-.05,vol_shock=.10,rate_shock=.02,vols={opt:.25})
    assert actual['pnl']==pytest.approx(100*(ref(95,.35,.02)-ref(100,.25,0)),abs=1e-6)
