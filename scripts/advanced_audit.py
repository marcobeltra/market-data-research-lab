"""Independent scenario checks and surface error report from persistent data."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from options_lab.advanced_experiment import portfolio_case, surface_case
from options_lab.surface import delta_slice


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend',required=True,choices=('sqlite','duckdb'))
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        mid,actual,oracle,stress=portfolio_case(root/'portfolio',backend=args.backend)
        f,p,r,s,c,raw,d,cal,h=surface_case(root/'surface',backend=args.backend)
        delta=delta_slice(s,1.,[.25,.5,.75])
        report=dict(backend=args.backend,portfolio_sessions=len(oracle),portfolio_oracle_max_error=float((oracle.engine-oracle.oracle).abs().max()),
                    reconciliation_max_error=float(max(mid.daily.reconciliation_error.abs().max(),actual.daily.reconciliation_error.abs().max())),
                    terminal_mid_nav=float(mid.daily.nav.iloc[-1]),terminal_cost_nav=float(actual.daily.nav.iloc[-1]),
                    components=mid.daily[['fx_pnl','market_pnl','interest','dividends','execution_cost','fees']].sum().to_dict(),
                    stress_cases=len(stress),stress_pnl_min=float(stress.pnl.min()),stress_pnl_max=float(stress.pnl.max()),
                    forward_max_error=float(np.max(np.abs(f.forward-100*np.exp(.03*f.index.to_numpy())))),
                    parity_consistent=int(f.consistent.sum()),otm_inversions=len(p),rejected_inversions=len(r),
                    calibration_rmse_iv=float(np.sqrt((c.error**2).mean())),calibration_max_iv_error=float(c.error.abs().max()),
                    withheld_maturity_rmse_iv=float(np.sqrt((h.error**2).mean())),withheld_maturity_max_iv_error=float(h.error.abs().max()),
                    raw_executable_flags=int(raw.filter(like='executable').to_numpy().sum()),fitted_strike_flags=int(d.drop(columns='tau').to_numpy().sum()),
                    fitted_calendar_flags=cal,delta_targets_supported=int(delta.supported.sum()))
    text=json.dumps(report,indent=2,allow_nan=False)
    if args.output: args.output.write_text(text+'\n',encoding='utf-8')
    print(text)

if __name__=='__main__': main()
