"""Adapt point-in-time queries to the existing single-currency engine contract."""
from datetime import date, datetime
from ..market import STOCK, Option, Quote, Snapshot, close_time


def snapshots_from_store(store, days):
    result=[]
    for day in days:
        rows=store.as_of(close_time(day).isoformat(),start=day.isoformat(),end=day.isoformat())
        quotes={}; rate=vol=None
        for row in rows:
            series=row['series']
            if series=='DEMO.USD.RATE' and row['kind']=='rate' and row['currency']=='USD':
                rate=row['value']; continue
            if series=='DEMO.EQ.IV' and row['kind']=='iv' and row['currency']=='USD':
                vol=row['value']; continue
            if series=='DEMO.EQ' and row['kind']=='equity' and row['currency']=='USD':
                asset=STOCK
            elif row['kind']=='option' and row['underlying']=='DEMO.EQ' and row['currency']=='USD':
                asset=Option(row['right'],row['strike'],date.fromisoformat(row['expiry']),row['multiplier'],row['settlement'])
            else:
                continue
            if asset in quotes:
                raise ValueError('ambiguous instrument mapping')
            quotes[asset]=Quote(day,datetime.fromisoformat(row['available_at']),row['bid'],row['ask'])
        if rate is None or vol is None or STOCK not in quotes:
            raise ValueError('required same-close market input missing')
        result.append(Snapshot(day,rate,vol,quotes))
    return tuple(result)


def portfolio_markets_from_store(store, days):
    """Strict same-close USD/EUR market adapter; other series not consumed."""
    from ..portfolio.models import Instrument, MarketDay
    result=[]
    for day in days:
        rows=store.as_of(close_time(day).isoformat(),start=day.isoformat(),end=day.isoformat())
        quotes={}; fx={}; rates={}
        for row in rows:
            series=row['series']; kind=row['kind']; c=row['currency']
            if series==f'DEMO.{c}.RATE' and kind=='rate' and c in ('USD','EUR'):
                rates[c]=row['value']; continue
            if kind not in ('equity','option','fx'): continue
            quote=Quote(day,datetime.fromisoformat(row['available_at']),row['bid'],row['ask'])
            if series=='DEMO.EURUSD' and kind=='fx' and c=='USD': fx['EUR']=quote
            elif kind=='equity' and (series,c) in (('DEMO.EQ','USD'),('DEMO.EU.EQ','EUR')):
                quotes[Instrument(series,c)]=quote
            elif kind=='option' and row['underlying'] in ('DEMO.EQ','DEMO.EU.EQ') and row['settlement']=='cash':
                a=Instrument(series,c,'option',row['underlying'],row['strike'],date.fromisoformat(row['expiry']),row['multiplier'],row['right'])
                quotes[a]=quote
        if set(rates)!={'USD','EUR'} or set(fx)!={'EUR'} or not {'DEMO.EQ','DEMO.EU.EQ'}<={a.symbol for a in quotes if a.kind=='equity'}:
            raise ValueError('required multicurrency inputs absent')
        result.append(MarketDay(day,quotes,fx,rates))
    return tuple(result)


def chain_from_store(store, day, *, underlying='DEMO.EQ'):
    """European cash-settled chain and same-close currency rate from SQL."""
    from ..surface import ChainQuote
    rows=store.as_of(close_time(day).isoformat(),start=day.isoformat(),end=day.isoformat())
    stock=[r for r in rows if r['series']==underlying and r['kind']=='equity']
    if len(stock)!=1: raise ValueError('missing or ambiguous chain underlying')
    currency=stock[0]['currency']
    rates=[r['value'] for r in rows if r['series']==f'DEMO.{currency}.RATE' and r['kind']=='rate' and r['currency']==currency]
    if len(rates)!=1: raise ValueError('missing or ambiguous rate')
    quotes=[]
    for row in rows:
        if row['kind']=='option' and row['underlying']==underlying and row['currency']==currency and row['settlement']=='cash':
            t=(date.fromisoformat(row['expiry'])-day).days/365
            if t>0: quotes.append(ChainQuote(t,row['strike'],row['right'],row['bid'],row['ask']))
    if not quotes: raise ValueError('empty chain')
    return tuple(quotes),{q.tau:rates[0] for q in quotes}
