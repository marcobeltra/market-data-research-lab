"""Report observed pricing errors against the independent quadrature reference in tests."""
from pathlib import Path
import sys, runpy, math
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from options_lab.pricing import price,greeks,implied_vol
integral=runpy.run_path(str(root/'tests/test_pricing.py'))['integral']
errs={'premium':0.,'parity':0.,'IV repricing':0.,'delta':0.,'gamma':0.,'vega':0.,'theta':0.}
for kind in ('call','put'):
    for s,k,t,r,v in [(100,100,1,.03,.2),(75,105,.7,-.02,.4),(140,90,2,.05,.18),(100,100,1/365,.01,.3)]:
        p=price(kind,s,k,t,r,v)
        errs['premium']=max(errs['premium'],abs(p-integral(kind,s,k,t,r,v)))
        errs['parity']=max(errs['parity'],abs(price('call',s,k,t,r,v)-price('put',s,k,t,r,v)-(s-k*math.exp(-r*t))))
        errs['IV repricing']=max(errs['IV repricing'],abs(price(kind,s,k,t,r,implied_vol(kind,s,k,t,r,p))-p))
    s,k,t,r,v=105,100,.8,.025,.27
    g=greeks(kind,s,k,t,r,v); h=.03; dv=1e-4; dt=1e-5
    f=lambda x,y,z:integral(kind,x,k,y,r,z)
    center=f(s,t,v)
    ref={'delta':(f(s+h,t,v)-f(s-h,t,v))/(2*h),'gamma':(f(s+h,t,v)-2*center+f(s-h,t,v))/h**2,'vega':(f(s,t,v+dv)-f(s,t,v-dv))/(2*dv),'theta':(f(s,t-dt,v)-f(s,t+dt,v))/(2*dt)}
    for metric,x in ref.items(): errs[metric]=max(errs[metric],abs(getattr(g,metric)-x))
for metric,value in errs.items(): print(f'{metric}: {value:.10e}')
