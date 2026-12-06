"""Neutral, causal portfolio policies and exact performance bridges.

All strategies use the reviewed event engine, integer lots and next-close fills.
The delta comparator is a funded stock-only proxy, not a replication guarantee.
"""
from dataclasses import dataclass
from math import exp, floor, isfinite, sqrt, log
import numpy as np
import pandas as pd
from .engine import Order, Execution, run, fixed_orders
from .market import STOCK, from_spots, weekdays, Option
from .pricing import greeks, price
from scipy.special import ndtr
from .leaps import CAPITAL, CONTRACT, OBSERVATION, ENTRY, EXPIRY, SCENARIOS, scenario_market
from .statistics import estimate_sharpe, deflated_sharpe


@dataclass(frozen=True)
class AllocationRule:
    """Drawdown tiers trigger cumulative share targets; no selling or borrowing.

    Share targets are fixed at entry using reserve / entry spot, not retrospectively
    optimized. A rejection can be retried on later observations. No guarantee of fill.
    """
    thresholds: tuple[float, ...] = (.10, .20, .30)
    fractions: tuple[float, ...] = (.20, .40, .60)

    def __post_init__(self):
        object.__setattr__(self,"thresholds",tuple(self.thresholds))
        object.__setattr__(self,"fractions",tuple(self.fractions))
        if (not self.thresholds or len(self.thresholds)!=len(self.fractions)
                or any(not isfinite(x) or not 0<x<1 for x in (*self.thresholds,*self.fractions))
                or any(a>=b for a,b in zip(self.thresholds,self.thresholds[1:]))
                or any(a>=b for a,b in zip(self.fractions,self.fractions[1:]))):
            raise ValueError('strictly increasing thresholds and fractions in (0,1) required')


def _check_contract(contract):
    if not isinstance(contract,Option) or contract.kind!="call" or contract.settlement!="cash":
        raise ValueError("a cash-settled long call is required")


def _affordable(snapshot,account,execution):
    fill,fee=execution.terms(STOCK,1,snapshot.quote(STOCK))
    return max(0,floor(account.cash/(fill+fee)))


def allocation_policy(contract, rule=AllocationRule(), *, execution=Execution()):
    """Fresh state per run; only current visible snapshot and account used."""
    _check_contract(contract)
    submitted=False; initialized=False; peak=0.; budget_shares=0; target=0
    def decide(snapshot, account):
        nonlocal submitted, initialized, peak, budget_shares, target
        if snapshot.day>=contract.expiry: return []
        if not submitted:
            submitted=True
            return [Order(contract,1)]
        if account.positions.get(contract,0)!=1: return []
        if not initialized:
            peak=snapshot.spot
            budget_shares=floor(account.cash/snapshot.spot)
            initialized=True
        peak=max(peak,snapshot.spot)
        drawdown=1-snapshot.spot/peak
        for threshold, fraction in zip(rule.thresholds,rule.fractions):
            if drawdown>=threshold:
                target=max(target,floor(budget_shares*fraction))
        current=account.positions.get(STOCK,0)
        affordable=_affordable(snapshot,account,execution)
        quantity=min(max(0,target-current),affordable)
        return [Order(STOCK,quantity)] if quantity else []
    return decide


def delta_policy(contract, *, rebalance_every=5, execution=Execution()):
    """Stock-only comparator of passive call's delta (rounded, delayed, cash limited)."""
    _check_contract(contract)
    if type(rebalance_every) is not int or rebalance_every<1: raise ValueError('invalid rebalance interval')
    tick=0
    def decide(snapshot,account):
        nonlocal tick
        if snapshot.day>=contract.expiry: return []
        due=tick%rebalance_every==0
        tick+=1
        if not due: return []
        target=round(contract.multiplier*greeks(contract.kind,snapshot.spot,contract.strike,
                          contract.tau(snapshot.day),snapshot.rate,snapshot.vol).delta)
        current=account.positions.get(STOCK,0)
        q=target-current
        if q>0: q=min(q,_affordable(snapshot,account,execution))
        return [Order(STOCK,q)] if q else []
    return decide


