"""Run the independent synthetic data-to-backtest experiment in a fresh directory."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from options_lab.data.experiment import run_pipeline

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend',required=True,choices=('duckdb','sqlite'))
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        result=run_pipeline(tmp,backend=args.backend)
    # Keep outputs portable; files are transient, their manifest identities are evidence.
    text=json.dumps(result,indent=2,allow_nan=False)
    if args.output: args.output.write_text(text+'\n',encoding='utf-8')
    else: print(text)
