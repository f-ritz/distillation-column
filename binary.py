from vle import *
def xy(p):
    check(len(p['z'])==2,'Use two components with the more volatile one first')
    a=p['alpha'][0]/p['alpha'][1]
    check(a>1,'Put the light component first')
    x=np.linspace(0,1,301)
    y=a*x/(1+(a-1)*x)
    if p['Curve']=='Properties':
        w=p['fluid']
        for i,t in enumerate(x[1:-1],1):
            z=np.array([t,1-t])
            T=w.point(z)
            _,_,v=w.flash(T,z)
            y[i]=v[0]
    check(min(np.diff(y))>0,'Nonmonotone equilibrium curve')
    return x,y

def binary(p):
    x,y=xy(p)
    d,b,z,q,R=p['Top x'],p['Bottom x'],p['z'][0],p['q'],p['Reflux']
    check(0<b<z<d<1 and R>0,'Require 0 < bottoms < feed < top < 1 and positive reflux')
    D=p['Flow']*(z-b)/(d-b)
    def lines(R):
        m=R/(R+1);c=d/(R+1)
        xf=(z-(1-q)*c)/(q+(1-q)*m)
        check(b<xf<d,'Feed intersection outside separation')
        return xf,lambda t:m*t+c,lambda t:b+(t-b)*(m*xf+c-b)/(xf-b)
    pins=np.where(np.diff(np.sign(q*x+(1-q)*y-z)))[0]
    check(len(pins)>0,'No feed pinch')
    j=pins[0]
    xp=brentq(lambda t:q*t+(1-q)*np.interp(t,x,y)-z,x[j],x[j+1])
    yp=np.interp(xp,x,y)
    check(yp>xp,'Infeasible separation')
    rm=(d-yp)/(yp-xp)
    xf,top,bot=lines(R)
    t=d;steps=[(d,d)];rows=[['Stage','x','y']];nf=None
    for n in range(1,2001):
        u=np.interp(t,y,x)
        check(u<t-1e-10 and u<steps[-1][0]-1e-10,'Pinch or infeasible split')
        rows.append([n,u,t]);steps.append((u,t))
        if u<=xf and nf is None:nf=n
        if u<=b:break
        t=top(u) if u>xf else bot(u)
        steps.append((u,t))
    else:raise ValueError('No solution in 2000 steps')
    p['plot']=[(x,y,'Equilibrium'),([0,1],[0,1],'Diagonal'),([b,xf,d],[b,top(xf),d],'Operating lines'),([z,xf],[z,top(xf)],'Feed'),(*zip(*steps),'Stages')]
    return dict(stages=n,feed_stage=nf,feed_pinch_R=rm,distillate=D,bottoms=p['Flow']-D),rows

def batch(p):
    from scipy.integrate import solve_ivp
    x,y=xy(p)
    remaining=p['Remaining']
    z=p['z'][0]
    check(0<remaining<1,'Use a remaining fraction between zero and one')
    points=np.linspace(1,remaining,101)
    s=solve_ivp(lambda r,u:(np.interp(u,x,y)-u)/r,(1,remaining),[z],t_eval=points,rtol=1e-9,atol=1e-11)
    check(s.success,s.message)
    u=s.y[0]
    p['plot']=[(1-points,u,'Still x vs fraction removed'),(1-points,np.interp(u,x,y),'Vapor y')]
    return dict(still_x=u[-1],average_distillate_x=(z-remaining*u[-1])/(1-remaining)),[['Remaining','Liquid','Vapor']]+list(zip(points,u,np.interp(u,x,y)))