def run_policies(market,contract,*,capital=CAPITAL,rule=AllocationRule(),execution=Execution()):
    """Each policy starts from equal capital and a fresh state."""
    _check_contract(contract)
    if len(market)<2 or market[1].day>=contract.expiry: raise ValueError("entry must precede expiry")
    first=market[0].day
    initial_delta=round(contract.multiplier*greeks(contract.kind,market[0].spot,contract.strike,
                        contract.tau(first),market[0].rate,market[0].vol).delta)
    policies={'Equity':fixed_orders({first:[Order(STOCK,contract.multiplier)]}),
              'Passive call':fixed_orders({first:[Order(contract,1)]}),
              'Static delta':fixed_orders({first:[Order(STOCK,initial_delta)]}),
              'Dynamic delta':delta_policy(contract,execution=execution),
              'Dynamic reserve':allocation_policy(contract,rule,execution=execution)}
    return {name:run(market,policy,capital=capital,execution=execution) for name,policy in policies.items()}


def exposure_weights(result,contract):
    """End-of-close spot-dollar delta / marked NAV; used only on the next interval."""
    holdings=result.holdings
    if holdings.empty: return pd.Series(0.,index=result.daily.index,name="delta_weight")
    stocks=holdings[holdings.asset==STOCK].set_index('day').quantity.reindex(result.daily.index,fill_value=0)
    calls=holdings[holdings.asset==contract.label].set_index('day').quantity.reindex(result.daily.index,fill_value=0)
    out=[]
    for (day,row),q,c in zip(result.daily.iterrows(),stocks,calls):
        delta=greeks(contract.kind,row.spot,contract.strike,contract.tau(day),row.rate,row.iv).delta if c and day<contract.expiry else 0.
        out.append((q+c*contract.multiplier*delta)*row.spot/row.nav)
    return pd.Series(out,index=result.daily.index,name='delta_weight')


def performance_bridge(active,benchmark,contract,*,capital=CAPITAL):
    """Exact return-difference bridge using lagged delta weights and cash hurdle.

    Average exposure is an ex-post descriptive decomposition, not a trading signal.
    Residual includes gamma/vega/theta, costs, changes within intervals and model error.
    Product telescoping links active-minus-benchmark wealth without order ambiguity.
    """
    a,b=active.daily,benchmark.daily
    if not a.index.equals(b.index) or not np.array_equal(a.spot,b.spot) or not np.array_equal(a.rate,b.rate):
        raise ValueError('common market required')
    dt=np.array([0.]+[(y-x).days/365 for x,y in zip(a.index,a.index[1:])])
    rf=np.expm1(a.rate.shift(1,fill_value=a.rate.iloc[0]).to_numpy()*dt)
    spot_excess=a.spot.pct_change().fillna(0).to_numpy()-rf
    gap=(exposure_weights(active,contract)-exposure_weights(benchmark,contract)).shift(1,fill_value=0).to_numpy()
    avg=gap[1:].mean()
    excess=a.return_.to_numpy()-b.return_.to_numpy()
    exposure=avg*spot_excess; timing=(gap-avg)*spot_excess
    residual=excess-exposure-timing
    # W_A - W_B = sum (r_A-r_B)*prod(A before)*prod(B after)
    ra=a.return_.to_numpy(); rb=b.return_.to_numpy()
    before=np.r_[1.,np.cumprod(1+ra)[:-1]]
    after=np.r_[np.cumprod((1+rb)[::-1])[::-1][1:],1.]
    linked=capital*before*after
    frame=pd.DataFrame({'spot_excess':spot_excess,'lagged_delta_gap':gap,'exposure':exposure,
                        'timing':timing,'residual':residual,'return_difference':excess,
                        'link_factor':linked},index=a.index)
    total={k:float(np.dot(frame[k],linked)) for k in ('exposure','timing','residual')}
    for k in ('exposure','timing','residual'):
        total['arithmetic_'+k]=float(capital*frame[k].sum())
    total['arithmetic_difference']=float(capital*excess.sum())
    total['compounding_adjustment']=sum(total[k] for k in ('exposure','timing','residual'))-total['arithmetic_difference']
    total['wealth_difference']=float(a.nav.iloc[-1]-b.nav.iloc[-1])
    total['error']=sum(total[k] for k in ('exposure','timing','residual'))-total['wealth_difference']
    return frame,total


