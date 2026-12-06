"""Execute tests, mathematical/infrastructure audits, targeted mutations and all notebooks with local Python.

Install dependencies before execution. This does not download data or packages.
Use an OS-level offline environment if network isolation is required.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = ('01_backtesting_engine.ipynb', '02_quantitative_validation.ipynb',
             '03_leaps_and_liquidity.ipynb', '04_market_data_engineering.ipynb', '05_volatility_surface.ipynb')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend', required=True, choices=('duckdb','sqlite'))
    args=parser.parse_args()
    env = dict(os.environ, OPTIONS_LAB_DATA_BACKEND=args.backend, PYTHONDONTWRITEBYTECODE='1', MPLBACKEND='Agg',
               OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
    commands = ([['-c', 'import duckdb']] if args.backend == 'duckdb' else [])
    commands += [['scripts/verify_snapshot.py', '--source-only'],
                ['-m', 'pip', 'check'], ['-m', 'pytest', '-q', '-rs', '-p', 'no:cacheprovider']]
    commands += [[f'scripts/{name}_audit.py'] for name in ('numerical', 'validation', 'leaps')]
    commands += [['scripts/data_audit.py', '--backend', args.backend]]
    commands += [['scripts/advanced_audit.py', '--backend', args.backend]]
    commands += [["scripts/dynamic_audit.py", "--backend", args.backend], ["scripts/dynamic_mutations.py"]]
    commands += [['scripts/run_notebook.py', notebook] for notebook in NOTEBOOKS]
    for args in commands:
        print('Running:', *args, flush=True)
        subprocess.run([sys.executable, *args], cwd=ROOT, env=env, check=True)
    print('Local reproduction completed; verify output content against delivered snapshot.')


if __name__ == '__main__':
    main()
