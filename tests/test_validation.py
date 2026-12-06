from math import log, sqrt, erf, exp
import numpy as np
import pytest
from scipy.integrate import quad
from scipy.stats import norm
from options_lab.validation import fault_matrix,temporal_experiment,pricing_grid,greek_grid,cash_oracle
from options_lab.statistics import estimate_sharpe,expected_max_sharpe,deflated_sharpe,selection_experiment,dependence_experiment
from options_lab.attribution import link


def test_fault_matrix():
    m=fault_matrix(); assert len(m)==27 and m.detected.all(); assert (m.clean=='accepted').all()
    assert (m.injected=='rejected order').sum()==7
    assert m.reason.str.len().gt(0).all()


def test_temporal():
    checks,cash=temporal_experiment(); assert checks.passed.all()
    assert cash['honest original'].equals(cash['honest perturbed'])
    assert not cash['leaky original'].equals(cash['leaky perturbed'])


def test_pricing_grid():
    p=pricing_grid(); assert len(p)==240
    assert p.price_error.max()<1e-8 and p.parity_error.max()<1e-10
    assert set(p.iv_status)=={'identified','non-identifiable (rejected)'}
    assert p.reprice_error.max()<1e-8
    # IV error measured, not enforced as universal near-flat-root tolerance.
    assert p.iv_error.max()<1e-6

@pytest.mark.parametrize('metric,tolerance',[('delta',2e-7),('gamma',2e-8),('vega',1e-6),('theta',1e-6)])
def test_greek_grid(metric,tolerance):
    g=greek_grid(); assert len(g)==72
    assert g[g.metric==metric].abs_error.max()<tolerance


def test_assignment_oracle():
    a=cash_oracle(); assert a[['cash_error','nav_error']].abs().to_numpy().max()==0


def test_sharpe_hand_oracle():
    # Deliberately asymmetric sample; central moments computed independently with scalar sums.
    x=[-.04,-.01,.01,.015,.025,.06]; n=len(x); mean=sum(x)/n
    v=sum((a-mean)**2 for a in x)/n
    s=mean/sqrt(v*n/(n-1)); m3=sum((a-mean)**3 for a in x)/n/v**1.5
    m4=sum((a-mean)**4 for a in x)/n/v**2
    se=sqrt((1-m3*s+(m4-1)*s*s/4)/(n-1)); b=.1
    p=.5*(1+erf((s-b)/se/sqrt(2)))
    q=estimate_sharpe(x)
    assert (q.periodic,q.skewness,q.kurtosis,q.standard_error,q.psr(b))==pytest.approx((s,m3,m4,se,p),rel=0,abs=1e-12)
    assert q.psr(q.periodic)==.5
    assert estimate_sharpe(np.array(x)*100).psr(b)==pytest.approx(p)

@pytest.mark.parametrize('x',[[],[1,2,3],[0]*10,[.02]*10,[0,1,2,float('nan')],[[1,2],[3,4]]])
def test_sharpe_degenerate(x):
    with pytest.raises(ValueError): estimate_sharpe(x)

@pytest.mark.parametrize('n,sd',[(0,1),(1.5,1),(2,0),(2,-1),(float('nan'),1),(True,1)])
def test_trial_inputs(n,sd):
    with pytest.raises(ValueError): expected_max_sharpe(n,sd)


def test_expected_max_independent_quadrature():
    # density of max of n independent normals: n*phi(x)*Phi(x)^(n-1)
    n=32; exact=quad(lambda x:x*n*norm.pdf(x)*norm.cdf(x)**(n-1),-10,10,epsabs=1e-11)[0]
    approximate=expected_max_sharpe(n,1.)
    assert abs(exact-approximate)<.05  # approximation error, not an equality test
    assert expected_max_sharpe(1,.1)==0
    assert expected_max_sharpe(64,.1)>expected_max_sharpe(32,.1)>0
    x=np.arange(20)/100-.07
    score,hurdle=deflated_sharpe(x,32,.1)
    assert score<estimate_sharpe(x).psr() and score==pytest.approx(estimate_sharpe(x).psr(hurdle))


def test_monte_carlo_replay():
    a=selection_experiment(replications=12,periods=40,trials=8,rho=.7)
    b=selection_experiment(replications=12,periods=40,trials=8,rho=.7)
    assert a.equals(b); assert (a.selected_sr>=a.predeclared_sr).all()
    assert (a.selected_dsr_independent<=a.selected_psr).all()
    # rho=1 gives identical trials within each replication.
    c=selection_experiment(replications=12,periods=40,trials=8,rho=1.)
    np.testing.assert_allclose(c.selected_sr,c.predeclared_sr,rtol=0,atol=1e-14)
    assert dependence_experiment(replications=20).equals(dependence_experiment(replications=20))


