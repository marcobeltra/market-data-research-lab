"""Daily event loop with explicit order rejection, accounting and expiry mechanics."""
from dataclasses import dataclass
from math import exp, isfinite
from types import MappingProxyType
import pandas as pd
from .market import STOCK, Option, Snapshot
from .pricing import intrinsic, greeks


def multiplier(asset):
    return 1 if asset == STOCK else asset.multiplier


def name(asset):
    return STOCK if asset == STOCK else asset.label

@dataclass(frozen=True)
class Order:
    asset: object
    quantity: int
    def __post_init__(self):
        if self.asset != STOCK and not isinstance(self.asset, Option):
            raise ValueError('unsupported instrument')
        if type(self.quantity) is not int or self.quantity == 0:
            raise ValueError('quantity must be a nonzero integer')

@dataclass(frozen=True)
class AccountView:
    cash: float
    positions: object

@dataclass(frozen=True)
class Execution:
    frictionless: bool = False
    stock_fee: float = .005
    option_fee: float = .65
    def __post_init__(self):
        if not all(isfinite(x) and x >= 0 for x in (self.stock_fee,self.option_fee)):
            raise ValueError('invalid fee')
    def terms(self, asset, q, quote):
        fill = quote.mid if self.frictionless else (quote.ask if q>0 else quote.bid)
        fee = 0. if self.frictionless else abs(q)*(self.stock_fee if asset==STOCK else self.option_fee)
        return fill, fee

