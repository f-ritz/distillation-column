from core.fug import *
from cubic import gas_state,EOS_NAMES,R
from types import SimpleNamespace
models=('Raoult','Wilson','NRTL','UNIQUAC',*EOS_NAMES)
# Demonstration Antoine constants in mmHg, degrees C. Enthalpy data are approximate.
defaults="""Benzene 6.90565 1211.033 220.79 136 30700 562.02 48.94 0.212
Toluene 6.95464 1344.8 219.48 157 33200 591.75 41.26 0.264
Cumene 6.93666 1460.793 207.777 205 37000 631 32.1 0.326"""
def norm(x):
    check(min(x)>=0 and sum(x)>0,'Invalid composition')
    return x/sum(x)
class Fluid:
    def __init__(self,p,names):
        self.m=p['Model']
        self.P=p['Pressure']
        db={r[0]:r[1:] for r in map(str.split,p['Properties'].splitlines()) if r}
        check(all(k in db for k in names),'Add a property row for each feed component')
        try:
            self.data=np.array([db[k] for k in names],float)
        except ValueError as exc:
            raise ValueError('Fill in all numeric pure-component properties for your feed on the Properties tab.') from exc
        check(self.data.shape==(len(names),8) and np.isfinite(self.data).all(),'Provide eight finite property values for each feed component.')
        self.A,self.B,self.C,self.cp,self.hv,tc,pc,w=self.data.T
        self.props=[SimpleNamespace(tc=t,pc=b,omega=o) for t,b,o in zip(tc,pc,w)]
        self.cubic=self.m in EOS_NAMES
        if self.m in models[1:4]:
            check(len(names)==2,'Activity models require a binary feed')
            self.params=list(map(float,p['Interactions'].split()))
            check(len(self.params)=={'Wilson':2,'NRTL':3,'UNIQUAC':6}[self.m],'Check interaction parameter count')
    def gamma(self,x):
        if self.m=='Raoult':return np.ones(len(x))
        a,b,*rest=self.params
        if self.m=='Wilson':
            check(min(a,b)>0,'Positive Wilson Λ required')
            L=np.array([[1,a],[b,1]])
            return np.exp(1-np.log(L@x)-L.T@(x/(L@x)))
        if self.m=='NRTL':
            t=np.array([[0,a],[b,0]])
            G=np.exp(-rest[0]*t)
            den=x@G
            mean=(x@(G*t))/den
            return np.exp(mean+(G*(t-mean))@(x/den))
        r,q=np.array(rest[:2]),np.array(rest[2:])
        check(min(a,b,*rest)>0,'Positive UNIQUAC factors required')
        tau=np.array([[1,a],[b,1]])
        phi=r/(x@r);theta=q/(x@q)
        l=5*(r-q)-r+1
        S=(theta*x)@tau
        return np.exp(np.log(phi)+5*q*np.log(theta/phi)+l-phi*(x@l)+q*(1-np.log(S)-tau@(theta*x/S)))
    def K(self,T,x,y):
        if self.cubic:
            l=gas_state(self.m,T,self.P,x,self.props,True)
            v=gas_state(self.m,T,self.P,y,self.props)
            check(v.z-l.z>1e-5,'No distinct cubic liquid and vapor roots at trial state')
            return l.phi/v.phi
        return self.gamma(x)*10**(self.A-self.B/(T-273.15+self.C))*.00133322368/self.P
    def flash(self,T,z):
        K=np.exp(np.log(self.data[:,6]/self.P)+5.373*(1+self.data[:,7])*(1-self.data[:,5]/T)) if self.cubic else self.K(T,z,z)
        for _ in range(150):
            def rr(v):return sum(z*(K-1)/(1+v*(K-1)))
            v=0 if rr(0)<=0 else 1 if rr(1)>=0 else brentq(rr,0,1)
            x=norm(z/(1+v*(K-1)));y=norm(x*K)
            new=self.K(T,x,y)
            if max(abs(np.log(new/K)))<1e-8:return v,x,y
            K=np.sqrt(new*K)
        raise ValueError('Flash failed to converge')
    def point(self,z,dew=False):
        def f(T):
            x=y=z
            for _ in range(100):
                k=self.K(T,x,y)
                u=z/k if dew else z*k
                if max(abs(norm(u)-(x if dew else y)))<1e-8:return sum(u)-1
                if dew:x=norm(u)
                else:y=norm(u)
            raise ValueError('Incipient composition did not converge')
        prev=None
        for t in np.linspace(max(180,280-min(self.C)),min(self.data[:,5])-.1,125):
            try:v=f(t)
            except ValueError:prev=None;continue
            if prev and v*prev[1]<=0:return brentq(f,prev[0],t)
            prev=t,v
        raise ValueError('No bracket for saturation temperature. Check pressure and properties')
    def H(self,T,x,vapor):
        return x@(self.cp*(T-298.15)+vapor*self.hv)
def phase(p):
    w,z=p['fluid'],p['z']
    T=p['Temperature']
    v,x,y=w.flash(T,z)
    b=w.point(z);d=w.point(z,True)
    q=1-v if 0<v<1 else 1-v+(np.clip(T,b,d)-T)*(z@w.cp)/(z@w.hv)
    return dict(bubble_K=b,dew_K=d,vapor_fraction=v,estimated_q=q,phase='liquid' if v==0 else 'vapor' if v==1 else 'two phase'),[['Component','x','y']]+[[n,a if v<1 else '-',b if v>0 else '-'] for n,a,b in zip(p['names'],x,y)]

def fixed_flash(p):
    K=np.array(p['K values'].split(),float)
    z=p['z']
    check(len(K)==len(z) and min(K)>0 and np.isfinite(K).all() and not np.allclose(K,1),'Supply one positive K per species with distinct phases')
    def rr(v):return sum(z*(K-1)/(1+v*(K-1)))
    v=0 if rr(0)<=0 else 1 if rr(1)>=0 else brentq(rr,0,1)
    l=(1-v)*p['Flow']*z/(1+v*(K-1))
    return dict(vapor_fraction=v,V_kmol_h=v*p['Flow'],L_kmol_h=(1-v)*p['Flow']),[['Component','Liquid','Vapor']]+list(zip(p['names'],l,p['Flow']*z-l))

def external(p):
    check(len(p['names'])==2,'Binary feed required')
    F=p['Flow']
    z=p['z'][0]
    mass=p['Balance basis']=='Mass'
    if mass:
        F*=p['z']@p['mw']
        z=norm(p['z']*p['mw'])[0]
    b,d=p['Bottom x'],p['Top x']
    check(0<=b<z<d<=1 and p['Reflux']>=0,'Require bottoms < feed < top')
    D=F*(z-b)/(d-b)
    hf,hd,hb,hv=map(float,p['Enthalpies'].split())
    qc=D*(1+p['Reflux'])*(hd-hv)
    qr=D*hd+(F-D)*hb-F*hf-qc
    return dict(basis='kg/h' if mass else 'kmol/h',distillate=D,bottoms=F-D,condenser_kW=qc/3600,reboiler_kW=qr/3600),[['Product','Light fraction'],['D',d],['B',b]]