def regime_market(seed,*,mean_reversion=0.,drift=.04,rv=.24,periods=126):
    """Paired lognormal vs mean-reverting log-deviation paths, flat IV 25%.

    Exact OU transition about a deterministic log trend. For k=0, GBM with drift.
    Short research window with long-dated call marked, not exercised at horizon.
    """
    if type(periods) is not int or periods<5 or not all(isfinite(x) for x in (mean_reversion,drift,rv)) or mean_reversion<0 or rv<=0:
        raise ValueError('invalid regime')
    days=weekdays(OBSERVATION,periods+1)
    if days[-1]>=EXPIRY: raise ValueError('research window must end before expiry')
    shocks=np.random.default_rng(seed).standard_normal(periods)
    deviation=0.; spots=[100.]
    for a,b,z in zip(days,days[1:],shocks):
        dt=(b-a).days/365; elapsed=(b-days[0]).days/365
        k=mean_reversion
        sd=rv*sqrt(dt if k==0 else -np.expm1(-2*k*dt)/(2*k))
        deviation=exp(-k*dt)*deviation+sd*z
        spots.append(100*exp((drift-rv**2/2)*elapsed+deviation))
    return from_spots(days,spots,(CONTRACT,),rate=.03,vols=.25)


REGIME_CAPITAL=11000.

def paired_regimes(seeds=tuple(range(9100,9132)),*,periods=252,drift=.04):
    records=[]
    for seed in seeds:
        for k in (0.,4.):
            market=regime_market(seed,mean_reversion=k,periods=periods,drift=drift)
            runs=run_policies(market,CONTRACT,capital=REGIME_CAPITAL)
            for label,result in runs.items():
                initial=result.events.query('event == "fill"')
                if initial.empty or initial.iloc[0].day!=market[1].day:
                    raise RuntimeError(f"initial order not filled: {seed}, {k}, {label}")
            passive=runs['Passive call'].daily.nav.iloc[-1]
            for label,result in runs.items():
                nav=result.daily.nav
                records.append(dict(seed=seed,k=k,policy=label,return_pct=100*(nav.iloc[-1]/REGIME_CAPITAL-1),
                                    excess_passive=nav.iloc[-1]-passive,drawdown_pct=100*(nav/nav.cummax()-1).min(),
                                    fills=int((result.events.event=='fill').sum()),rejects=int((result.events.event=='reject').sum())))
    return pd.DataFrame(records)


