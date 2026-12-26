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