class Ledger:
    def __init__(self, capital, *, observation_days=None):
        if not isfinite(capital) or capital <= 0:
            raise ValueError('initial capital must be positive')
        self.observation_days = frozenset(observation_days) if observation_days is not None else None
        self.horizon = max(self.observation_days) if self.observation_days else None
        self.cash = float(capital)
        self.positions = {}
        self.basis = {}
        self.realized = 0.
        self.fees = 0.
        self.interest = 0.
        self.events = []

    def view(self):
        return AccountView(self.cash,MappingProxyType(dict(self.positions)))

    def _record(self, day, event, asset='', quantity=0, price=None, cash_delta=0., fee=0., realized=0., reason='', stock_delta=0, submitted=None):
        self.events.append(dict(
            day=day, event=event, asset=name(asset) if asset else '',
            quantity=quantity, price=price, cash_delta=cash_delta, fee=fee,
            realized_gross=realized, cash_after=self.cash, stock_delta=stock_delta,
            reason=reason, submitted=submitted,
        ))

    @staticmethod
    def collateral(cash, positions):
        shares = positions.get(STOCK, 0)
        calls = 0
        puts = 0.
        for a,q in positions.items():
            if a==STOCK: continue
            if q>0 and a.settlement=='physical': return 'long physical delivery unsupported; use cash settlement'
            if q<0 and a.kind=='call':
                if a.settlement!='physical': return 'short cash-settled calls unsupported; use covered physical call'
                calls+=-q*a.multiplier
            if q<0 and a.kind=='put': puts+=-q*a.multiplier*a.strike
        if shares<0 or shares<calls: return 'insufficient stock collateral'
        if cash < -1e-8 or cash+1e-8 < puts: return 'insufficient cash collateral'
        return ''

    def _change_basis(self, asset, quantity, unit_price):
        old = self.positions.get(asset, 0)
        new = old + quantity
        base = self.basis.get(asset, 0.)
        closed=min(abs(old),abs(quantity)) if old*quantity<0 else 0
        realized=closed*(1 if old>0 else -1)*(unit_price-base)*multiplier(asset)
        if new==0:
            self.positions.pop(asset, None)
            self.basis.pop(asset, None)
        else:
            self.positions[asset]=new
            if old==0 or old*new<0: self.basis[asset]=unit_price
            elif old*quantity>0: self.basis[asset]=(abs(old)*base+abs(quantity)*unit_price)/abs(new)
        self.realized+=realized
        return realized

    def accrue(self, day, dt, previous_rate):
        amount=self.cash*(exp(previous_rate*dt)-1)
        self.cash += amount
        self.interest += amount
        self._record(day,'interest',cash_delta=amount)
        reason=self.collateral(self.cash,self.positions)
        if reason: raise RuntimeError('interest collateral breach: '+reason)
        return amount

    def fill(self, snapshot, order, submitted, execution):
        a,q=order.asset,order.quantity
        try:
            if submitted>=snapshot.day: raise ValueError('same-day fill prohibited')
            if isinstance(a,Option) and snapshot.day>=a.expiry: raise ValueError('at or after expiry')
            if (isinstance(a,Option) and self.horizon is not None and a.expiry <= self.horizon
                    and a.expiry not in self.observation_days):
                raise ValueError('expiry missing from simulation calendar')
            quote=snapshot.quote(a)
            fill,fee=execution.terms(a,q,quote)
            delta=-q*multiplier(a)*fill-fee
            hypothetical = dict(self.positions)
            hypothetical[a] = hypothetical.get(a, 0) + q
            reason=self.collateral(self.cash+delta,hypothetical)
            if reason: raise ValueError(reason)
        except ValueError as exc:
            self._record(snapshot.day,'reject',a,q,reason=str(exc),submitted=submitted)
            return 0.,0.
        realized=self._change_basis(a,q,fill)
        self.cash += delta
        self.fees += fee
        self._record(snapshot.day,'fill',a,q,fill,delta,fee,realized,stock_delta=q if a==STOCK else 0,submitted=submitted)
        return q*multiplier(a)*(quote.mid-fill),-fee

    def settle(self,snapshot):
        for a,q in list(self.positions.items()):
            if a==STOCK: continue
            if a.expiry<snapshot.day: raise RuntimeError('expiry missing from simulation calendar')
            if a.expiry!=snapshot.day: continue
            spot = snapshot.spot
            payoff = intrinsic(a.kind, spot, a.strike)
            shares = 0
            # Value option closure at intrinsic; physical delivery is booked at spot,
            # combining both virtual legs into a single real strike cash flow.
            cash_delta=q*a.multiplier*payoff
            if a.settlement=='physical' and payoff>0:
                shares=q*a.multiplier*(1 if a.kind=='call' else -1)
                cash_delta-=shares*spot
            hypothetical = dict(self.positions)
            hypothetical.pop(a)
            hypothetical[STOCK] = hypothetical.get(STOCK, 0) + shares
            reason=self.collateral(self.cash+cash_delta,hypothetical)
            if reason: raise RuntimeError('settlement collateral breach: '+reason)
            realized=self._change_basis(a,-q,payoff)
            if shares: realized+=self._change_basis(STOCK,shares,spot)
            self.cash+=cash_delta
            self._record(snapshot.day,'expiry',a,-q,payoff,cash_delta,realized=realized,stock_delta=shares,reason='ITM' if payoff>0 else 'OTM/ATM')


def mark(snapshot,asset):
    if isinstance(asset,Option):
        if snapshot.day>asset.expiry: raise RuntimeError('expiry missing from simulation calendar')
        if snapshot.day==asset.expiry: return intrinsic(asset.kind,snapshot.spot,asset.strike)
    return snapshot.quote(asset).mid

@dataclass
class Result:
    daily: pd.DataFrame
    events: pd.DataFrame
    holdings: pd.DataFrame


