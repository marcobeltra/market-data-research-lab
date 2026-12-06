import math
import pytest
from scipy.integrate import quad
from options_lab.pricing import price,greeks,implied_vol,bounds

# Independent payoff integral in standard normal space, no d1/d2 or pricing routine.
def integral(kind,s,k,t,r,v):
    def integrand(z):
        st=s*math.exp((r-v*v/2)*t+v*math.sqrt(t)*z)
        payoff=max(st-k,0) if kind=='call' else max(k-st,0)
        return math.exp(-r*t)*payoff*math.exp(-z*z/2)/math.sqrt(2*math.pi)
    zstar=(math.log(k/s)-(r-v*v/2)*t)/(v*math.sqrt(t))
    return quad(integrand,-12,12,points=[zstar] if -12<zstar<12 else None,epsabs=1e-10)[0]

@pytest.mark.parametrize('kind',['call','put'])
@pytest.mark.parametrize('s,k,t,r,v',[(100,100,1,.03,.2),(75,105,.7,-.02,.4),(140,90,2,.05,.18),(100,100,1/365,.01,.3)])
def test_price_integral(kind,s,k,t,r,v):
    expected=integral(kind,s,k,t,r,v)
    assert price(kind,s,k,t,r,v)==pytest.approx(expected,abs=1e-8)
    assert price('call',s,k,t,r,v)-price('put',s,k,t,r,v)==pytest.approx(s-k*math.exp(-r*t),abs=1e-10)
    p=price(kind,s,k,t,r,v)
    assert price(kind,s,k,t,r,implied_vol(kind,s,k,t,r,p))==pytest.approx(p,abs=1e-8)

@pytest.mark.parametrize('kind',['call','put'])
def test_greeks_independent(kind):
    s,k,t,r,v=105,100,.8,.025,.27
    g=greeks(kind,s,k,t,r,v); h=.03; dv=1e-4; dt=1e-5
    f=lambda x,y,z:integral(kind,x,k,y,r,z)
    center=f(s,t,v)
    assert g.delta==pytest.approx((f(s+h,t,v)-f(s-h,t,v))/(2*h),abs=2e-7)
    assert g.gamma==pytest.approx((f(s+h,t,v)-2*center+f(s-h,t,v))/h**2,abs=2e-8)
    assert g.vega==pytest.approx((f(s,t,v+dv)-f(s,t,v-dv))/(2*dv),abs=1e-6)
    assert g.theta==pytest.approx((f(s,t-dt,v)-f(s,t+dt,v))/(2*dt),abs=1e-6)

@pytest.mark.parametrize('kind',['call','put'])
def test_boundaries(kind):
    assert price(kind,100,110,0,.03,.2)==(0 if kind=='call' else 10)
    assert price(kind,100,110,1,.03,0)==bounds(kind,100,110,1,.03)[0]
    with pytest.raises(ValueError): implied_vol(kind,100,110,0,.03,10)
    with pytest.raises(ValueError): implied_vol(kind,100,110,1,.03,200)
    with pytest.raises(ValueError): implied_vol(kind,100,110,1,.03,bounds(kind,100,110,1,.03)[0])
    with pytest.raises(ValueError): implied_vol(kind,100,110,1,.03,price(kind,100,110,1,.03,.8),max_vol=.1)
    with pytest.raises(ValueError): greeks(kind,100,110,0,.03,.2)

@pytest.mark.parametrize('args',[('bad',100,100,1,.02,.2),('call',0,100,1,.02,.2),('put',100,100,-1,.02,.2),('put',100,100,1,.02,-.1),('put',100,100,1,float('nan'),.2)])
def test_invalid(args):
    with pytest.raises(ValueError): price(*args)
