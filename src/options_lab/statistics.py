"""Sharpe inference for IID periodic excess returns; no automatic trial-count inference."""
from dataclasses import dataclass
from math import sqrt, isfinite, exp
import numpy as np
import pandas as pd
from scipy.stats import norm

@dataclass(frozen=True)
class SharpeEstimate:
    n: int
    periodic: float
    skewness: float
    kurtosis: float  # Pearson, not excess
    standard_error: float

    def psr(self, benchmark=0.):
        """Asymptotic one-sided confidence score, not a posterior probability."""
        if not isfinite(benchmark): raise ValueError('nonfinite periodic benchmark')
        return float(norm.cdf((self.periodic-benchmark)/self.standard_error))


def _moments(x):
    # Central moments with divisor n; sample standard deviation with divisor n-1.
    n=x.shape[-1]
    centered=x-x.mean(axis=-1,keepdims=True)
    variance=np.mean(centered**2,axis=-1)
    if np.any(np.max(x,axis=-1)==np.min(x,axis=-1)) or np.any(~np.isfinite(variance)) or np.any(variance<=0): raise ValueError('degenerate sample variance')
    z=centered/np.sqrt(variance)[...,None]
    s=x.mean(axis=-1)/np.sqrt(variance*n/(n-1))
    skew=np.mean(z**3,axis=-1); kurt=np.mean(z**4,axis=-1)
    radicand=1-skew*s+(kurt-1)*s*s/4
    if np.any(~np.isfinite(radicand)) or np.any(radicand<=0): raise ValueError('degenerate Sharpe standard error')
    return s,skew,kurt,np.sqrt(radicand/(n-1))


def estimate_sharpe(excess):
    x=np.asarray(excess,dtype=float)
    if x.ndim!=1 or len(x)<4 or not np.isfinite(x).all(): raise ValueError('need at least four finite periodic excess returns')
    return SharpeEstimate(len(x),*(float(z) for z in _moments(x)))


def expected_max_sharpe(independent_trials, null_sd, *, null_mean=0.):
    """Extreme-value approximation under Gaussian trial Sharpe estimates.

    Trial count is explicitly assumed (or externally justified effective count).
    null_sd is the dispersion of *periodic* Sharpe estimates, not return volatility.
    Single trial uses the null mean. Approximation is most useful for many trials.
    """
    if isinstance(independent_trials,bool) or not isfinite(independent_trials) or independent_trials<1 or (1<independent_trials<2):
        raise ValueError('trial count must equal one or be at least two')
    if not isfinite(null_sd) or null_sd<=0 or not isfinite(null_mean): raise ValueError('invalid trial null distribution')
    if independent_trials==1: return float(null_mean)
    gamma=0.5772156649015329
    n=independent_trials
    return float(null_mean+null_sd*((1-gamma)*norm.isf(1/n)+gamma*norm.isf(1/(n*exp(1)))))


def deflated_sharpe(excess, independent_trials, null_sd, *, null_mean=0.):
    estimate=estimate_sharpe(excess)
    hurdle=expected_max_sharpe(independent_trials,null_sd,null_mean=null_mean)
    return estimate.psr(hurdle),hurdle


def selection_experiment(*, seed=7081, replications=1200, periods=252, trials=32, rho=0.):
    """Null search with independent holdout; common Gaussian factor across candidates.

    All returns have true mean zero. IID through time; correlation only across trials.
    Memory is bounded by replication loop. Uses the IID-normal null Sharpe SD
    sqrt((periods-1)/(periods*(periods-3))), from Student t with periods-1 df.
    The independent trial hurdle is a sensitivity scenario when rho > 0.
    """
    if any(type(n) is not int or n<1 for n in (replications,periods,trials)) or periods<4 or trials<2 or not 0<=rho<=1:
        raise ValueError('invalid experiment dimensions or correlation')
    rng=np.random.default_rng(seed)
    sd=sqrt((periods-1)/(periods*(periods-3)))
    hurdle=expected_max_sharpe(trials,sd)
    rows=[]
    for _ in range(replications):
        # Predeclare volatility at 1% per observation. Holdout is not used to select.
        x=.01*(sqrt(rho)*rng.standard_normal((1,periods))+sqrt(1-rho)*rng.standard_normal((trials,periods)))
        ratios=x.mean(axis=1)/x.std(axis=1,ddof=1)
        winner=int(np.argmax(ratios)); e=estimate_sharpe(x[winner]); first=estimate_sharpe(x[0])
        holdout=.01*rng.standard_normal(periods)  # marginal distribution of selected trial on fresh observations
        h=estimate_sharpe(holdout)
        rows.append((first.periodic,e.periodic,h.periodic,first.psr(),e.psr(),e.psr(hurdle),h.psr(),winner))
    return pd.DataFrame(rows,columns=['predeclared_sr','selected_sr','holdout_sr','predeclared_psr','selected_psr','selected_dsr_independent','holdout_psr','winner'])


def dependence_experiment(*, seed=7082, replications=1200, periods=252, phis=(0.,.35)):
    """Stationary Gaussian AR(1) null. Deliberately apply IID PSR out of scope.

    Shared innovations are a paired comparison, not independent samples by phi.
    No autocorrelation adjustment or claim of calibrated inference is made.
    """
    if type(replications) is not int or replications<1 or type(periods) is not int or periods<4:
        raise ValueError('invalid dimensions')
    rng=np.random.default_rng(seed); z=rng.standard_normal((replications,periods))
    rows=[]
    for phi in phis:
        if not isfinite(phi) or abs(phi)>=1: raise ValueError('nonstationary AR coefficient')
        x=np.empty_like(z)
        # Stationary marginal at the first observation, then independent innovations.
        x[:,0]=z[:,0]
        for t in range(1,periods): x[:,t]=phi*x[:,t-1]+sqrt(1-phi**2)*z[:,t]
        s,_,_,se=_moments(x*.01); scores=norm.cdf(s/se)
        lhs=x[:,:-1]-x[:,:-1].mean(axis=1,keepdims=True)
        rhs=x[:,1:]-x[:,1:].mean(axis=1,keepdims=True)
        lag1=np.sum(lhs*rhs,axis=1)/np.sqrt(np.sum(lhs**2,axis=1)*np.sum(rhs**2,axis=1))
        rows.append(dict(phi=phi,replications=replications,passes=int((scores>=.95).sum()),
                         annual_sharpe_sd=s.std(ddof=1)*sqrt(252),mean_lag1=float(lag1.mean()),
                         standardized_second_moment=float(np.mean(x*x))))
    return pd.DataFrame(rows)


def iid_null_calibration(*, seed=7083, replications=40000, periods=252):
    """Independent, fixed-seed Gaussian null calibration, separate from selection.

    Wilson intervals measure Monte Carlo uncertainty, not uncertainty in returns.
    Batch generation bounds memory. The original selection seed is unchanged.
    """
    from scipy.stats import binomtest
    if type(replications) is not int or replications<1 or type(periods) is not int or periods<4:
        raise ValueError('invalid calibration dimensions')
    rng=np.random.default_rng(seed)
    passes=0
    for start in range(0,replications,512):
        x=rng.standard_normal((min(512,replications-start),periods))
        s,_,_,se=_moments(x)
        passes+=int(np.sum(norm.cdf(s/se)>=.95))
    ci=binomtest(passes,replications).proportion_ci(.95,method='wilson')
    return dict(seed=seed,periods=periods,replications=replications,passes=passes,
                rate=passes/replications,lower=ci.low,upper=ci.high)
