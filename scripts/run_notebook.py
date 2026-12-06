"""Run the notebook with a fresh kernel using the invoking Python interpreter."""
from pathlib import Path
import os, sys, json, tempfile
import nbformat
from nbclient import NotebookClient
from jupyter_client.kernelspec import KernelSpecManager
from jupyter_client import KernelManager

root=Path(__file__).resolve().parents[1]
notebook=sys.argv[1] if len(sys.argv)>1 else '01_backtesting_engine.ipynb'
if notebook not in {'01_backtesting_engine.ipynb','02_quantitative_validation.ipynb','03_leaps_and_liquidity.ipynb','04_market_data_engineering.ipynb','05_volatility_surface.ipynb'}:
    raise ValueError('unsupported notebook')
path=root/'notebooks'/notebook
with tempfile.TemporaryDirectory() as temp:
    spec=Path(temp)/'python3'; spec.mkdir()
    kernel_env = dict(os.environ)
    for key in ('IPYTHONDIR', 'MPLCONFIGDIR', 'JUPYTER_RUNTIME_DIR'):
        directory = Path(temp) / key.lower()
        directory.mkdir()
        kernel_env[key] = str(directory)
    (spec/'kernel.json').write_text(json.dumps({'argv':[sys.executable,'-m','ipykernel_launcher','-f','{connection_file}'],'display_name':'Python 3','language':'python'}))
    ksm=KernelSpecManager(kernel_dirs=[temp])
    km=KernelManager(kernel_name='python3',kernel_spec_manager=ksm)
    nb=nbformat.read(path,as_version=4)
    nbformat.validate(nb)
    for cell in nb.cells:
        if cell.cell_type=='code':
            cell.outputs=[]; cell.execution_count=None; cell.metadata.pop('execution', None)
    NotebookClient(nb,km=km,timeout=180,record_timing=False,resources={'metadata':{'path':str(root)}}).execute(cleanup_kc=True, env=kernel_env)
    nbformat.validate(nb)
    # Replace the saved notebook only after successful full execution.
    staged = path.with_suffix(".ipynb.tmp")
    try:
        nbformat.write(nb,staged)
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)
    print(f'Executed {sum(c.cell_type=="code" for c in nb.cells)} code cells in {path.name}')
