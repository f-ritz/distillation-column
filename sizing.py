from mesh import mesh
from vle import *
def size(p):
    s,rows=mesh(p)
    x,y,T,V,L=p['profile']
    rho,cap,load,eff,spacing,hetp,dp,openarea,extra=[p[k] for k in ['Liquid density','Capacity','Flood fraction','Efficiency','Spacing','HETP','Gradient','Active fraction','Allowance']]
    check(min(rho,cap,spacing,hetp,dp)>0 and 0<load<1 and 0<eff<=1 and 0<openarea<=1 and extra>=0,'Check hydraulic inputs')
    vapor=p['Pressure']*1e5*(y@p['mw'])/(8314*T)
    check(min(rho-vapor)>0,'Check phase densities')
    flood=cap*np.sqrt((rho-vapor)/vapor)
    packed=p['Internals']=='Packing'
    area=V/3600*8314*T/(p['Pressure']*1e5)/(load*flood)/(1 if packed else openarea)
    i=np.argmax(area)
    contacts=len(T)-1-int(p.get('Condenser')=='Partial')
    trays=int(np.ceil(contacts/eff))
    active=contacts*hetp if packed else (trays-1)*spacing
    s.update(diameter_m=np.sqrt(4*area[i]/np.pi),controlling_load=int(i+1),physical_trays=0 if packed else trays,active_height_m=active,shell_height_m=active+extra,drop_kPa=dp*(active if packed else trays))
    return s,[['Contact','V kg/m³','Flood m/s','Area m²','% flood']]+[[k+1,vapor[k],flood[k],area[k],100*load*area[k]/area[i]] for k in range(len(T))]

def economics(p):
    lo,hi,hours,steam,cooling,cost,annual,latent,rise=[p[k] for k in ['Low R','High R','Hours','Heat price','Cooling price','Shell cost','Annual factor','Steam latent','Water rise']]
    check(0<lo<hi and min(hours,latent,rise)>0 and min(cost,annual,steam,cooling)>=0,'Check utility and economic assumptions')
    rows=[['R','xD LK','Heat kW','Cool kW','Steam kg/h','Water kg/h','Installed','Annual','Status']]
    feasible=[]
    for r in np.linspace(lo,hi,15):
        try:
            s,_=size(dict(p,Reflux=r))
            h=s['reboiler_kW'];c=-s['condenser_kW']
            check(min(h,c)>=0,'Duty reversal')
            capital=cost*np.pi*s['diameter_m']*s['shell_height_m']
            total=capital*annual+hours*(h*steam+c*cooling)/1000
            x=s['xD '+p['Light']]
            rows.append([r,x,h,c,3600*h/latent,3600*c/4.184/rise,capital,total,'OK' if x>=p['Top x'] else 'Below purity'])
            if x>=p['Top x']:feasible.append((total,r))
        except ValueError as exc:rows.append([r,*['']*7,str(exc)])
    p['plot']=[([r[0] for r in rows[1:] if r[-1]=='OK'],[r[7] for r in rows[1:] if r[-1]=='OK'],'Annual cost vs reflux')]
    return dict(feasible_points=len(feasible),best_grid_R=min(feasible)[1] if feasible else 'None',annual_cost=min(feasible)[0] if feasible else 'No feasible design'),rows
