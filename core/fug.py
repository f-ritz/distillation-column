import numpy as np
from scipy.optimize import brentq
from scipy.special import expit,logit
from dataclasses import dataclass

@dataclass
class DistillationResults:
    N_min:float
    R_min:float
    N_actual:float
    R_actual:float
    feed_stage_min:int
    feed_stage_actual:int
    distillate_composition:dict
    bottoms_composition:dict
    component_recoveries:dict
    component_splits:dict
    warnings:list
    @property
    def feed_stage(self):return self.feed_stage_actual

def check(ok,msg):
    if not ok:raise ValueError(msg)

class FUGKDistillation:
    def __init__(self,components,z_feed,alpha,feed_flow=100,q=1,pressure=1,lk=None,hk=None):
        self.names=list(components)
        self.z=np.array([z_feed[k] for k in components],float)
        self.a=np.array([alpha[k] for k in components],float)
        self.i=self.names.index(lk or components[0])
        self.j=self.names.index(hk or components[-1])
        self.F,self.q=feed_flow,q
        check(len(set(components))==len(components) and min(self.z)>0 and abs(sum(self.z)-1)<1e-6 and min(self.a)>0 and feed_flow>0 and pressure>0,'Use unique components, positive fractions totaling one and positive flow, pressure and volatility')
    def calculate(self,lk_recovery_d=.99,hk_recovery_b=.99,R_over_Rmin=1.3,max_stages=None):
        l,h,m=lk_recovery_d,hk_recovery_b,R_over_Rmin
        a,z,i,j=self.a,self.z,self.i,self.j
        check(0<l<1 and 0<h<1 and l+h>1 and m>1,'Check key recoveries and reflux multiple (>1)')
        check(a[i]>a[j],'Select a more volatile light key')
        n=(logit(l)+logit(h))/np.log(a[i]/a[j])
        r=expit(n*np.log(a/a[j])-logit(h))
        d=z*r
        b=z-d
        D=d.sum()
        B=b.sum()
        xd=d/D
        xb=b/B
        # Underwood case C for distributing components between keys
        mid=np.where((a>a[j])&(a<a[i]))[0]
        poles=np.unique(np.r_[a[j],a[mid],a[i]])
        check(len(poles)==len(mid)+2,'Combine duplicate intermediate volatilities')
        roots=[brentq(lambda t:sum(a*z/(a-t))+self.q-1,np.nextafter(u,v),np.nextafter(v,u)) for u,v in zip(poles,poles[1:])]
        M=a/(a-np.array(roots)[:,None])
        fixed=d.copy()
        fixed[mid]=0
        sol=np.linalg.solve(np.column_stack((np.ones(len(M)),-M[:,mid])),M@fixed)
        fixed[mid]=sol[1:]
        check(np.all(fixed>=-1e-9) and np.all(fixed<=z+1e-9),'Underwood split outside feasible range')
        rm=sol[0]/fixed.sum()-1
        check(rm>0,'No positive minimum reflux for these specifications')
        R=m*rm
        x=(R-rm)/(R+1)
        y=1-18.5715*x if x<=.01 else .16595*(1-x) if x>=.9 else .545827-.591422*x+.002743/x
        N=(n+y)/(1-y)
        check(max_stages is None or N<=max_stages,'Stage limit exceeded')
        nf=np.log(xd[i]*z[j]/xd[j]/z[i])/np.log(a[i]/a[j])
        ratio=(B/D*z[j]/z[i]*(xb[i]/xd[j])**2)**.260
        pack=lambda v:dict(zip(self.names,v))
        return DistillationResults(n,rm,N,R,max(1,round(nf)),max(1,round((1+N*ratio)/(1+ratio))),pack(xd),pack(xb),pack(r),pack(zip(d*self.F,b*self.F)),['Nonkeys use total reflux splits. Intermediate splits at minimum reflux may differ.'] if len(z)>2 else [])
