"""Synthetic long-dated call substitution: static exposures, no borrowing.

European cash-settled options; a distinct reserve yield is used only in the
closed-form experiments. The event-driven engine accrues at its market rate.
"""
from dataclasses import dataclass
from datetime import date
from math import exp, isfinite, log, sqrt
import numpy as np
import pandas as pd
from scipy.special import ndtr
from .pricing import price, greeks
from .market import Option, STOCK, weekdays, from_spots
from .engine import Order, Execution, run, fixed_orders


@dataclass(frozen=True)
class Substitution:
    spot: float = 100.
    strike: float = 100.
    maturity: float = 2.
    rate: float = .03
    volatility: float = .25
    yield_: float = .03

    def __post_init__(self):
        if not all(isfinite(v) for v in (self.spot, self.strike, self.maturity, self.rate, self.volatility, self.yield_)) or min(self.spot, self.strike, self.maturity, self.volatility) <= 0:
            raise ValueError('finite positive spot, strike, maturity and volatility required')

    @property
    def call(self):
        return price('call', self.spot, self.strike, self.maturity, self.rate, self.volatility)

    @property
    def put(self):
        return price('put', self.spot, self.strike, self.maturity, self.rate, self.volatility)

    @property
    def delta(self):
        return greeks('call', self.spot, self.strike, self.maturity, self.rate, self.volatility).delta

    @property
    def reserve(self):
        return self.spot - self.call

    def wealth(self, terminal_spot):
        """Equal initial capital S0; static fractional delta-matched stock.
        Amounts are per underlying unit; no transaction costs in this formula.
        """
        s = np.asarray(terminal_spot, dtype=float)
        if not np.isfinite(s).all() or (s < 0).any():
            raise ValueError('invalid terminal spot')
        growth = exp(self.yield_ * self.maturity)
        return np.stack((s, np.maximum(s-self.strike, 0)+self.reserve*growth,
                         self.delta*s+(1-self.delta)*self.spot*growth), axis=-1)

    def decomposition(self):
        """Legacy terminal_floor key: conditional reserve amount, not guaranteed if yield differs from rate."""
        pv_strike = self.strike * exp(-self.rate*self.maturity)
        return {'call': self.call, 'put': self.put, 'delta': self.delta,
                'reserve': self.reserve, 'pv_strike': pv_strike,
                'reserve_shortfall_vs_strike_bond': pv_strike-self.reserve,
                'terminal_floor': self.reserve*exp(self.yield_*self.maturity),
                'parity_error': self.call+pv_strike-self.spot-self.put}


STRATEGIES = ('Equity', 'Call + reserve', 'Initial-delta equity + reserve')
# Dates are synthetic business weekdays, not exchange calendars. Two years = 730 days.
ENTRY = date(2025, 1, 6)
EXPIRY = date(2027, 1, 6)
OBSERVATION = date(2025, 1, 3)
CAPITAL = 10200.
CONTRACT = Option('call', 100., EXPIRY)
# Piecewise log spot and linear implied vol. Knots are fixed before analysis.
SCENARIOS = {
    'Decline': ((100., 85., 65., 70., 60.), (.25,.32,.45,.36,.38)),
    'Decline / rebound': ((100., 72., 58., 85., 110.), (.25,.43,.50,.32,.24)),
    'Steady recovery': ((100., 102., 105., 108., 110.), (.25,.24,.23,.24,.24)),
    'Rally': ((100., 115., 135., 150., 165.), (.25,.24,.22,.21,.23)),
}


def scenario_market(name, *, flat_iv=False):
    if name not in SCENARIOS:
        raise ValueError('unknown scenario')
    days = [d for d in weekdays(OBSERVATION, 540) if d <= EXPIRY]
    t = np.array([(d-ENTRY).days/(EXPIRY-ENTRY).days for d in days])
    spots, ivs = SCENARIOS[name]
    knots = np.linspace(0, 1, len(spots))
    if flat_iv:
        ivs = (ivs[0],)*len(ivs)
    return from_spots(days, np.exp(np.interp(t,knots,np.log(spots))), (CONTRACT,),
                      rate=.03, vols=np.interp(t,knots,ivs))


def scenario_runs(*, flat_iv=False):
    """Same fixed orders under both execution modes; no rebalancing or borrowing."""
    model = Substitution()
    shares = round(100*model.delta)
    orders = (Order(STOCK,100), Order(CONTRACT,1), Order(STOCK,shares))
    runs = {}
    for scenario in SCENARIOS:
        market = scenario_market(scenario, flat_iv=flat_iv)
        for label, order in zip(STRATEGIES,orders):
            for mode in ('midpoint','bid/ask'):
                result = run(market, fixed_orders({OBSERVATION:[order]}), capital=CAPITAL,
                             execution=Execution(frictionless=mode=='midpoint'))
                fills = result.events[result.events.event=='fill']
                if len(fills)!=1 or fills.iloc[0].day!=ENTRY or (result.events.event=='reject').any():
                    raise RuntimeError('scenario trade failed')
                runs[scenario,label,mode]=result
    return runs


