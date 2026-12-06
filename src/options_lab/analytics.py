"""Path statistics with explicit calendar and risk-free convention."""
import numpy as np


def summarize(daily, annual_sessions=252):
    nav=daily.nav.astype(float)
    if not np.isfinite(nav).all() or (nav<=0).any() or annual_sessions<=0: raise ValueError('invalid NAV or annualization')
    returns=nav.pct_change().dropna(); years=(nav.index[-1]-nav.index[0]).days/365
    elapsed=np.array([(b-a).days/365 for a,b in zip(nav.index[:-1],nav.index[1:])])
    excess=returns.to_numpy()-np.expm1(daily.rate.iloc[:-1].to_numpy()*elapsed)
    std=excess.std(ddof=1) if len(excess)>1 else np.nan
    return {'total_return':nav.iloc[-1]/nav.iloc[0]-1,
            'cagr':(nav.iloc[-1]/nav.iloc[0])**(1/years)-1 if years>0 else np.nan,
            'annual_vol':returns.std(ddof=1)*np.sqrt(annual_sessions),
            'max_drawdown':(nav/nav.cummax()-1).min(),
            'annual_sharpe':excess.mean()/std*np.sqrt(annual_sessions) if std>0 else np.nan}
