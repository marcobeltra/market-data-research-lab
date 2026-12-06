"""Synthetic adapters: new generic symbols, independent reproducible observations."""
from datetime import datetime, time, timedelta, timezone
import numpy as np
from ..market import STOCK, close_time
from .archive import digest, canonical


def snapshot_rows(snapshots):
    rows=[]
    for snap in snapshots:
        common={'currency':'USD','observation':snap.day.isoformat(),'available_at':close_time(snap.day).isoformat()}
        for asset,q in snap.quotes.items():
            fields={'series':'DEMO.EQ','kind':'equity','unit':'currency/share'} if asset==STOCK else {
                'series':'DEMO.OPT:'+digest(canonical([asset.kind,float(asset.strike),asset.expiry.isoformat(),asset.multiplier,asset.settlement])).upper(),
                'kind':'option','unit':'currency/share','underlying':'DEMO.EQ','strike':asset.strike,
                'expiry':asset.expiry.isoformat(),'right':asset.kind,'multiplier':asset.multiplier,'settlement':asset.settlement}
            rows.append(dict(common,**fields,bid=q.bid,ask=q.ask,available_at=q.available_at.isoformat()))
        rows.extend([dict(common,series='DEMO.USD.RATE',kind='rate',unit='decimal',value=snap.rate),
                     dict(common,series='DEMO.EQ.IV',kind='iv',unit='decimal',value=snap.vol)])
    return rows


def auxiliary_rows(days, seed=811):
    rng=np.random.default_rng(seed)
    eur_eq=80.; fx=1.1; rows=[]
    for i,day in enumerate(days):
        eur_eq*=float(np.exp(.009*rng.normal())); fx*=float(np.exp(.004*rng.normal()))
        common={'observation':day.isoformat(),'available_at':close_time(day).isoformat()}
        rows.extend([dict(common,series='DEMO.EU.EQ',kind='equity',currency='EUR',unit='currency/share',bid=eur_eq-.025,ask=eur_eq+.025),
                     dict(common,series='DEMO.EURUSD',kind='fx',currency='USD',unit='quote/base',bid=fx-.0001,ask=fx+.0001),
                     dict(common,series='DEMO.EUR.RATE',kind='rate',currency='EUR',unit='decimal',value=.018+.001*np.sin(i/15))])
        if i%20==0:
            publication=close_time(day)+timedelta(days=2)
            macro=dict(common,series='DEMO.MACRO',kind='macro',currency='XXX',unit='index',value=100+i*.08,available_at=publication.isoformat())
            rows.extend([macro,dict(macro,value=macro['value']+.35,available_at=(publication+timedelta(days=7)).isoformat())])
    return rows