def run(snapshots, strategy, *, capital=20000., execution=Execution()):
    """Strategy receives current observation and immutable account view, never engine history/future.
    Caller-supplied closures are trusted in-process; this is not a security sandbox.
    Unfilled orders expire at next snapshot; final pending orders are explicitly logged.
    """
    snapshots = tuple(snapshots)
    days = [s.day for s in snapshots]
    if not days or sorted(set(days))!=days: raise ValueError('duplicate or non-increasing observations')
    book = Ledger(capital, observation_days=days)
    pending = []
    rows = []
    holdings = []
    previous = None
    prev_nav = capital
    for s in snapshots:
        spot=s.spot # fail closed for bad reference spot
        market_pnl=equity_pnl=option_pnl=delta_pnl=gamma_pnl=vega_pnl=theta_pnl=interest=0.
        if previous is not None:
            dt=(s.day-previous.day).days/365
            interest=book.accrue(s.day,dt,previous.rate)
            ds=spot-previous.spot
            for a,q in book.positions.items():
                change=q*multiplier(a)*(mark(s,a)-mark(previous,a))
                market_pnl+=change
                if a==STOCK: equity_pnl+=change
                else:
                    option_pnl+=change
                    if previous.vol>0:
                        g=greeks(a.kind,previous.spot,a.strike,a.tau(previous.day),previous.rate,previous.vol)
                        units=q*a.multiplier
                        delta_pnl+=units*g.delta*ds
                        gamma_pnl+=units*.5*g.gamma*ds*ds
                        vega_pnl+=units*g.vega*(s.vol-previous.vol)
                        theta_pnl+=units*g.theta*dt
        book.settle(s)
        slippage=fee=0.
        for submitted,order in pending:
            a, b = book.fill(s, order, submitted, execution)
            slippage += a
            fee += b
        values={a:q*multiplier(a)*mark(s,a) for a,q in book.positions.items()}
        pos_value = sum(values.values())
        nav = book.cash + pos_value
        unrealized=sum(q*multiplier(a)*(mark(s,a)-book.basis[a]) for a,q in book.positions.items())
        economic_pnl=nav-prev_nav
        error=economic_pnl-(market_pnl+interest+slippage+fee)
        lifetime_error=nav-capital-(book.realized+unrealized-book.fees+book.interest)
        tolerance=1e-8+1e-12*max(abs(nav),abs(prev_nav),capital)
        if abs(error)>tolerance or abs(lifetime_error)>tolerance: raise ArithmeticError('ledger reconciliation failed')
        rows.append(dict(
            day=s.day, spot=spot, iv=s.vol, rate=s.rate, cash=book.cash,
            position_value=pos_value, nav=nav,
            return_=nav/prev_nav-1 if prev_nav>0 else float('nan'),
            economic_pnl=economic_pnl, equity_pnl=equity_pnl, option_pnl=option_pnl,
            interest=interest, slippage=slippage, fees=fee,
            delta=delta_pnl, gamma=gamma_pnl, vega=vega_pnl, theta=theta_pnl,
            greek_residual=option_pnl-delta_pnl-gamma_pnl-vega_pnl-theta_pnl,
            realized_gross=book.realized, unrealized=unrealized,
            reconciliation_error=error, lifetime_error=lifetime_error,
        ))
        for a,q in book.positions.items(): holdings.append(dict(day=s.day,asset=name(a),quantity=q,mark=mark(s,a),value=values[a],basis=book.basis[a]))
        # Never expose late, stale or invalid quotes through the strategy's mapping.
        visible={}
        for asset in s.quotes:
            try: visible[asset]=s.quote(asset)
            except ValueError: continue
        observed=Snapshot(s.day,s.rate,s.vol,visible)
        pending=[(s.day,o) for o in strategy(observed,book.view())]
        if not all(isinstance(o,Order) for _,o in pending): raise TypeError('strategy must return Orders')
        previous = s
        prev_nav = nav
    for submitted,o in pending: book._record(days[-1],'unfilled',o.asset,o.quantity,reason='end of simulation',submitted=submitted)
    return Result(pd.DataFrame(rows).set_index('day'),pd.DataFrame(book.events),pd.DataFrame(holdings))


def fixed_orders(schedule):
    schedule={d:tuple(orders) for d,orders in schedule.items()}
    return lambda snapshot, account: schedule.get(snapshot.day,())
