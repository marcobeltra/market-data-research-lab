"""Immutable content-addressed corporate-action bundles.

Separate from market quote revisions: a bundle is a predeclared synthetic
scenario, not an exchange corporate-action feed. No event revision support.
"""
from dataclasses import asdict
from datetime import date, datetime
import json
from pathlib import Path
from .models import Instrument, Split, Dividend
from ..data.archive import canonical, digest, atomic_write


def _instrument(a):
    row=asdict(a)
    if a.expiry is not None: row['expiry']=a.expiry.isoformat()
    return row


def _decode_instrument(row):
    row=dict(row)
    if row['expiry'] is not None: row['expiry']=date.fromisoformat(row['expiry'])
    return Instrument(**row)


def _encode(a):
    row=dict(instrument=_instrument(a.instrument),effective=a.effective.isoformat(),known_at=a.known_at.isoformat())
    if isinstance(a,Split):
        return dict(row,kind='split',ratio=a.ratio,replacements=[[_instrument(x),_instrument(y)] for x,y in a.replacements])
    if isinstance(a,Dividend):
        return dict(row,kind='dividend',amount=a.amount,pay_date=a.pay_date.isoformat())
    raise TypeError('unsupported corporate action')


def write_actions(root,actions):
    """Return the immutable bundle identifier; exact retries are idempotent."""
    payload=canonical(dict(schema_version=1,actions=[_encode(a) for a in actions]))
    key=digest(payload); path=Path(root)/f'{key}.json'
    if path.exists():
        if path.read_bytes()!=payload: raise ValueError('action bundle content mismatch')
    else: atomic_write(path,payload)
    return key


def read_actions(root,key):
    if not isinstance(key,str) or len(key)!=64 or any(c not in '0123456789abcdef' for c in key):
        raise ValueError('invalid action bundle identifier')
    payload=(Path(root)/f'{key}.json').read_bytes()
    if digest(payload)!=key: raise ValueError('action bundle hash mismatch')
    record=json.loads(payload)
    if set(record)!={'schema_version','actions'} or record['schema_version']!=1 or not isinstance(record['actions'],list):
        raise ValueError('action bundle schema mismatch')
    out=[]
    for row in record['actions']:
        row=dict(row); kind=row.pop('kind')
        row['instrument']=_decode_instrument(row['instrument']); row['effective']=date.fromisoformat(row['effective'])
        row['known_at']=datetime.fromisoformat(row['known_at'])
        if kind=='split':
            row['replacements']=tuple((_decode_instrument(x),_decode_instrument(y)) for x,y in row['replacements'])
            out.append(Split(**row))
        elif kind=='dividend':
            row['pay_date']=date.fromisoformat(row['pay_date']); out.append(Dividend(**row))
        else: raise ValueError('unknown action kind')
    return tuple(out)