def strategy_search(*,train_seed=9201,holdout_seed=9301,periods=252):
    """Actual engine search; select on training excess over cash, freeze rule for holdout.

    DSR is a sensitivity with an IID-normal reference dispersion, not calibrated for
    correlated strategies, nonstationarity or the actual return process.
    """
    if train_seed==holdout_seed: raise ValueError('independent holdout seed required')
    # Predeclared distinct thresholds; fractions fixed. No tuning after holdout.
    rules=[AllocationRule(tuple(v)) for v in ((.04,.08,.12),(.08,.14,.20),(.12,.20,.28),(.16,.24,.32))]
    train=regime_market(train_seed,mean_reversion=0.,periods=periods)
    hold=regime_market(holdout_seed,mean_reversion=0.,periods=periods)
    def checked(m, policy):
        result = run(m, policy, capital=REGIME_CAPITAL)
        fills = result.events.query('event == "fill"')
        if fills.empty or fills.iloc[0].day != m[1].day or fills.iloc[0].asset != CONTRACT.label:
            raise RuntimeError("initial call order not filled")
        return result
    def passive(m):
        return checked(m, fixed_orders({m[0].day: [Order(CONTRACT, 1)]}))
    def active(m, rule):
        return checked(m, allocation_policy(CONTRACT, rule))
    def differences(a,b): return (a.daily.return_-b.daily.return_).iloc[1:].to_numpy()
    def excess(a):
        daily=a.daily
        dt=np.array([(b-a).days/365 for a,b in zip(daily.index,daily.index[1:])])
        return daily.return_.iloc[1:].to_numpy()-np.expm1(daily.rate.iloc[:-1].to_numpy()*dt)
    train_passive=passive(train); hold_passive=passive(hold)
    arrays=[]; rows=[]
    for i,rule in enumerate(rules):
        r=active(train,rule); x=excess(r); arrays.append(x)
        trade_count=int(((r.events.event=="fill") & (r.events.asset==STOCK)).sum())
        mean_active=float(differences(r,train_passive).mean())
        try: estimate=estimate_sharpe(x)
        except ValueError:
            rows.append(dict(rule=i,thresholds=str(rule.thresholds),periodic_sr=np.nan,psr=np.nan,dsr_iid_reference=np.nan,stock_fills=trade_count,mean_active_return=mean_active)); continue
        dsr,_=deflated_sharpe(x,len(rules),sqrt((len(x)-1)/(len(x)*(len(x)-3))))
        rows.append(dict(rule=i,thresholds=str(rule.thresholds),periodic_sr=estimate.periodic,psr=estimate.psr(),dsr_iid_reference=dsr,stock_fills=trade_count,mean_active_return=mean_active))
    table=pd.DataFrame(rows)
    if not table.periodic_sr.notna().any(): raise ValueError('all trials degenerate')
    winner=int(table.loc[table.periodic_sr.idxmax(),'rule'])
    held=active(hold,rules[winner]); y=differences(held,hold_passive)
    try: h=estimate_sharpe(excess(held)); hsr=h.periodic; hpsr=h.psr()
    except ValueError: hsr=hpsr=np.nan
    return table,dict(winner=winner,holdout_sr=hsr,holdout_psr=hpsr,holdout_mean_active=float(y.mean()),holdout_terminal_difference=float(held.daily.nav.iloc[-1]-hold_passive.daily.nav.iloc[-1]),mean_trial_correlation=float(np.corrcoef(arrays)[np.triu_indices(len(arrays),1)].mean())),arrays[winner],y


def stationary_bootstrap_mean(values,*,mean_block=8.,replications=2000,seed=9401):
    """Circular stationary bootstrap (geometric block length), paired difference input.

    Percentile interval is conditional and exploratory; path-dependent returns need
    not be stationary. No post-selection coverage or strategy performance guarantee.
    """
    x=np.asarray(values,dtype=float)
    if x.ndim!=1 or len(x)<4 or not np.isfinite(x).all() or not isfinite(mean_block) or not 1<=mean_block<=len(x) or type(replications) is not int or replications<2:
        raise ValueError('invalid bootstrap input')
    rng=np.random.default_rng(seed); n=len(x)
    indices=rng.integers(n,size=replications); sums=x[indices].copy()
    for _ in range(1,n):
        restart=rng.random(replications)<1/mean_block
        indices=np.where(restart,rng.integers(n,size=replications),(indices+1)%n)
        sums+=x[indices]
    means=sums/n
    return dict(mean=float(x.mean()),se=float(means.std(ddof=1)),low=float(np.quantile(means,.025)),high=float(np.quantile(means,.975)))


