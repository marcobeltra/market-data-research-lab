"""Independent event-log cash replay and persisted dynamic policy audit.

Does not use engine Ledger/mark, checks fills against quote side and expiry
against elementary payoff, and reconstructs every marked NAV from cash + units.
Strategy target correctness is tested separately; event-log replay is conditional
on the recorded order quantities, not a fully independent strategy simulator.
"""
import argparse
import json
from math import exp
from pathlib import Path
import sys
import tempfile
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from options_lab.dynamic import (run_policies, performance_bridge, paired_regimes, strategy_search,
    stationary_bootstrap_mean, discrete_hedge_experiment, ar1_bootstrap_calibration)
from options_lab.leaps import CAPITAL, CONTRACT, SCENARIOS, scenario_market
from options_lab.market import STOCK
from options_lab.engine import Execution
from options_lab.data.archive import Archive
from options_lab.data.synthetic import snapshot_rows
from options_lab.data.store import materialize
from options_lab.data.bridge import snapshots_from_store


def cash_oracle(market,result,contract,execution,*,capital=CAPITAL):
    cash=capital; shares=calls=0; last=None; rows=[]
    grouped={d:g for d,g in result.events.groupby('day')}
    for snap in market:
        day=snap.day
        if last is not None:
            cash*=exp(last.rate*(day-last.day).days/365)
        for event in grouped.get(day,pd.DataFrame()).itertuples():
            if event.event=='expiry':
                assert event.asset==contract.label and day==contract.expiry and event.quantity==-calls
                payoff=max(snap.spot-contract.strike,0)
                cash+=calls*contract.multiplier*payoff; calls=0
            elif event.event=='fill':
                assert event.submitted<day
                assert event.asset in (STOCK,contract.label)
                asset=STOCK if event.asset==STOCK else contract
                quote=snap.quotes[asset]; q=event.quantity
                unit_price=(quote.bid+quote.ask)/2 if execution.frictionless else (quote.ask if q>0 else quote.bid)
                fee=0 if execution.frictionless else abs(q)*(execution.stock_fee if asset==STOCK else execution.option_fee)
                assert abs(unit_price-event.price)<1e-12 and abs(fee-event.fee)<1e-12
                cash-=q*unit_price*(1 if asset==STOCK else contract.multiplier)+fee
                if asset==STOCK: shares+=q
                else: calls+=q
        assert min(shares,calls)>=0 and cash>=-1e-8
        assert not calls or day<contract.expiry
        nav=cash+shares*snap.spot
        if calls:
            quote=snap.quotes[contract]; nav+=calls*contract.multiplier*(quote.bid+quote.ask)/2
        rows.append(dict(day=day,nav_error=nav-result.daily.loc[day,'nav'],cash_error=cash-result.daily.loc[day,'cash']))
        last=snap
    return pd.DataFrame(rows)


def scenario_evidence():
    rows=[]; bridges=[]; max_ref=0.; max_cash=0.; max_internal=0.; count=0
    for label in SCENARIOS:
        market=scenario_market(label)
        for mode in ('bid/ask','midpoint'):
            execution=Execution(frictionless=mode=='midpoint')
            runs=run_policies(market,CONTRACT,execution=execution)
            for policy,result in runs.items():
                replay=cash_oracle(market,result,CONTRACT,execution)
                count+=len(replay); max_ref=max(max_ref,replay.nav_error.abs().max()); max_cash=max(max_cash,replay.cash_error.abs().max())
                max_internal=max(max_internal,result.daily.reconciliation_error.abs().max(),result.daily.lifetime_error.abs().max())
                assert not (result.events.event=='reject').any()
                nav=result.daily.nav
                rows.append(dict(scenario=label,mode=mode,policy=policy,terminal_nav=float(nav.iloc[-1]),
                                 return_pct=float(100*(nav.iloc[-1]/CAPITAL-1)),drawdown_pct=float(100*(nav/nav.cummax()-1).min()),
                                 fills=int((result.events.event=='fill').sum()),cash_min=float(result.daily.cash.min())))
            frame,bridge=performance_bridge(runs['Dynamic reserve'],runs['Passive call'],CONTRACT)
            assert abs(bridge['error'])<1e-8
            # Independent additive dollar bridge from cash replay-consistent ledger components.
            a=runs['Dynamic reserve'].daily; b=runs['Passive call'].daily
            gross={col:float(a[col].sum()-b[col].sum()) for col in ('equity_pnl','option_pnl','interest','slippage','fees')}
            assert abs(sum(gross.values())-bridge['wealth_difference'])<1e-8
            assert abs(gross['option_pnl'])<1e-8
            bridges.append(dict(scenario=label,mode=mode,**bridge,**gross))
    assert max(max_ref,max_cash,max_internal)<1e-8
    return pd.DataFrame(rows),pd.DataFrame(bridges),dict(daily_nav_checks=count,max_oracle_nav_error=float(max_ref),max_oracle_cash_error=float(max_cash),max_account_error=float(max_internal))


def persisted_policy_audit(root,backend):
    market=scenario_market('Decline / rebound')
    archive=Archive(Path(root)/'archive'); archive.ingest(snapshot_rows(market))
    store=materialize(archive,Path(root)/'generation',backend=backend)
    reconstructed=snapshots_from_store(store,[s.day for s in market]); assert reconstructed==market
    a=run_policies(market,CONTRACT); b=run_policies(reconstructed,CONTRACT)
    for policy in a:
        for table in ('daily','events','holdings'):
            pd.testing.assert_frame_equal(getattr(a[policy],table),getattr(b[policy],table),check_exact=True)
    return dict(backend=backend,rows=store.manifest['accepted'],nav_checks=sum(len(r.daily) for r in a.values()),max_nav_difference=0.)


def regime_summary(results):
    rows=[]
    for k,g in results[results.policy=='Dynamic reserve'].groupby('k'):
        x=g.excess_passive.to_numpy(); se=x.std(ddof=1)/np.sqrt(len(x))
        rows.append(dict(k=k,paths=len(x),mean_advantage=float(x.mean()),mc_se=float(se),
                         p05=float(np.quantile(x,.05)),median=float(np.median(x)),p95=float(np.quantile(x,.95)),
                         fraction_positive=float(np.mean(x>0))))
    return pd.DataFrame(rows)


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--backend',required=True,choices=('sqlite','duckdb')); parser.add_argument('--output',type=Path); args=parser.parse_args()
    summary,bridge,checks=scenario_evidence()
    with tempfile.TemporaryDirectory() as temp: stored=persisted_policy_audit(temp,args.backend)
    regimes=paired_regimes(); trial,holdout,x,y=strategy_search()
    bs=[dict(mean_block=b,**stationary_bootstrap_mean(y,mean_block=b)) for b in (1,5,10,20)]
    hedge=discrete_hedge_experiment(); calibration=ar1_bootstrap_calibration()
    result=dict(**checks,persisted=stored,max_bridge_error=float(bridge.error.abs().max()),scenarios=summary.to_dict('records'),bridges=bridge.to_dict('records'),regimes=regime_summary(regimes).to_dict('records'),trial=trial.to_dict('records'),holdout=holdout,bootstrap=bs,hedge=hedge.to_dict('records'),bootstrap_calibration=calibration.to_dict('records'))
    text=json.dumps(result,indent=2,allow_nan=False)
    if args.output: args.output.write_text(text+'\n',encoding='utf-8')
    print(text)

if __name__=='__main__': main()
