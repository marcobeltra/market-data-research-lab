"""Independent NB03 dated wealth oracle and reproducible research tables."""
from pathlib import Path
import sys
from math import exp, log, sqrt, pi
import numpy as np
import pandas as pd
from scipy.integrate import quad
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from options_lab.leaps import (Substitution, SCENARIOS, STRATEGIES, scenario_runs, scenario_summary,
    terminal_experiment, ENTRY, OBSERVATION, EXPIRY, CAPITAL)


def reference_call(s, k, t, r, sigma):
    if t==0: return max(s-k,0.)
    z=(log(k/s)-(r-sigma*sigma/2)*t)/(sigma*sqrt(t))
    if z>=14: return 0.
    lo=max(z,-14); breaks=[x for x in (-8.,-4.,0.,4.,8.) if lo<x<14.]
    return exp(-r*t)*quad(lambda x: (s*exp((r-sigma*sigma/2)*t+sigma*sqrt(t)*x)-k)*exp(-x*x/2)/sqrt(2*pi),lo,14,points=breaks,epsabs=1e-12,epsrel=1e-12)[0]


def daily_oracle(runs):
    c=reference_call(100,100,2,.03,.25)
    delta=(reference_call(100.001,100,2,.03,.25)-reference_call(99.999,100,2,.03,.25))/.002
    q=round(100*delta); pre=CAPITAL*exp(.03*(ENTRY-OBSERVATION).days/365)
    rows=[]
    for name in SCENARIOS:
        spots, ivs=SCENARIOS[name]
        for mode in ('midpoint','bid/ask'):
            costs=np.array([10000.,100*c,q*100.])
            if mode=='bid/ask': costs+=np.array([100*.045,8.65,q*.045])
            for i,label in enumerate(STRATEGIES):
                daily=runs[name,label,mode].daily
                for day,actual in daily.nav.items():
                    if day<ENTRY: expected=CAPITAL
                    else:
                        elapsed=(day-ENTRY).days/365; t=elapsed/2
                        s=exp(np.interp(t,np.linspace(0,1,5),np.log(spots)))
                        iv=np.interp(t,np.linspace(0,1,5),ivs)
                        value=[100*s,100*reference_call(s,100,max(0.,2-elapsed),.03,iv),q*s][i]
                        expected=(pre-costs[i])*exp(.03*elapsed)+value
                    rows.append(dict(scenario=name,mode=mode,strategy=label,day=day,expected_nav=expected,engine_nav=actual,error=actual-expected))
    frame=pd.DataFrame(rows)
    assert frame.error.abs().max()<2e-8
    return frame

if __name__=='__main__':
    runs=scenario_runs(); oracle=daily_oracle(runs); summary=scenario_summary(runs)
    print(f'Daily independent NAV oracle: {len(oracle)} checks; maximum absolute error {oracle.error.abs().max():.9g}')
    print(f'Maximum internal accounting error: {summary.max_account_error.max():.9g}')
    print(summary.to_string(index=False))
    for drift in (.03,.06):
        table,_=terminal_experiment(drift=drift)
        print(f'\nDrift {drift}:\n{table.to_string(index=False)}')
    if len(sys.argv)>1:
        target=Path(sys.argv[1]); target.mkdir(parents=True,exist_ok=True)
        oracle.to_csv(target/'daily_oracle.csv',index=False)
        summary.to_csv(target/'scenario_summary.csv',index=False)
        for drift in (.03,.06): terminal_experiment(drift=drift)[0].to_csv(target/f'terminal_drift_{drift}.csv',index=False)
