"""Additive daily contributions and explicit logarithmic vs compounded linking."""
import numpy as np
import pandas as pd


def link(returns, components):
    r=np.asarray(returns,dtype=float); a=np.asarray(components,dtype=float)
    if r.ndim!=1 or not len(r) or a.ndim!=2 or len(a)!=len(r) or not np.isfinite(r).all() or not np.isfinite(a).all() or (r<=-1).any():
        raise ValueError('invalid linking inputs')
    if not np.allclose(a.sum(axis=1),r,rtol=1e-10,atol=1e-12): raise ValueError('components do not reconcile')
    logs=np.log1p(r); weights=np.ones_like(r); np.divide(logs,r,out=weights,where=r!=0)
    linked=(weights[:,None]*a).sum(axis=0); total_log=logs.sum(); compounded=np.expm1(total_log)
    if not np.isfinite(compounded): raise ValueError('compounded return overflow')
    scale=compounded/total_log if total_log!=0 else 1.
    return pd.DataFrame({'log_contribution':linked,'compounded_contribution':linked*scale},index=getattr(components,'columns',None))


def daily_contributions(daily, capital):
    prev=daily.nav.shift(1,fill_value=capital)
    if (prev<=0).any(): raise ValueError('nonpositive starting NAV')
    return daily[['equity_pnl','option_pnl','interest','slippage','fees']].div(prev,axis=0)
