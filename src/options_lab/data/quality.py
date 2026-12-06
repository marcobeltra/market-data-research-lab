"""Point-in-time coverage and financial diagnostics (not a universal arbitrage gate)."""
from datetime import date
from math import exp
from ..market import close_time


def daily_diagnostics(store,days,*,required=('DEMO.EQ','DEMO.USD.RATE','DEMO.EQ.IV')):
    """Audit daily availability, underlying links and simple executable bounds.

    Bounds apply only to the zero-dividend synthetic European USD family.
    They use conservative stock bid/ask and executable option bid/ask sides.
    No extrapolation or forward filling. A diagnostic does not alter records.
    """
    out=[]
    for day in days:
        day_text=day.isoformat()
        rows=store.as_of(close_time(day).isoformat(),start=day_text,end=day_text)
        index={r['series']:r for r in rows}
        missing=sorted(set(required)-index.keys())
        orphan=violations=0
        for r in rows:
            if r['kind']!='option': continue
            under=index.get(r['underlying']); rate=index.get('DEMO.USD.RATE')
            if not under or under['kind']!='equity' or under['currency']!=r['currency']:
                orphan+=1; continue
            if r['currency']!='USD' or rate is None or rate['kind']!='rate': continue
            tau=(date.fromisoformat(r['expiry'])-day).days/365
            bond=r['strike']*exp(-rate['value']*tau)
            if r['right']=='call':
                low=max(under['bid']-bond,0); high=under['ask']
            else:
                low=max(bond-under['ask'],0); high=bond
            if r['ask']<low-1e-10 or r['bid']>high+1e-10: violations+=1
        out.append({'day':day_text,'visible_rows':len(rows),'missing_required':len(missing),
                    'orphan_options':orphan,'bound_violations':violations})
    return out
