"""Small local diagnostic benchmark, not a production throughput claim."""
import argparse
from datetime import date
import json
from pathlib import Path
import sys
import tempfile
from time import perf_counter
from statistics import median, quantiles
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from options_lab.market import weekdays, generate, Option, close_time
from options_lab.data import Archive, materialize
from options_lab.data.synthetic import snapshot_rows, auxiliary_rows


def benchmark(backend):
    out=[]
    with tempfile.TemporaryDirectory() as work:
        for count in (84,252,756):
            base=Path(work)/str(count); days=weekdays(date(2031,1,6),count)
            market=generate(days,[Option('call',105,days[-1]),Option('put',95,days[-1])],seed=913)
            rows=snapshot_rows(market)+auxiliary_rows(days)
            archive=Archive(base/'raw')
            start=perf_counter(); archive.ingest(rows); ingest=perf_counter()-start
            start=perf_counter(); store=materialize(archive,base/'generation',backend=backend); build=perf_counter()-start
            latencies=[]
            for i in range(40):
                day=days[(i*17)%count]; start=perf_counter()
                values=store.as_of(close_time(day).isoformat(),start=day.isoformat(),end=day.isoformat())
                latencies.append(1000*(perf_counter()-start)); assert values
            size=sum(p.stat().st_size for p in store.root.rglob('*') if p.is_file())
            out.append(dict(backend=backend,sessions=count,raw_rows=len(rows),ingest_seconds=ingest,materialize_seconds=build,
                            query_median_ms=median(latencies),query_p95_ms=quantiles(latencies,n=20,method='inclusive')[-1],derived_bytes=size))
    return out

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--backend',required=True,choices=('sqlite','duckdb'))
    args=parser.parse_args(); print(json.dumps(benchmark(args.backend),indent=2))
