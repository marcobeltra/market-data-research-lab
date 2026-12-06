"""Run NB02 experiments as an auditable CLI; optional CSV output contains synthetic results only."""
from pathlib import Path
import sys, argparse
import numpy as np
import pandas as pd
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from options_lab.validation import pricing_grid,greek_grid,cash_oracle,fault_matrix,temporal_experiment,leakage_counterexamples,quote_coverage_limits
from options_lab.statistics import selection_experiment,dependence_experiment,iid_null_calibration


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,help='optional directory for generated synthetic CSVs')
    args=parser.parse_args()
    p=pricing_grid(); g=greek_grid(); f=fault_matrix(); t,c=temporal_experiment(); a=cash_oracle()
    tables={'pricing_grid':p,'greek_grid':g,'fault_matrix':f,'temporal_checks':t,'temporal_cash':c,'cash_oracle':a}
    print('Pricing:',len(p),p.iv_status.value_counts().to_dict()); print(p[['price_error','parity_error','reprice_error','iv_error']].max().to_string())
    print('Greek maximum absolute errors:',g.groupby('metric').abs_error.max().to_dict())
    print('Faults:',int(f.detected.sum()),'/',len(f),'clean evaluations accepted (3 distinct inputs):',int((f.clean=='accepted').sum()))
    print(t.to_string(index=False)); print('Oracle errors:',a[['cash_error','nav_error']].abs().max().to_dict())
    assert p.price_error.max()<1e-8 and p.parity_error.max()<1e-10 and p.reprice_error.max()<1e-8
    assert set(p.iv_status)=={'identified','non-identifiable (rejected)'}
    assert f.detected.all() and t.passed.all() and a[['cash_error','nav_error']].abs().to_numpy().max()==0
    for rho in (0.,.7):
        x=selection_experiment(rho=rho); tables[f'selection_rho_{rho:g}']=x
        print('rho',rho,'annual SR means:',(x[['predeclared_sr','selected_sr','holdout_sr']].mean()*np.sqrt(252)).to_dict())
        print('scores >= .95:',(x.filter(regex='psr|dsr')>=.95).sum().to_dict())
    d=dependence_experiment(); tables['dependence']=d; print(d.to_string(index=False))
    leaks=leakage_counterexamples(); gaps=quote_coverage_limits(); calibration=pd.DataFrame([iid_null_calibration()])
    tables.update(leakage_counterexamples=leaks,quote_coverage_limits=gaps,iid_null_calibration=calibration)
    print(leaks.to_string(index=False)); print(gaps.to_string(index=False)); print(calibration.to_string(index=False))
    assert leaks.detected.tolist()==[True,False,False,False] and gaps.outcome.tolist()==['fill']*6+['reject','last wins']
    if args.output:
        args.output.mkdir(parents=True,exist_ok=True)
        for name,table in tables.items(): table.to_csv(args.output/f'{name}.csv',index=True)
        print('Wrote',len(tables),'synthetic evidence tables.')

if __name__=='__main__': main()
