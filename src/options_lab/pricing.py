"""European spot Black–Scholes–Merton, zero dividends, ACT/365."""
from dataclasses import dataclass
from math import exp, log, sqrt, isfinite, pi
from scipy.special import ndtr
from scipy.optimize import brentq


def _check(kind, spot, strike, tau, rate, vol):
    if kind not in ('call', 'put'):
        raise ValueError('unknown option kind')
    if not all(isfinite(x) for x in (spot, strike, tau, rate, vol)) or min(spot, strike) <= 0 or min(tau, vol) < 0:
        raise ValueError('invalid pricing input')
    if not isfinite(strike * exp(-rate * tau)) or strike * exp(-rate * tau) <= 0:
        raise ValueError('invalid discounted strike')


def intrinsic(kind, spot, strike):
    _check(kind, spot, strike, 0, 0, 0)
    return max(0., spot-strike if kind == 'call' else strike-spot)


def bounds(kind, spot, strike, tau, rate):
    _check(kind, spot, strike, tau, rate, 0)
    if tau == 0:
        v = intrinsic(kind, spot, strike)
        return v, v
    kpv = strike * exp(-rate*tau)
    return (max(0., spot-kpv), spot) if kind == 'call' else (max(0., kpv-spot), kpv)


def price(kind, spot, strike, tau, rate, vol):
    _check(kind, spot, strike, tau, rate, vol)
    lo, hi = bounds(kind, spot, strike, tau, rate)
    if tau == 0 or vol == 0:
        return lo
    d1 = (log(spot/strike)+(rate+vol*vol/2)*tau)/(vol*sqrt(tau))
    d2 = d1-vol*sqrt(tau)
    kpv = strike*exp(-rate*tau)
    val = spot*ndtr(d1)-kpv*ndtr(d2) if kind=='call' else kpv*ndtr(-d2)-spot*ndtr(-d1)
    return float(min(hi, max(lo, val)))


def implied_vol(kind, spot, strike, tau, rate, premium, *, max_vol=5., atol=1e-8):
    """Return a finite root; expiry and non-identifiable/numerically flat roots fail."""
    _check(kind, spot, strike, tau, rate, max_vol)
    if not isfinite(premium) or not isfinite(atol) or atol <= 0 or max_vol <= 0 or tau == 0:
        raise ValueError('IV not identifiable or invalid inputs')
    lo, hi = bounds(kind, spot, strike, tau, rate)
    if premium < lo or premium >= hi:
        raise ValueError('premium outside finite-volatility bounds')
    if premium-lo <= atol:
        raise ValueError('premium too close to lower bound for identifiable IV')
    if hi-premium <= atol:
        raise ValueError('premium too close to upper bound for identifiable IV')
    f = lambda v: price(kind, spot, strike, tau, rate, v)-premium
    if f(max_vol) < 0:
        raise ValueError('IV outside declared bracket')
    root = brentq(f, 0., max_vol, xtol=1e-13)
    if abs(f(root)) > atol:
        raise ArithmeticError('IV repricing tolerance not met')
    return root


@dataclass(frozen=True)
class Greeks:
    delta: float
    gamma: float
    vega: float  # per 1.0 absolute volatility
    theta: float  # per year of elapsed calendar time


def greeks(kind, spot, strike, tau, rate, vol):
    _check(kind, spot, strike, tau, rate, vol)
    if min(tau, vol) == 0:
        raise ValueError('Greeks undefined or not supported at degenerate boundary')
    d1=(log(spot/strike)+(rate+vol*vol/2)*tau)/(vol*sqrt(tau))
    d2=d1-vol*sqrt(tau)
    density=exp(-d1*d1/2)/sqrt(2*pi)
    disc=exp(-rate*tau)
    common=-spot*density*vol/(2*sqrt(tau))
    return Greeks(float(ndtr(d1) if kind=='call' else ndtr(d1)-1),
                  density/(spot*vol*sqrt(tau)), spot*density*sqrt(tau),
                  float(common-rate*strike*disc*ndtr(d2) if kind=='call' else common+rate*strike*disc*ndtr(-d2)))
