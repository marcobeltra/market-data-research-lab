"""Independent synthetic cases that exercise the shared persistent data layer."""
from datetime import date, timedelta
from math import exp, sqrt
import numpy as np
import pandas as pd
from .market import weekdays, close_time
from .pricing import price
from .data.archive import Archive
from .data.store import materialize
from .data.bridge import portfolio_markets_from_store, chain_from_store
from .portfolio import Instrument, Trade, Convert, Dividend, Split, run_portfolio, stress_portfolio
from .portfolio.actions import write_actions, read_actions
from .surface import estimate_forwards, invert_chain, fit_surface, surface_diagnostics, strike_diagnostics


def _row(day,series,kind,currency,unit,**fields):
    return dict(series=series,kind=kind,currency=currency,unit=unit,observation=day.isoformat(),
                available_at=close_time(day).isoformat(),**fields)


def portfolio_case(root, *, backend):
    days=weekdays(date(2024,1,8),8); expiry=days[-1]
    us=Instrument('DEMO.EQ','USD'); eu=Instrument('DEMO.EU.EQ','EUR')
    old=Instrument('DEMO.OLD.CALL','USD','option',us.symbol,100.,expiry,100,'call')
    new=Instrument('DEMO.NEW.CALL','USD','option',us.symbol,50.,expiry,200,'call')
    spots=[100,100,104,52,54,55,56,57]; euro=[80,80,82,80,81,82,83,84]
    fx=[1.10,1.10,1.20,1.20,1.18,1.15,1.16,1.17]; rows=[]
    for i,d in enumerate(days):
        for a,s in ((us,spots[i]),(eu,euro[i])):
            rows.append(_row(d,a.symbol,'equity',a.currency,'currency/share',bid=s-.02,ask=s+.02))
        rows.append(_row(d,'DEMO.EURUSD','fx','USD','quote/base',bid=fx[i]-.0001,ask=fx[i]+.0001))
        for c in ('USD','EUR'): rows.append(_row(d,f'DEMO.{c}.RATE','rate',c,'decimal',value=0.))
        a=old if i<3 else new; mid=price('call',spots[i],a.strike,(expiry-d).days/365,0.,.25)
        half=0. if d==expiry else min(mid,.01)
        rows.append(_row(d,a.symbol,'option','USD','currency/share',bid=mid-half,ask=mid+half,
                         underlying=us.symbol,strike=a.strike,expiry=expiry.isoformat(),right='call',multiplier=a.multiplier,settlement='cash'))
    archive=Archive(root/'raw'); archive.ingest(rows); store=materialize(archive,root/'generation',backend=backend)
    markets=portfolio_markets_from_store(store,days)
    actions=(Split(us,days[3],close_time(days[1]),2,((old,new),)),Dividend(eu,days[3],days[5],close_time(days[1]),2.))
    action_id=write_actions(root/'actions',actions)
    actions=read_actions(root/'actions',action_id)
    def strategy(m,account):
        if m.day==days[0]: return [Convert('EUR',5000),Trade(us,30),Trade(eu,40),Trade(old,1)]
        if m.day==days[2]: return [Trade(old,1)]  # cancelled at split
        return []
    result=run_portfolio(markets,strategy,actions=actions,frictionless=True)
    actual=run_portfolio(markets,strategy,actions=actions)
    # Separate closed-form holdings/cash oracle, no ledger helpers used.
    option_cost=next(q.mid for a,q in markets[1].quotes.items() if a==old)*100
    expected=[20000.]; base_cash=20000-5500-3000-option_cost
    for i in range(1,len(days)):
        share=30 if i<3 else 60; opt=old if i<3 else new
        # Option value is computed directly from the independently declared scenario.
        option_value=opt.multiplier*price('call',spots[i],opt.strike,(expiry-days[i]).days/365,0.,.25)
        local_eur=1800+40*euro[i]+(80 if i>=3 else 0)
        expected.append(base_cash+share*spots[i]+option_value+local_eur*fx[i])
    np.testing.assert_allclose(result.daily.nav,expected,rtol=0,atol=1e-8)
    assert result.final.positions[us]==60 and old not in result.final.positions and new not in result.final.positions
    assert result.final.cash['EUR']==1880 and not result.final.receivables
    # Stress before expiry; obtain account by independent prefix run (no future actions).
    partial=run_portfolio(markets[:3],strategy,frictionless=True)
    stresses=[]
    for s in (-.20,0.,.20):
        for v in (0.,.10):
            for f in (-.10,0.,.10):
                stresses.append(dict(spot_shock=s,vol_shock=v,fx_shock=f,
                    **stress_portfolio(markets[2],partial.final,spot_shock=s,vol_shock=v,fx_shock=f,rate_shock=.01,vols={old:.25})))
    return result,actual,pd.DataFrame({'oracle':expected,'engine':result.daily.nav.to_numpy()},index=result.daily.index),pd.DataFrame(stresses)


