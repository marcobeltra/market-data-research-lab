"""Long-only daily multi-currency ledger with explicit cash and action events.

Accounting bridge: FX reprices prior local wealth first; subsequent local
components convert at current FX. Receivables are carried at face value.
"""
from dataclasses import dataclass
from math import exp, isfinite
from types import MappingProxyType
import pandas as pd
from .models import Trade, Convert, Split, Dividend, Instrument, MarketDay
from ..pricing import intrinsic, price


@dataclass(frozen=True)
class PortfolioView:
    cash: object
    positions: object
    receivables: tuple


@dataclass
class PortfolioResult:
    daily: pd.DataFrame
    events: pd.DataFrame
    holdings: pd.DataFrame
    final: PortfolioView


def _mark(market, asset):
    if asset.kind=='option' and market.day>=asset.expiry:
        if market.day!=asset.expiry:
            raise ValueError('missing expiry session')
        stocks=[a for a in market.quotes if a.symbol==asset.underlying and a.kind=='equity' and a.currency==asset.currency]
        if len(stocks)!=1:
            raise ValueError('missing underlying for settlement')
        return intrinsic(asset.right,market.quotes[stocks[0]].mid,asset.strike)
    return market.quotes[asset].mid


def _local(market,cash,positions,receivables):
    result=dict(cash)
    for a,q in positions.items():
        result[a.currency]+=q*a.multiplier*_mark(market,a)
    for _,currency,amount in receivables:
        result[currency]+=amount
    return result


def _view(cash,positions,receivables):
    return PortfolioView(MappingProxyType(dict(cash)),MappingProxyType(dict(positions)),tuple(receivables))


def run_portfolio(markets, strategy, *, capital=20000., actions=(), stock_fee=.005, option_fee=.65, frictionless=False):
    """One-close delayed orders; events before fills; no borrowing or shorting.

    A strategy receives only current immutable market/account views. Arbitrary
    caller code is trusted, not sandboxed. Missing held marks fail closed.
    """
    markets=tuple(markets); days=[m.day for m in markets]
    if not days or days!=sorted(set(days)) or not isfinite(capital) or capital<=0:
        raise ValueError('invalid calendar or capital')
    if any(not isfinite(f) or f<0 for f in (stock_fee,option_fee)):
        raise ValueError('invalid fees')
    base=markets[0].base; currencies=tuple(sorted(markets[0].rates))
    if any(m.base!=base or set(m.rates)!=set(currencies) for m in markets):
        raise ValueError('currency universe changed')
    by_day={}; seen=set()
    for action in actions:
        if not isinstance(action,(Split,Dividend)) or action.effective not in days:
            raise ValueError('invalid action/calendar')
        if isinstance(action,Dividend) and action.pay_date<=days[-1] and action.pay_date not in days:
            raise ValueError('dividend payment absent from calendar')
        key=(action.effective,action.instrument.symbol)
        if key in seen: raise ValueError('multiple same-asset actions on same day unsupported')
        seen.add(key); by_day.setdefault(action.effective,[]).append(action)
    cash={c:float(capital) if c==base else 0. for c in currencies}
    positions={}; receivables=[]; pending=[]; events=[]; rows=[]; holdings=[]
    prev=None; previous_local=dict(cash); previous_nav=capital; retired=set()
    def record(day,event,**kwargs):
        events.append(dict(day=day,event=event,**kwargs))
    for m in markets:
        p={k:0. for k in ('fx_pnl','market_pnl','interest','dividends','execution_cost','fees')}
        if prev is not None:
            dt=(m.day-prev.day).days/365
            for c in currencies:
                p['fx_pnl']+=previous_local[c]*(m.fx_mid(c)-prev.fx_mid(c))
                accrual=cash[c]*(exp(prev.rates[c]*dt)-1.)
                cash[c]+=accrual; p['interest']+=accrual*m.fx_mid(c)
                record(m.day,'interest',currency=c,amount=accrual)
        # Ex-date entitlement belongs to holdings carried from previous close.
        # Splits remap instruments and compare aggregate economics across units.
        previous_marks={a:q*a.multiplier*_mark(prev,a) for a,q in positions.items()} if prev else {}
        cancelled=set()
        for action in by_day.get(m.day,()):
            asset=action.instrument
            if asset.currency not in cash: raise ValueError('unknown action currency')
            if isinstance(action,Dividend):
                amount=positions.get(asset,0)*action.amount
                if amount:
                    receivables.append((action.pay_date,asset.currency,amount))
                    p['dividends']+=amount*m.fx_mid(asset.currency)
                record(m.day,'dividend_ex',symbol=asset.symbol,currency=asset.currency,amount=amount)
            else:
                mapping=dict(action.replacements)
                affected=[a for a in positions if a.kind=='option' and a.underlying==asset.symbol]
                if any(a not in mapping for a in affected): raise ValueError('missing held option split adjustment')
                cancelled.add(asset); cancelled.update(mapping); retired.update(mapping)
                if asset in positions: positions[asset]*=action.ratio
                for old,new in mapping.items():
                    if old in positions:
                        if new in positions: raise ValueError('replacement collision')
                        positions[new]=positions.pop(old); previous_marks[new]=previous_marks.pop(old)
                record(m.day,'split',symbol=asset.symbol,ratio=action.ratio)
        for a,q in positions.items():
            p['market_pnl']+=(q*a.multiplier*_mark(m,a)-previous_marks[a])*m.fx_mid(a.currency)
        remaining=[]
        for pay,c,amount in receivables:
            if pay==m.day:
                cash[c]+=amount; record(m.day,'dividend_pay',currency=c,amount=amount)
            elif pay<m.day: raise ValueError('missed dividend payment')
            else: remaining.append((pay,c,amount))
        receivables=remaining
        for a,q in list(positions.items()):
            if a.kind=='option' and a.expiry==m.day:
                payoff=q*a.multiplier*_mark(m,a); cash[a.currency]+=payoff; del positions[a]
                record(m.day,'expiry',symbol=a.symbol,currency=a.currency,amount=payoff,quantity=q)
        for submitted,order in pending:
            try:
                if isinstance(order,Convert):
                    c=order.currency; amount=order.local_quantity
                    if c==base or c not in m.fx: raise ValueError('unsupported conversion')
                    quote=m.fx[c]; fill=quote.mid if frictionless else (quote.ask if amount>0 else quote.bid)
                    change=-amount*fill
                    if cash[base]+change<0 or cash[c]+amount<0: raise ValueError('insufficient conversion cash')
                    cash[base]+=change; cash[c]+=amount
                    p['execution_cost']+=amount*(quote.mid-fill)
                    record(m.day,'fx_fill',submitted=submitted,currency=c,quantity=amount,price=fill,base_cash_delta=change)
                elif isinstance(order,Trade):
                    a,q=order.instrument,order.quantity
                    if a in cancelled or a in retired or (a.kind=='option' and any(isinstance(x,Split) and x.instrument.symbol==a.underlying for x in by_day.get(m.day,()))):
                        raise ValueError('order cancelled at split')
                    if a.kind=='option' and (a.expiry<=m.day or (a.expiry<=days[-1] and a.expiry not in days)):
                        raise ValueError('invalid expiry calendar')
                    if a not in m.quotes: raise ValueError('missing quote')
                    quote=m.quotes[a]; fill=quote.mid if frictionless else (quote.ask if q>0 else quote.bid)
                    fee=0. if frictionless else abs(q)*(stock_fee if a.kind=='equity' else option_fee)
                    change=-q*a.multiplier*fill-fee; new=positions.get(a,0)+q
                    if new<0 or cash[a.currency]+change<0: raise ValueError('insufficient cash or shares')
                    cash[a.currency]+=change
                    if new: positions[a]=new
                    else: positions.pop(a,None)
                    p['execution_cost']+=q*a.multiplier*(quote.mid-fill)*m.fx_mid(a.currency)
                    p['fees']-=fee*m.fx_mid(a.currency)
                    record(m.day,'trade_fill',submitted=submitted,symbol=a.symbol,currency=a.currency,quantity=q,price=fill,fee=fee,amount=change)
                else: raise TypeError('unsupported order')
            except ValueError as exc:
                record(m.day,'reject',submitted=submitted,reason=str(exc),order=repr(order))
        current_local=_local(m,cash,positions,receivables)
        nav=sum(v*m.fx_mid(c) for c,v in current_local.items())
        error=nav-previous_nav-sum(p.values())
        if not isfinite(nav) or abs(error)>1e-8+1e-12*max(abs(nav),abs(previous_nav)):
            raise ArithmeticError('multi-currency accounting bridge failed')
        rows.append(dict(day=m.day,nav=nav,**p,reconciliation_error=error,
                         cash_base=sum(v*m.fx_mid(c) for c,v in cash.items()),
                         receivable_base=sum(a*m.fx_mid(c) for _,c,a in receivables)))
        for a,q in positions.items():
            holdings.append(dict(day=m.day,symbol=a.symbol,currency=a.currency,quantity=q,multiplier=a.multiplier,
                                 local_mark=_mark(m,a),base_value=q*a.multiplier*_mark(m,a)*m.fx_mid(a.currency)))
        pending=[(m.day,o) for o in strategy(m,_view(cash,positions,receivables))]
        if not all(isinstance(o,(Trade,Convert)) for _,o in pending): raise TypeError('invalid strategy orders')
        prev=m; previous_local=current_local; previous_nav=nav
    for submitted,order in pending: record(days[-1],'unfilled',submitted=submitted,order=repr(order))
    return PortfolioResult(pd.DataFrame(rows).set_index('day'),pd.DataFrame(events),pd.DataFrame(holdings),_view(cash,positions,receivables))