def test_attribution_independent_compound():
    r=[.04,-.02]; a=[[.03,.01],[-.015,-.005]]; z=link(r,a)
    total=1.04*.98-1
    assert z.compounded_contribution.sum()==pytest.approx(total,abs=1e-14)
    assert z.log_contribution.sum()==pytest.approx(log(1+total),abs=1e-14)
    assert z.compounded_contribution.tolist()==pytest.approx([.75*total,.25*total],abs=1e-14)
    z=link([.25,-.2],[[.25,0],[0,-.2]])
    assert z.compounded_contribution.sum()==pytest.approx(0,abs=1e-14)


def test_expected_max_formula_exact():
    # Formula equality is distinct from the error of the approximation itself.
    from statistics import NormalDist
    for n in (2,4,32,128):
        gamma=.5772156649015329; sd=.083; mu=-.012
        expected=mu+sd*((1-gamma)*NormalDist().inv_cdf(1-1/n)+gamma*NormalDist().inv_cdf(1-1/(n*exp(1))))
        assert expected_max_sharpe(n,sd,null_mean=mu)==pytest.approx(expected,rel=0,abs=1e-13)


def test_holdout_and_dsr_against_explicit_draws():
    # Independent reference with a declared RNG stream and scalar moments.
    from statistics import NormalDist
    seed=913; periods=40; trials=8; rho=.3; reps=24
    result=selection_experiment(seed=seed,replications=reps,periods=periods,trials=trials,rho=rho)
    rng=np.random.default_rng(seed); gamma=.5772156649015329
    # Student-t variance: df/(df-2), divided by sample size.
    hurdle=sqrt((periods-1)/(periods-3)/periods)*((1-gamma)*NormalDist().inv_cdf(1-1/trials)+gamma*NormalDist().inv_cdf(1-1/(trials*exp(1))))
    def score(a,b):
        mean=float(np.mean(a)); centered=a-mean; v=float(np.mean(centered**2)); sr=mean/float(np.std(a,ddof=1))
        skew=float(np.mean(centered**3))/v**1.5; kurt=float(np.mean(centered**4))/v**2
        se=sqrt((1-skew*sr+(kurt-1)*sr**2/4)/(len(a)-1))
        return sr,NormalDist().cdf((sr-b)/se)
    for row in result.itertuples():
        common=rng.standard_normal((1,periods)); idiosyncratic=rng.standard_normal((trials,periods))
        x=.01*(sqrt(rho)*common+sqrt(1-rho)*idiosyncratic)
        winner=max(range(trials),key=lambda j:score(x[j],0.)[0]); fresh=.01*rng.standard_normal(periods)
        assert row.winner==winner
        assert (row.selected_sr,row.selected_dsr_independent)==pytest.approx(score(x[winner],hurdle),rel=0,abs=1e-12)
        assert (row.holdout_sr,row.holdout_psr)==pytest.approx(score(fresh,0.),rel=0,abs=1e-12)
        assert row.holdout_sr!=row.selected_sr


def test_ar_stationary_marginal_scale():
    result=dependence_experiment(seed=919,replications=2000,periods=80,phis=(0.,.8,-.8))
    # Each standardized return has unit second moment under the stated model.
    assert np.all(np.abs(result.standardized_second_moment-1)<.06)


def test_measured_leakage_false_negatives():
    from options_lab.validation import leakage_counterexamples
    x=leakage_counterexamples()
    assert x.detected.tolist()==[True,False,False,False]
    assert x.detected.equals(x.expected_detection)
    assert x.feature_original.iloc[2] and x.feature_counterfactual.iloc[2]


def test_measured_quote_coverage_limits():
    from options_lab.validation import quote_coverage_limits
    x=quote_coverage_limits()
    assert x.outcome.tolist()==['fill']*6+['reject','last wins']
    assert x.detail.iloc[-1]=='9/9.2'


def test_null_calibration_replay():
    from options_lab.statistics import iid_null_calibration
    x=iid_null_calibration(seed=18,replications=600,periods=40)
    assert x==iid_null_calibration(seed=18,replications=600,periods=40)
    assert x['lower']<=x['rate']<=x['upper'] and x['replications']==600
