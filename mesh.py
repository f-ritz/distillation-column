from vle import *
from scipy.optimize import root
def mesh(p):
    w,z,F,R=p['fluid'],p['z'],p['Flow'],p['Reflux']
    N=int(p['Stages']);j=int(p['Feed stage'])-1
    check(3<=N<=100 and 0<=j<N and R>0 and N==p['Stages'] and j+1==p['Feed stage'],'Check stages (3–100), feed stage and reflux')
    check(not w.cubic,'Select Raoult or binary γ for MESH')
    c=len(z)
    f=np.zeros((N,c));f[j]=F*z
    hf=np.zeros(N);side=np.zeros(N)
    def heat(t,q):
        return w.H(t,z,False)+(1-q)*(z@w.hv)
    hf[j]=F*heat(p['Temperature'],p['q'])
    for s in p.get('Extra feeds','').splitlines():
        if not s.strip():continue
        k,g,t,q=map(float,s.split());i=int(k)-1
        check(0<=i<N and k==i+1 and g>0,'Check extra feed')
        f[i]+=g*z;hf[i]+=g*heat(t,q)
    for s in p.get('Liquid draws','').splitlines():
        if not s.strip():continue
        k,g=map(float,s.split());i=int(k)-1
        check(0<=i<N-1 and k==i+1 and g>0,'Check side draw')
        side[i]+=g
    F=f.sum()
    D=p['D fraction']*F;B=F-D-side.sum()
    check(min(D,B)>0,'Invalid distillate or side draws')
    partial=p.get('Condenser')=='Partial'
    if partial:check(f[0].sum()==0 and side[0]==0,"Place feeds and draws below the partial condenser")
    t0=w.point(z)
    scale=F*(w.hv@z)
    def residual(u,output=False):
        U=u.reshape(N,c+1)
        x=np.c_[U[:,:c-1],1-U[:,:c-1].sum(1)]
        T=U[:,c-1]*100
        V=U[:,c]*F
        L=np.r_[V[1:]+np.cumsum(f.sum(1)-side)[:-1]-D,B]
        y=np.array([row*w.K(t,row,row) for t,row in zip(T,x)])
        xd=y[0]
        if partial:
            # top equilibrium stage is the condenser, partial mode has N contacts
            L[0]=R*D
        l=L[:,None]*x;v=V[:,None]*y
        mb=f-l-v-side[:,None]*x
        mb[1:]+=l[:-1];mb[:-1]+=v[1:]
        if not partial:mb[0]+=R*D*xd
        hl=x@w.cp*(T-298.15)
        hv=y@w.cp*(T-298.15)+y@w.hv
        eb=hf-(L+side)*hl-V*hv
        eb[1:]+=L[:-1]*hl[:-1];eb[:-1]+=V[1:]*hv[1:]
        if not partial:eb[0]+=R*D*(xd@w.cp)*(T[0]-298.15)
        bc=[V[0]-D,V[1]-(R+1)*D] if partial else [V[0]-(R+1)*D]
        if output:return x,y,T,V,L,mb,eb,xd
        return np.r_[y.sum(1)-1,mb[:,:-1].ravel()/F,np.array(bc)/F,eb[int(partial):-1]/scale]
    guess=np.tile(np.r_[z[:-1],t0/100,(R+1)*D/F],(N,1))
    if partial:guess[0,-1]=D/F
    sol=root(residual,guess.ravel(),tol=1e-10)
    x,y,T,V,L,mb,eb,xd=residual(sol.x,True)
    err=max(abs(residual(sol.x)))
    check(err<1e-7 and np.max(abs(mb))/F<1e-7 and min(V)>0 and min(L)>0 and min(T)>0 and x.min()>=-1e-9 and y.min()>=-1e-9,'MESH failed physical or residual checks. Review split, stage count and reflux.')
    qc=-eb[0] if partial else -V[0]*(xd@w.hv)
    qr=-eb[-1]
    balance=hf.sum()+qc+qr-D*(xd@w.cp*(T[0]-298.15)+partial*(xd@w.hv))-B*(x[-1]@w.cp)*(T[-1]-298.15)-sum(side*(x@w.cp)*(T-298.15))
    check(abs(balance)<scale*1e-6,'Overall energy balance failed')
    p['profile']=x,y,T,V,L
    p['plot']=[(range(1,N+1),x[:,i],k+' liquid') for i,k in enumerate(p['names'])]
    info=dict(D_kmol_h=D,B_kmol_h=B,condenser_kW=qc/3600,reboiler_kW=qr/3600,residual=err,energy_error_kW=balance/3600,evaluations=sol.nfev)
    info.update({'xD '+k:v for k,v in zip(p['names'],xd)})
    return info,[['Contact','K','V kmol/h','L kmol/h']+['x '+n for n in p['names']]+['y '+n for n in p['names']]]+[[i+1,T[i],V[i],L[i],*x[i],*y[i]] for i in range(N)]
