"""Independent synthetic market and immutable, close-only observations."""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from math import isfinite, exp, sqrt
from types import MappingProxyType
import numpy as np
from .pricing import price, intrinsic

UTC = timezone.utc
STOCK = 'equity'

@dataclass(frozen=True)
class Option:
    kind: str
    strike: float
    expiry: date
    multiplier: int = 100
    settlement: str = 'cash'

    def __post_init__(self):
        if self.kind not in ('call','put') or self.settlement not in ('cash','physical') or not isfinite(self.strike) or self.strike <= 0 or type(self.multiplier) is not int or self.multiplier <= 0 or type(self.expiry) is not date:
            raise ValueError('invalid option specification')

    def tau(self, day):
        return max(0, (self.expiry-day).days)/365

    @property
    def label(self):
        return f'{self.kind} {self.strike:g} {self.expiry.isoformat()} x{self.multiplier} {self.settlement}'


def close_time(day):
    return datetime.combine(day, time(16), UTC)

@dataclass(frozen=True)
class Quote:
    observation: date
    available_at: datetime
    bid: float
    ask: float

    def checked(self, day, as_of):
        if self.observation != day or self.available_at.tzinfo is None or self.available_at < close_time(day) or self.available_at > as_of:
            raise ValueError('stale or unavailable quote')
        if not all(isfinite(x) for x in (self.bid,self.ask)) or self.bid < 0 or self.ask < self.bid:
            raise ValueError('invalid or crossed quote')
        return self

    @property
    def mid(self):
        return (self.bid+self.ask)/2

@dataclass(frozen=True)
class Snapshot:
    day: date
    rate: float
    vol: float
    quotes: object

    def __post_init__(self):
        if not isfinite(self.rate) or not isfinite(self.vol) or self.vol < 0:
            raise ValueError('invalid market factors')
        object.__setattr__(self,'quotes',MappingProxyType(dict(self.quotes)))

    def quote(self, asset):
        if asset not in self.quotes:
            raise ValueError('missing quote')
        q = self.quotes[asset].checked(self.day,close_time(self.day))
        if asset == STOCK and q.bid <= 0:
            raise ValueError('nonpositive stock quote')
        return q

    def quote_at(self, asset, observation):
        """Current-close-only query; future requests fail explicitly."""
        if observation > self.day:
            raise ValueError("future observation prohibited")
        if observation != self.day:
            raise ValueError("historical observation not available in current view")
        return self.quote(asset)

    @property
    def spot(self):
        return self.quote(STOCK).mid


def weekdays(start, count):
    if count < 1:
        raise ValueError('empty calendar')
    out=[]
    while len(out)<count:
        if start.weekday()<5:
            out.append(start)
        start+=timedelta(days=1)
    return out


def from_spots(days, spots, options=(), *, rate=.025, vols=.25, stock_half_spread=.04, option_half_spread=.08):
    """Construct quotes without external observations; spread symmetric about theoretical mid."""
    days=list(days); spots=list(spots); options=tuple(options)
    vols=[vols]*len(days) if np.isscalar(vols) else list(vols)
    if len(days)!=len(spots) or len(vols)!=len(days) or not days or sorted(set(days))!=days:
        raise ValueError('invalid dated inputs')
    if not all(isfinite(x) and x >= 0 for x in (stock_half_spread,option_half_spread)):
        raise ValueError('invalid spreads')
    if any(not isfinite(s) or s<=stock_half_spread for s in spots):
        raise ValueError('invalid spots')
    result=[]
    for d,s,v in zip(days,spots,vols):
        q={STOCK:Quote(d,close_time(d),s-stock_half_spread,s+stock_half_spread)}
        for o in options:
            if d>o.expiry:
                continue
            mid=price(o.kind,s,o.strike,o.tau(d),rate,v)
            half=0 if d==o.expiry else min(mid,option_half_spread)
            q[o]=Quote(d,close_time(d),mid-half,mid+half)
        result.append(Snapshot(d,rate,float(v),q))
    return tuple(result)


def generate(days, options=(), *, seed=421, initial_spot=100., drift=.04, path_vol=.22, base_iv=.26, rate=.025):
    """Lognormal spot with an independent, bounded stochastic IV state; not calibrated."""
    days=list(days)
    if not days or sorted(set(days))!=days or not all(isfinite(x) for x in (initial_spot,drift,path_vol,base_iv,rate)) or initial_spot<=0 or path_vol<0 or base_iv<=0:
        raise ValueError('invalid synthetic parameters')
    rng=np.random.default_rng(seed)
    spots=[initial_spot]; vols=[base_iv]
    for a,b in zip(days,days[1:]):
        dt=(b-a).days/365
        z,w=rng.standard_normal(2)
        spots.append(spots[-1]*exp((drift-path_vol**2/2)*dt+path_vol*sqrt(dt)*z))
        vols.append(float(np.clip(base_iv+.94*(vols[-1]-base_iv)+.009*(-.45*z+sqrt(1-.45**2)*w),.10,.65)))
    return from_spots(days,spots,options,rate=rate,vols=vols)
