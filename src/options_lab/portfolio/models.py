"""Typed immutable contracts for the extended event loop."""
from dataclasses import dataclass
from datetime import date, datetime
from math import isfinite
from types import MappingProxyType
from ..market import Quote, close_time


@dataclass(frozen=True, slots=True)
class Instrument:
    symbol: str
    currency: str
    kind: str = 'equity'
    underlying: str | None = None
    strike: float | None = None
    expiry: date | None = None
    multiplier: int = 1
    right: str | None = None

    def __post_init__(self):
        if not self.symbol or not self.currency or type(self.multiplier) is not int or self.multiplier <= 0:
            raise ValueError('invalid instrument identity')
        if self.kind == 'equity':
            if self.multiplier != 1 or any(x is not None for x in (self.underlying,self.strike,self.expiry,self.right)):
                raise ValueError('invalid equity terms')
        elif self.kind == 'option':
            if (not self.underlying or self.strike is None or not isfinite(self.strike) or self.strike <= 0
                    or type(self.expiry) is not date or self.right not in ('call','put')):
                raise ValueError('invalid cash-settled European option terms')
        else:
            raise ValueError('unsupported instrument')


@dataclass(frozen=True, slots=True)
class MarketDay:
    day: date
    quotes: object  # Instrument -> Quote
    fx: object      # currency -> Quote, base currency per unit local currency
    rates: object   # currency -> annual continuous rate
    base: str = 'USD'

    def __post_init__(self):
        for field in ('quotes','fx','rates'):
            object.__setattr__(self,field,MappingProxyType(dict(getattr(self,field))))
        if type(self.day) is not date or self.base in self.fx or self.base not in self.rates:
            raise ValueError('invalid market/base currency')
        if set(self.rates) != set(self.fx)|{self.base} or not all(isfinite(r) for r in self.rates.values()):
            raise ValueError('incomplete or invalid currency rates')
        for q in self.fx.values():
            if q.checked(self.day,close_time(self.day)).bid <= 0:
                raise ValueError('invalid FX quote')
        symbols=set()
        for a,q in self.quotes.items():
            if not isinstance(a,Instrument) or a.currency not in self.rates or a.symbol in symbols:
                raise ValueError('invalid or ambiguous instrument')
            symbols.add(a.symbol)
            q.checked(self.day,close_time(self.day))
            if a.kind=='equity' and q.bid <= 0:
                raise ValueError('invalid equity quote')
        equities={(a.symbol,a.currency) for a in self.quotes if a.kind=='equity'}
        if any((a.underlying,a.currency) not in equities for a in self.quotes if a.kind=='option'):
            raise ValueError('missing or inconsistent option underlying')

    def fx_mid(self, currency):
        return 1. if currency == self.base else self.fx[currency].mid


@dataclass(frozen=True, slots=True)
class Trade:
    instrument: Instrument
    quantity: int
    def __post_init__(self):
        if not isinstance(self.instrument,Instrument) or type(self.quantity) is not int or not self.quantity:
            raise ValueError('invalid trade')


@dataclass(frozen=True, slots=True)
class Convert:
    currency: str
    local_quantity: float  # positive = buy local with base; negative = sell local
    def __post_init__(self):
        if not isfinite(self.local_quantity) or self.local_quantity == 0:
            raise ValueError('invalid FX order')


@dataclass(frozen=True, slots=True)
class Split:
    instrument: Instrument
    effective: date
    known_at: datetime
    ratio: int  # integer forward splits only
    replacements: tuple = ()  # (old option, replacement option)
    def __post_init__(self):
        if (self.instrument.kind!='equity' or type(self.effective) is not date or type(self.ratio) is not int
                or self.ratio < 2 or self.known_at.tzinfo is None or self.known_at > close_time(self.effective)):
            raise ValueError('unsupported split or late announcement')
        old_ids=set(); new_ids=set()
        for old,new in self.replacements:
            if (old in old_ids or new in new_ids or old==new or old.symbol==new.symbol or old.kind!='option' or new.kind!='option'
                    or old.underlying!=self.instrument.symbol or new.underlying!=old.underlying
                    or old.currency!=self.instrument.currency or new.currency!=old.currency
                    or old.right!=new.right or old.expiry!=new.expiry or old.expiry<self.effective
                    or new.multiplier!=old.multiplier*self.ratio
                    or not abs(new.strike*self.ratio-old.strike)<=1e-10*old.strike):
                raise ValueError('inconsistent option deliverable adjustment')
            old_ids.add(old); new_ids.add(new)
        if old_ids & new_ids:
            raise ValueError('overlapping replacements')


@dataclass(frozen=True, slots=True)
class Dividend:
    instrument: Instrument
    effective: date  # ex-date, before closing executions
    pay_date: date
    known_at: datetime
    amount: float
    def __post_init__(self):
        if (self.instrument.kind!='equity' or type(self.effective) is not date or type(self.pay_date) is not date
                or self.pay_date<self.effective or self.known_at.tzinfo is None or self.known_at>close_time(self.effective)
                or not isfinite(self.amount) or self.amount<=0):
            raise ValueError('invalid dividend or late announcement')