def scenario_summary(runs):
    records=[]
    for scenario in SCENARIOS:
        for label in STRATEGIES:
            result=runs[scenario,label,'bid/ask']; mid=runs[scenario,label,'midpoint']
            nav=result.daily.nav; entry=result.daily.loc[ENTRY]
            records.append(dict(scenario=scenario,strategy=label,entry_cash=entry.cash,
                entry_nav=entry.nav,terminal_nav=nav.iloc[-1],total_return=nav.iloc[-1]/CAPITAL-1,
                max_drawdown=(nav/nav.cummax()-1).min(),
                terminal_cost_drag=mid.daily.nav.iloc[-1]-nav.iloc[-1],
                max_account_error=max(result.daily.reconciliation_error.abs().max(),result.daily.lifetime_error.abs().max())))
    return pd.DataFrame(records)


def expected_terminal_wealth(model, drift, *, realized_vol=None):
    """Analytic lognormal expectation under specified physical or RN drift.
    This is not a forecast and does not depend on simulated outcomes.
    """
    if not isfinite(drift): raise ValueError('invalid drift')
    t=model.maturity; sig=model.volatility if realized_vol is None else realized_vol; s=model.spot; k=model.strike
    if not isfinite(sig) or sig<=0: raise ValueError("invalid realized volatility")
    forward_mean=s*exp(drift*t)
    d1=(log(s/k)+(drift+sig**2/2)*t)/(sig*sqrt(t)); d2=d1-sig*sqrt(t)
    payoff=forward_mean*ndtr(d1)-k*ndtr(d2)
    growth=exp(model.yield_*t)
    return np.array([forward_mean, payoff+model.reserve*growth,
                     model.delta*forward_mean+(1-model.delta)*s*growth])


def terminal_experiment(model=Substitution(), *, drift=.03, seed=8301, paths=40000, realized_vol=None):
    if type(paths) is not int or paths<2 or not isfinite(drift):
        raise ValueError('invalid simulation settings')
    rng=np.random.default_rng(seed); t=model.maturity; sig=model.volatility if realized_vol is None else realized_vol
    if not isfinite(sig) or sig<=0: raise ValueError("invalid realized volatility")
    spot=model.spot*np.exp((drift-sig**2/2)*t+sig*sqrt(t)*rng.standard_normal(paths))
    wealth=model.wealth(spot); reference=expected_terminal_wealth(model,drift,realized_vol=realized_vol)
    rows=[]
    for i,label in enumerate(STRATEGIES):
        w=wealth[:,i]; se=w.std(ddof=1)/sqrt(paths)
        diff=w-wealth[:,0]; dse=diff.std(ddof=1)/sqrt(paths)
        rows.append(dict(strategy=label,mean=w.mean(),analytic_mean=reference[i],mean_se=se,
             p05=np.quantile(w,.05),median=np.median(w),p95=np.quantile(w,.95),
             mean_diff_equity=diff.mean(),diff_se=dse,analytic_diff=reference[i]-reference[0],
             probability_above_equity=np.mean(diff>0)))
    return pd.DataFrame(rows),wealth


def path_diagnostics(runs, flat_runs):
    """Greek bridge after entry to minimum NAV or expiry, plus flat-IV counterfactual.

    This is local Taylor attribution, not a causal isolation of convexity.
    Realized volatility is the annualized sample SD of synthetic log returns.
    """
    records=[]
    for scenario in SCENARIOS:
        for label in STRATEGIES:
            daily=runs[scenario,label,'bid/ask'].daily.loc[ENTRY:]
            flat=flat_runs[scenario,label,'bid/ask'].daily.loc[ENTRY:]
            rv=np.diff(np.log(daily.spot)).std(ddof=1)*sqrt(252)
            trough=daily.nav.idxmin()
            for horizon,end in [('NAV minimum',trough),('expiry',EXPIRY)]:
                part=daily.loc[:end].iloc[1:]
                components={col:part[col].sum() for col in ('delta','gamma','vega','theta','greek_residual')}
                option_pnl=part.option_pnl.sum()
                if abs(sum(components.values())-option_pnl)>1e-8:
                    raise RuntimeError('Greek bridge does not reconcile')
                records.append(dict(scenario=scenario,strategy=label,horizon=horizon,date=end,
                    realized_vol=rv,iv_at_end=daily.loc[end,'iv'],option_pnl=option_pnl,**components,
                    bridge_error=sum(components.values())-option_pnl,
                    nav=daily.loc[end,'nav'],flat_iv_nav=flat.loc[end,'nav'],
                    max_drawdown=(daily.nav/daily.nav.cummax()-1).min(),
                    flat_iv_max_drawdown=(flat.nav/flat.nav.cummax()-1).min()))
    return pd.DataFrame(records)
