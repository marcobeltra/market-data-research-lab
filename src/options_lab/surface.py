"""European option-chain calibration and finite-grid arbitrage diagnostics.

No extrapolation; weighted quadratic total-variance fits on each expiry and
linear total-variance interpolation. Diagnostics are not a global guarantee.
"""
from dataclasses import dataclass
from math import exp, log, sqrt, isfinite
import numpy as np
import pandas as pd
from .pricing import price, implied_vol
from scipy.special import ndtr
from scipy.optimize import brentq


@dataclass(frozen=True, slots=True)
class ChainQuote:
    tau: float
    strike: float
    right: str
    bid: float
    ask: float
    def __post_init__(self):
        if (self.right not in ('call','put') or not all(isfinite(x) for x in (self.tau,self.strike,self.bid,self.ask))
                or min(self.tau,self.strike)<=0 or self.bid<0 or self.ask<self.bid):
            raise ValueError('invalid option chain quote')
    @property
    def mid(self): return (self.bid+self.ask)/2


def _pairs(quotes):
    result={}
    for q in quotes:
        group=result.setdefault((q.tau,q.strike),{})
        if q.right in group: raise ValueError('duplicate chain key')
        group[q.right]=q
    return result


def estimate_forwards(quotes, rates):
    """Known discount factors; inverse squared parity-interval widths.

    Forward interval intersection is an executable parity consistency check
    conditional on the supplied discount factors, not a confidence interval.
    """
    groups={}
    for (t,k),pair in _pairs(quotes).items():
        if set(pair)!={'call','put'}: continue
        c,p=pair['call'],pair['put']; growth=exp(rates[t]*t)
        mid=k+growth*(c.mid-p.mid)
        lo=k+growth*(c.bid-p.ask); hi=k+growth*(c.ask-p.bid)
        groups.setdefault(t,[]).append((mid,lo,hi))
    rows=[]
    for t,values in sorted(groups.items()):
        x=np.array(values); weight=1/np.maximum(x[:,2]-x[:,1],1e-6)**2
        lo=max(x[:,1]); hi=min(x[:,2]); estimate=float(np.average(x[:,0],weights=weight))
        consistent=bool(lo<=hi+1e-10)
        if consistent and lo<=hi: estimate=float(np.clip(estimate,lo,hi))
        if estimate<=0: raise ValueError('nonpositive estimated forward')
        rows.append(dict(tau=t,forward=estimate,lower=lo,upper=hi,consistent=consistent,pairs=len(x)))
    if not rows: raise ValueError('no matched call-put pairs')
    return pd.DataFrame(rows).set_index('tau')


def invert_chain(quotes,rates,forwards):
    """OTM quotes only (ATM call by convention); retain rejected inversion counts."""
    rows=[]; rejects=[]
    for (t,k),pair in sorted(_pairs(quotes).items()):
        if t not in forwards.index or not bool(forwards.loc[t,'consistent']):
            rejects.append((t,k,'missing or inconsistent forward')); continue
        f=float(forwards.loc[t,'forward']); r=rates[t]; s=f*exp(-r*t)
        right='put' if k<f*(1-1e-12) else 'call'
        if right not in pair: rejects.append((t,k,'missing OTM quote')); continue
        q=pair[right]
        try: iv=implied_vol(right,s,k,t,r,q.mid)
        except (ValueError,ArithmeticError) as exc: rejects.append((t,k,str(exc))); continue
        endpoints=[]
        for premium in (q.bid,q.ask):
            try: endpoints.append(implied_vol(right,s,k,t,r,premium))
            except (ValueError,ArithmeticError): endpoints.append(float('nan'))
        rows.append(dict(tau=t,strike=k,k=log(k/f),right=right,iv=iv,bid_iv=endpoints[0],ask_iv=endpoints[1],
                         total_variance=t*iv**2,spread=q.ask-q.bid))
    return pd.DataFrame(rows),pd.DataFrame(rejects,columns=['tau','strike','reason'])


@dataclass(frozen=True)
class Smile:
    tau: float
    coefficients: tuple
    lower: float
    upper: float
    def variance(self,k):
        if not self.lower-1e-12<=k<=self.upper+1e-12: raise ValueError('strike extrapolation prohibited')
        w=float(np.polynomial.polynomial.polyval(k,self.coefficients))
        if not isfinite(w) or w<=0: raise ValueError('nonpositive fitted variance')
        return w


@dataclass(frozen=True)
class Surface:
    smiles: tuple
    def __post_init__(self):
        t=[s.tau for s in self.smiles]
        if len(t)<2 or sorted(set(t))!=t: raise ValueError('invalid surface maturity grid')
    def support(self,t):
        """Return common observed log-moneyness support for requested maturity."""
        for s in self.smiles:
            if t==s.tau: return s.lower,s.upper
        for a,b in zip(self.smiles,self.smiles[1:]):
            if a.tau<t<b.tau: return max(a.lower,b.lower),min(a.upper,b.upper)
        raise ValueError('maturity extrapolation prohibited')

    def iv(self,t,k):
        if not isfinite(t) or not isfinite(k) or t<self.smiles[0].tau or t>self.smiles[-1].tau:
            raise ValueError('maturity extrapolation prohibited')
        for s in self.smiles:
            if t==s.tau: return sqrt(s.variance(k)/t)
        for a,b in zip(self.smiles,self.smiles[1:]):
            if a.tau<t<b.tau:
                x=(t-a.tau)/(b.tau-a.tau)
                return sqrt(((1-x)*a.variance(k)+x*b.variance(k))/t)
        raise ValueError('invalid maturity')