def stress_portfolio(market, account, *, spot_shock=0., vol_shock=0., fx_shock=0., rate_shock=0., vols=None):
    """Instantaneous full repricing; model-to-model P&L, not observed-mark P&L.
    European zero-dividend BSM, fixed maturity, parallel shocks, face receivables.
    """
    if not all(isfinite(x) for x in (spot_shock,vol_shock,fx_shock,rate_shock)) or min(spot_shock,fx_shock)<=-1:
        raise ValueError('invalid stress shock')
    vols={} if vols is None else vols
    baseline=shocked=0.
    def fx(c): return market.fx_mid(c)*(1 if c==market.base else 1+fx_shock)
    for c,v in account.cash.items():
        baseline+=v*market.fx_mid(c); shocked+=v*fx(c)
    for _,c,v in account.receivables:
        baseline+=v*market.fx_mid(c); shocked+=v*fx(c)
    for a,q in account.positions.items():
        if a.kind=='equity':
            old=_mark(market,a); new=old*(1+spot_shock)
        else:
            underlying=[s for s in market.quotes if s.kind=='equity' and s.symbol==a.underlying and s.currency==a.currency]
            if len(underlying)!=1: raise ValueError('missing stress underlying')
            s=market.quotes[underlying[0]].mid; t=(a.expiry-market.day).days/365
            v=vols[a]; r=market.rates[a.currency]
            old=price(a.right,s,a.strike,t,r,v); new=price(a.right,s*(1+spot_shock),a.strike,t,r+rate_shock,v+vol_shock)
        baseline+=q*a.multiplier*old*market.fx_mid(a.currency)
        shocked+=q*a.multiplier*new*fx(a.currency)
    return dict(model_nav=baseline,stressed_nav=shocked,pnl=shocked-baseline)