def discrete_hedge_experiment(*, seed=9501, paths=2048, finest=256, steps=(16,64,256),
                              spot=100., strike=100., maturity=2., rate=.03, vol=.25):
    """Idealized frictionless self-financing call replication, separate from engine.

    Fractional shares; cash may be negative and earns/pays the same r. Midpoint
    rebalancing at the observed time is an analytical convention, not a fill model.
    Nested grids share Brownian increments, terminal spot and payoff. Errors are
    hedge wealth minus call payoff (per share); no claim of monotonicity per path.
    """
    if (type(paths) is not int or paths<2 or type(finest) is not int or finest<1
        or not steps or any(type(n) is not int or n<1 or finest%n for n in steps)
        or not all(isfinite(x) for x in (spot,strike,maturity,rate,vol)) or min(spot,strike,maturity,vol)<=0):
        raise ValueError('invalid hedge experiment')
    rng=np.random.default_rng(seed)
    dt=maturity/finest
    log_increments=(rate-vol**2/2)*dt+vol*sqrt(dt)*rng.standard_normal((paths,finest))
    full=spot*np.exp(np.c_[np.zeros(paths),np.cumsum(log_increments,axis=1)])
    premium=price('call',spot,strike,maturity,rate,vol)
    rows=[]
    for n in steps:
        grid=full[:,::finest//n]; step=maturity/n
        delta=np.full(paths,ndtr((log(spot/strike)+(rate+vol**2/2)*maturity)/(vol*sqrt(maturity))))
        cash=premium-delta*spot; min_cash=float(cash.min())
        for t in range(1,n):
            cash*=exp(rate*step)
            tau=maturity-t*step
            new_delta=ndtr((np.log(grid[:,t]/strike)+(rate+vol**2/2)*tau)/(vol*sqrt(tau)))
            cash-=(new_delta-delta)*grid[:,t]
            delta=new_delta; min_cash=min(min_cash,float(cash.min()))
        wealth=cash*exp(rate*step)+delta*grid[:,-1]
        error=wealth-np.maximum(grid[:,-1]-strike,0)
        rows.append(dict(rebalances=n,mean_error=float(error.mean()),mean_abs_error=float(abs(error).mean()),
                         rmse=float(np.sqrt(np.mean(error**2))),p05=float(np.quantile(error,.05)),
                         p95=float(np.quantile(error,.95)),min_financing_balance=min_cash))
    return pd.DataFrame(rows)


def ar1_bootstrap_calibration(*, seed=9601, samples=160, periods=126, replications=400,
                              phis=(0.,.35), blocks=(1,5,20)):
    """Known-zero-mean, unit-variance stationary Gaussian AR(1) control.

    Compare average conditional bootstrap SE to exact finite-sample mean SE.
    Coverage frequencies are estimates over independent paths; no uniform coverage
    claim. Innovations shared between phi settings only, not across paths.
    """
    if (type(samples) is not int or samples<2 or type(periods) is not int or periods<4
        or any(not isfinite(phi) or abs(phi)>=1 for phi in phis)):
        raise ValueError('invalid AR(1) calibration')
    rng=np.random.default_rng(seed); innovations=rng.normal(size=(samples,periods))
    seeds=rng.integers(0,2**32,size=samples)
    rows=[]
    for phi in phis:
        x=innovations.copy()
        for t in range(1,periods): x[:,t]=phi*x[:,t-1]+sqrt(1-phi**2)*innovations[:,t]
        lags=np.arange(1,periods)
        truth=sqrt((periods+2*np.sum((periods-lags)*phi**lags))/periods**2)
        for block in blocks:
            boot=[stationary_bootstrap_mean(row,mean_block=block,replications=replications,seed=int(s))
                  for row,s in zip(x,seeds)]
            cover=np.array([b['low']<=0<=b['high'] for b in boot]); se=np.array([b['se'] for b in boot])
            rows.append(dict(phi=phi,mean_block=block,samples=samples,exact_se=truth,
                             mean_boot_se=float(se.mean()),se_ratio=float(se.mean()/truth),
                             coverage=float(cover.mean()),covered=int(cover.sum())))
    return pd.DataFrame(rows)
