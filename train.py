from mesh import mesh
from vle import *
def train(p):
    stages=p['Sequence'].splitlines()
    frac=p['Recycle']
    check(stages and 0<=frac<1,'Enter units and recycle below one')
    check(not p['Extra feeds'].strip() and not p['Liquid draws'].strip(),'Clear extra feeds and draws for the train')
    fresh=p['Flow']*p['z']
    recycle=np.zeros_like(fresh)
    for it in range(100):
        f=fresh+recycle
        records=[['Inlet',sum(f),*f]]
        products=np.zeros_like(f)
        for j,line in enumerate(stages):
            op,path,*args=line.split()
            check(path in ['D','B'],'Choose D or B to forward')
            z=norm(f)
            if op=='Flash':
                t,=map(float,args)
                v,x,y=p['fluid'].flash(t,z)
                d=v*f.sum()*y
            else:
                check(op=='Column','Choose Column or Flash')
                n,k,r,split=map(float,args)
                cfg=dict(p,z=z,Flow=f.sum(),Stages=n,Reflux=r,**{'Feed stage':k,'D fraction':split})
                s,_=mesh(cfg)
                d=s['D_kmol_h']*np.array([s['xD '+name] for name in p['names']])
            b=f-d
            check(min(b)>=-1e-7,'Negative bottoms flow')
            f,prod=(d,b) if path=='D' else (b,d)
            products+=prod
            records.append([str(j+1)+' product',sum(prod),*prod])
            records.append([str(j+1)+' forward',sum(f),*f])
        new=f*frac
        if max(abs(new-recycle))<1e-8*p['Flow']:break
        recycle=new
    else:raise ValueError('Recycle did not close')
    records.extend([['Recycle',sum(new),*new],['Final product',sum(f-new),*(f-new)]])
    return dict(iterations=it+1,component_error=max(abs(products+f-new-fresh))),[['Stream','kmol/h',*p['names']]]+records
