"""Targeted Block III mutation checks on disposable copies (never edit source)."""
from pathlib import Path
import shutil
import tempfile
import subprocess
import sys
import os
import json
ROOT=Path(__file__).resolve().parents[1]
MUTANTS=(
    ('D01','peak=max(peak,snapshot.spot)','peak=snapshot.spot','test_manual_delayed_tranche'),
    ('D02','target=max(target,floor(budget_shares*fraction))','target=max(target,floor(budget_shares*fraction/2))','test_manual_delayed_tranche'),
    ('D03','target=round(contract.multiplier*greeks','target=round(.5*contract.multiplier*greeks','test_delta_initial_decision'),
    ('D04','linked=capital*before*after','linked=capital*before','test_cash_bridge_arithmetic_components'),
    ('D05','hold=regime_market(holdout_seed,','hold=regime_market(train_seed,','test_search_holdout_not_used_for_selection'),
    ('D06','restart=rng.random(replications)<1/mean_block','restart=rng.random(replications)<1','test_bootstrap_dependent_reference'),
    ('D07','cash-=(new_delta-delta)*grid[:,t]','cash+=(new_delta-delta)*grid[:,t]','test_hedge_two_intervals_manual'),
)

def main():
    results=[]
    for name,old,new,test in MUTANTS:
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp); shutil.copytree(ROOT/'src',path/'src',ignore=shutil.ignore_patterns('__pycache__')); shutil.copytree(ROOT/'tests',path/'tests',ignore=shutil.ignore_patterns('__pycache__'))
            shutil.copy2(ROOT/'pyproject.toml',path/'pyproject.toml')
            file=path/'src/options_lab/dynamic.py'; content=file.read_text(encoding='utf-8')
            if content.count(old)!=1: raise RuntimeError(f'{name}: mutation anchor not unique')
            file.write_text(content.replace(old,new),encoding='utf-8')
            cp=subprocess.run([sys.executable,'-m','pytest','-q','-p','no:cacheprovider',f'tests/test_dynamic.py::{test}'],cwd=path,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'),capture_output=True,text=True)
            # pytest exit 1 plus a named FAILED result, not a collection/runtime tool error.
            killed=cp.returncode==1 and f'FAILED tests/test_dynamic.py::{test}' in cp.stdout
            results.append(dict(id=name,test=test,exit=cp.returncode,killed=killed))
            print(f'{name}: {cp.stdout}',flush=True)
    print(json.dumps(results,indent=2)); assert all(x['killed'] for x in results)

if __name__=='__main__': main()