def fit_surface(points, *, penalty=1e-5):
    """Regularized weighted least squares in total variance; no arbitrage claim."""
    if not isfinite(penalty) or penalty<0: raise ValueError('invalid penalty')
    smiles=[]
    for t,group in points.groupby('tau',sort=True):
        g=group.sort_values('k'); k=g.k.to_numpy(); y=g.total_variance.to_numpy()
        if len(k)<4 or len(np.unique(k))!=len(k) or not np.isfinite(np.r_[k,y,t]).all() or t<=0 or np.any(y<=0): raise ValueError('insufficient distinct smile points')
        width=t*(g.ask_iv.to_numpy()**2-g.bid_iv.to_numpy()**2)
        good=np.isfinite(width)&(width>=0)
        if good.sum()<4: raise ValueError('insufficient identifiable bid/ask IV intervals')
        k=k[good]; y=y[good]; width=width[good]
        weights=1/np.maximum(width,1e-5)**2; weights/=weights.mean()
        X=np.column_stack([np.ones(len(k)),k,k*k]); w=np.sqrt(weights)
        A=np.vstack([X*w[:,None],[0,0,sqrt(penalty)]]); b=np.r_[y*w,0.]
        coefs=np.linalg.lstsq(A,b,rcond=None)[0]
        if not np.all(np.isfinite(coefs)): raise ValueError('invalid fit')
        smile=Smile(float(t),tuple(coefs),float(k.min()),float(k.max()))
        candidates=[smile.lower,smile.upper]
        if coefs[2]>0 and smile.lower<-coefs[1]/(2*coefs[2])<smile.upper: candidates.append(-coefs[1]/(2*coefs[2]))
        for x in candidates: smile.variance(x)
        smiles.append(smile)
    return Surface(tuple(smiles))


def strike_diagnostics(strikes, bids, asks, discount, *, tolerance=1e-9):
    """Conservative executable vertical and unequal-strike butterfly checks."""
    k,b,a=map(lambda x:np.asarray(x,dtype=float),(strikes,bids,asks))
    if (len(k)<3 or len(k)!=len(b) or len(b)!=len(a) or not np.isfinite(np.r_[k,b,a,discount,tolerance]).all()
            or discount<=0 or tolerance<0 or np.any(np.diff(k)<=0) or np.any(b<0) or np.any(a<b)):
        raise ValueError('invalid strike diagnostic input')
    d=np.diff(k); mid=(a+b)/2; slopes=np.diff(mid)/d
    weights=(k[2:]-k[1:-1])/(k[2:]-k[:-2])
    return dict(mid_monotonic=int(np.sum(slopes>tolerance)),mid_slope=int(np.sum(slopes<-discount-tolerance)),
                mid_butterfly=int(np.sum(np.diff(slopes)<-tolerance)),
                executable_monotonic=int(np.sum(b[1:]-a[:-1]>tolerance)),
                executable_slope=int(np.sum(b[:-1]-a[1:]-discount*d>tolerance)),
                executable_butterfly=int(np.sum(b[1:-1]-weights*a[:-2]-(1-weights)*a[2:]>tolerance)))


def surface_diagnostics(surface,rates, *, nodes=81):
    """Finite grid, zero-dividend constant carry per expiry, normalized forward call."""
    if type(nodes) is not int or nodes<3: raise ValueError('invalid grid size')
    lo=max(s.lower for s in surface.smiles); hi=min(s.upper for s in surface.smiles)
    if lo>=hi: raise ValueError('no common moneyness support')
    k=np.linspace(lo,hi,nodes); w=[]; rows=[]
    for s in surface.smiles:
        t=s.tau; rate=rates[t]; discount=exp(-rate*t)
        # Forward=1; spot=discount, strike=exp(k), call normalized by discount.
        vol=np.array([surface.iv(t,x) for x in k]); w.append(t*vol**2)
        c=np.array([price('call',discount,exp(x),t,rate,v)/discount for x,v in zip(k,vol)])
        rows.append(dict(tau=t,**strike_diagnostics(np.exp(k),c,c,1.)))
    return pd.DataFrame(rows),int(np.sum(np.diff(np.array(w),axis=0)<-1e-9))


def delta_slice(surface,t,targets):
    """Map to unadjusted zero-dividend call delta, with a finite monotonicity check.

    No extrapolation or premium-adjusted delta. Unsupported targets remain NaN.
    """
    lo,hi=surface.support(t)
    if lo>=hi: raise ValueError('no common support')
    def delta(k):
        vol=surface.iv(t,k); w=vol*vol*t
        return float(ndtr((-k+.5*w)/sqrt(w)))
    sample=np.array([delta(x) for x in np.linspace(lo,hi,201)])
    if np.any(np.diff(sample)>=0): raise ValueError('delta mapping is not decreasing on diagnostic grid')
    rows=[]
    for target in targets:
        if not isfinite(target) or not 0<target<1: raise ValueError('invalid call delta')
        if not sample[-1]<=target<=sample[0]:
            rows.append(dict(tau=t,call_delta=target,k=float('nan'),iv=float('nan'),supported=False)); continue
        k=brentq(lambda x:delta(x)-target,lo,hi)
        rows.append(dict(tau=t,call_delta=target,k=k,iv=surface.iv(t,k),supported=True))
    return pd.DataFrame(rows)