def true_iv(t,k):
    return sqrt(.22**2+.008*t-.035*k+.12*k*k)


def surface_case(root, *, backend, seed=942):
    day=date(2024,2,1); spot=100.; rate=.03; rng=np.random.default_rng(seed)
    rows=[_row(day,'DEMO.EQ','equity','USD','currency/share',bid=spot-.01,ask=spot+.01),
          _row(day,'DEMO.USD.RATE','rate','USD','decimal',value=rate)]
    maturities=[90,180,365,730]; ks=np.linspace(-.20,.20,17)
    for days in maturities:
        t=days/365; f=spot*exp(rate*t)
        for i,k in enumerate(ks):
            strike=float(f*exp(k)); vol=true_iv(t,k)
            for right in ('call','put'):
                theoretical=price(right,spot,strike,t,rate,vol)
                # Multiplicative spread cap preserves nonnegative bids, truth lies inside spread.
                half=min(.018+.018*abs(k)/.20,theoretical*.20)
                mid=theoretical+half*.45*rng.uniform(-1,1)
                rows.append(_row(day,f'DEMO.CHAIN.{days}.{i}.{right.upper()}','option','USD','currency/share',bid=mid-half,ask=mid+half,
                     underlying='DEMO.EQ',strike=strike,expiry=(day+timedelta(days=days)).isoformat(),right=right,multiplier=100,settlement='cash'))
    archive=Archive(root/'raw'); archive.ingest(rows); store=materialize(archive,root/'generation',backend=backend)
    quotes,rates=chain_from_store(store,day); forwards=estimate_forwards(quotes,rates)
    points,rejected=invert_chain(quotes,rates,forwards); fitted=fit_surface(points)
    grid=np.linspace(-.18,.18,73); truth=[]
    for t in rates:
        for k in grid:
            truth.append(dict(tau=t,k=k,true_iv=true_iv(t,k),fit_iv=fitted.iv(t,k)))
    comparison=pd.DataFrame(truth); comparison['error']=comparison.fit_iv-comparison.true_iv
    diagnostics,calendar=surface_diagnostics(fitted,rates)
    raw=[]
    for t in rates:
        q=sorted([x for x in quotes if x.tau==t and x.right=='call'],key=lambda x:x.strike)
        raw.append(dict(tau=t,**strike_diagnostics([x.strike for x in q],[x.bid for x in q],[x.ask for x in q],exp(-rates[t]*t))))
    # Withhold an expiry entirely; interpolation error against known truth.
    held=sorted(rates)[1]; train=fit_surface(points[points.tau!=held])
    holdout=pd.DataFrame(dict(k=grid,true_iv=[true_iv(held,k) for k in grid],fit_iv=[train.iv(held,k) for k in grid]))
    holdout['error']=holdout.fit_iv-holdout.true_iv
    return forwards,points,rejected,fitted,comparison,pd.DataFrame(raw),diagnostics,calendar,holdout
