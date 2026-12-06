"""Neutral versioned observation contract; no provider-specific field names."""
from dataclasses import dataclass, asdict
from datetime import date, datetime, timezone
from math import isfinite
import re

SCHEMA_VERSION = 1
FIELDS = ('series','kind','currency','unit','observation','available_at','bid','ask','value',
          'underlying','strike','expiry','right','multiplier','settlement')
KINDS = {'equity','option','fx','rate','iv','macro'}


def utc_text(value):
    if not isinstance(value, str):
        raise ValueError('timestamp_type')
    dt = datetime.fromisoformat(value.replace('Z','+00:00'))
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError('timezone_required')
    return dt.astimezone(timezone.utc).isoformat(timespec='microseconds')


def number(x):
    if type(x) not in (int,float) or not isfinite(x):
        raise ValueError('nonfinite_or_nonnumeric')
    return float(x)


@dataclass(frozen=True, slots=True)
class Observation:
    series: str
    kind: str
    currency: str
    unit: str
    observation: str
    available_at: str
    bid: float | None = None
    ask: float | None = None
    value: float | None = None
    underlying: str | None = None
    strike: float | None = None
    expiry: str | None = None
    right: str | None = None
    multiplier: int | None = None
    settlement: str | None = None

    @property
    def key(self):
        return self.series, self.observation, self.available_at

    @property
    def identity(self):
        return (self.kind,self.currency,self.unit,self.underlying,self.strike,self.expiry,
                self.right,self.multiplier,self.settlement)

    def record(self):
        return asdict(self)


def normalize(raw):
    if not isinstance(raw,dict) or set(raw) - set(FIELDS) or not set(FIELDS[:6]) <= set(raw):
        raise ValueError('schema_mismatch')
    x = dict(raw)
    if not isinstance(x['series'],str) or not re.fullmatch(r'[A-Z0-9_.:-]{1,120}',x['series']):
        raise ValueError('series_identifier')
    kind=x['kind']
    if kind not in KINDS:
        raise ValueError('unknown_kind')
    if not isinstance(x['currency'],str) or not re.fullmatch(r'[A-Z]{3}',x['currency']):
        raise ValueError('currency_format')
    if not isinstance(x['observation'],str):
        raise ValueError('observation_type')
    day=date.fromisoformat(x['observation'])
    if day.isoformat()!=x['observation']:
        raise ValueError('observation_format')
    x['available_at']=utc_text(x['available_at'])
    if datetime.fromisoformat(x['available_at']).date() < day:
        raise ValueError('availability_before_observation')
    units={'equity':'currency/share','option':'currency/share','fx':'quote/base','rate':'decimal','iv':'decimal','macro':'index'}
    if x['unit']!=units[kind]:
        raise ValueError('unit_mismatch')
    if kind in {'equity','option','fx'}:
        x['bid'],x['ask']=number(x.get('bid')),number(x.get('ask'))
        if x['bid']<0 or x['ask']<x['bid'] or (kind!='option' and x['bid']<=0):
            raise ValueError('invalid_spread')
        if x.get('value') is not None:
            raise ValueError('ambiguous_value')
        if datetime.fromisoformat(x['available_at']) < datetime.combine(day,datetime.min.time(),timezone.utc).replace(hour=16):
            raise ValueError('quote_before_close')
    else:
        x['value']=number(x.get('value'))
        if x.get('bid') is not None or x.get('ask') is not None:
            raise ValueError('unexpected_quote')
        if kind in {'iv','macro'} and x['value']<=0:
            raise ValueError('nonpositive_factor')
    if kind=='option':
        x['strike']=number(x.get('strike'))
        if (x['strike']<=0 or type(x.get('multiplier')) is not int or x['multiplier']<=0
                or x.get('right') not in {'call','put'} or x.get('settlement') not in {'cash','physical'}
                or not isinstance(x.get('underlying'),str) or not re.fullmatch(r'[A-Z0-9_.:-]{1,120}',x['underlying'])):
            raise ValueError('option_contract')
        expiry=date.fromisoformat(x['expiry'])
        if expiry.isoformat()!=x['expiry'] or expiry<day:
            raise ValueError('expired_or_invalid_contract')
    elif any(x.get(k) is not None for k in FIELDS[9:]):
        raise ValueError('unexpected_contract_fields')
    return Observation(**x)
