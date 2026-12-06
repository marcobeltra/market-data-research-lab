"""Local synthetic data operations; no provider, credential or network access."""
import argparse
from datetime import date
import json
from pathlib import Path
from ..market import weekdays, generate, Option
from .archive import Archive
from .store import materialize, ResearchStore
from .synthetic import snapshot_rows, auxiliary_rows


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='operation',required=True)
    ingest=commands.add_parser('seed',help='Append deterministic synthetic batches')
    ingest.add_argument('archive',type=Path)
    ingest.add_argument('--sessions',type=int,default=84)
    ingest.add_argument('--batch-size',type=int,default=200)
    verify=commands.add_parser('verify',help='Replay the committed raw archive')
    verify.add_argument('archive',type=Path)
    build=commands.add_parser('build',help='Create a fresh derived generation')
    build.add_argument('archive',type=Path)
    build.add_argument('generation',type=Path)
    build.add_argument('--backend',required=True,choices=('duckdb','sqlite'))
    query=commands.add_parser('query',help='Query a derived generation at a knowledge cutoff')
    query.add_argument('generation',type=Path)
    query.add_argument('--backend',required=True,choices=('duckdb','sqlite'))
    query.add_argument('--cutoff',required=True)
    query.add_argument('--start',required=True)
    query.add_argument('--end',required=True)
    query.add_argument('--series',required=True)
    args=parser.parse_args(argv)
    if args.operation=='seed':
        if not 2<=args.sessions<=756 or not 1<=args.batch_size<=10000:
            parser.error('sessions must be 2..756; batch-size 1..10000')
        days=weekdays(date(2031,1,6),args.sessions)
        opts=[Option('call',105,days[-1]),Option('put',95,days[-1])]
        rows=snapshot_rows(generate(days,opts,seed=913))+auxiliary_rows(days)
        rows.sort(key=lambda r:r['available_at'])
        archive=Archive(args.archive)
        committed=sum(archive.ingest(rows[i:i+args.batch_size])[1] for i in range(0,len(rows),args.batch_size))
        output={'raw_rows_submitted':len(rows),'new_batches':committed,'archive_id':archive.replay().archive_id}
    elif args.operation=='verify':
        if not (args.archive/'catalog.json').is_file(): parser.error('archive catalog missing')
        replay=Archive(args.archive).replay()
        output={'archive_id':replay.archive_id,'accepted':len(replay.accepted),'rejected':len(replay.rejected),'duplicates':replay.duplicates}
    elif args.operation=='build':
        if not (args.archive/'catalog.json').is_file(): parser.error('archive catalog missing')
        output=materialize(Archive(args.archive),args.generation,backend=args.backend).manifest
    else:
        store=ResearchStore(args.generation,backend=args.backend)
        output=store.as_of(args.cutoff,start=args.start,end=args.end,series=args.series)
    print(json.dumps(output,indent=2,allow_nan=False))


if __name__=='__main__':
    main()
