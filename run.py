import tkinter as tk
from tkinter import ttk,messagebox,filedialog,simpledialog
import sys,json,os
from pathlib import Path
from core.fug import *
from version import VERSION,LEVEL
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
import csv

def shortcut(p):
    names,z,a,mw=feed(p)
    c=FUGKDistillation(names,dict(zip(names,z)),dict(zip(names,a)),p['Flow'],p['q'],p['Pressure'],p['Light'],p['Heavy'])
    s=c.calculate(p['LK recovery'],p['HK recovery'],p['R multiple'])
    D=sum(v[0] for v in s.component_splits.values())
    return dict(min_stages=s.N_min,min_reflux=s.R_min,reflux=s.R_actual,stages=s.N_actual,Kirkbride=s.feed_stage_actual,Fenske_location=s.feed_stage_min*s.N_actual/s.N_min,distillate=D,bottoms=p['Flow']-D,notes=' '.join(s.warnings)),[['Component','D kmol/h','B kmol/h','xD','xB']]+[[k,*s.component_splits[k],s.distillate_composition[k],s.bottoms_composition[k]] for k in names]

def feed(p):
    rows=[r.split() for r in p['Components'].splitlines() if r.strip()]
    names=[r[0] for r in rows]
    z,a,mw=np.array([r[1:4] for r in rows],float).T
    check(len(names)>=2 and len(set(names))==len(names) and min(mw)>0 and min(z)>0 and min(a)>0 and abs(z.sum()-1)<1e-6,'Use unique names and positive fractions totaling one')
    if p['Fractions']=='Mass':z=z/mw/(z/mw).sum()
    return names,z,a,mw

pages={}
def page(name):pages[name]=ttk.Frame(book,padding=12);book.add(pages[name],text='  '+name+'  ');return pages[name]
vars={}
def field(w,k,v,label=None):
    r=len(w.grid_slaves())//2
    ttk.Label(w,text=label or k).grid(row=r,column=0,padx=6,pady=4,sticky='w')
    if isinstance(v,tuple):
        obj=ttk.Combobox(w,values=v,state='readonly',width=21);obj.current(0)
    elif isinstance(v,str) and '\n' in v:
        obj=tk.Text(w,width=45,height=6,font=('Consolas',10),undo=True);obj.insert('1.0',v)
    else:
        obj=ttk.Entry(w,width=24);obj.insert(0,v)
    vars[k]=obj,v
    obj.grid(row=r,column=1,pady=4,sticky='ew')
    return obj
def put(k,v):
    w,_=vars[k]
    if isinstance(w,tk.Text):w.delete('1.0','end');w.insert('1.0',v)
    elif isinstance(w,ttk.Combobox):w.set(v)
    else:w.delete(0,'end');w.insert(0,v)
def read():
    return {k:w.get('1.0','end-1c') if isinstance(w,tk.Text) else w.get() for k,(w,v) in vars.items()}
def solve():
    p=read()
    for k,(w,v) in vars.items():
        if isinstance(v,(float,int)):
            p[k]=float(p[k]);check(np.isfinite(p[k]),k+' must be finite')
    if p['Flow basis']=='kg/h':
        _,z,_,mw=feed(p);p['Flow']/=z@mw
    check(min(p['Flow'],p['Pressure'])>0,'Positive flow and pressure required')
    p["names"],p["z"],p["alpha"],p["mw"]=feed(p)
    if p["Calculation"]!="Shortcut" and not (p["Calculation"] in ("McCabe–Thiele","Rayleigh batch") and p["Curve"]=="Constant α"):p["fluid"]=Fluid(p,p["names"])
    return p,modes[p['Calculation']](p)
def display(case):
    global report
    p,(metrics,rows)=case
    fmt=lambda x:f'{x:.7g}' if isinstance(x,(float,np.floating)) else str(x)
    report=[['Calculation',p['Calculation']],*metrics.items(),[],*rows,[],['Inputs','Flow converted to kmol/h'],*[(k,v) for k,v in p.items() if k in vars]]
    out.delete('1.0','end')
    out.insert('end',p['Calculation']+'\n\n'+'\n'.join(f'{k:24} {fmt(v)}' for k,v in metrics.items())+'\n\n')
    for row in rows:out.insert('end',''.join(f'{fmt(v):>17}' for v in row)+'\n')
    fig.clear()
    if "plot" in p:
        ax=fig.add_subplot()
        for x,y,label in p["plot"]:ax.plot(x,y,label=label)
        ax.legend();ax.set_title(p["Calculation"])
    canvas.draw()
    book.select(results)
def execute():
    try:display(solve())
    except Exception as e:messagebox.showerror('Check design',str(e))
def fileop(mode):
    try:
        if mode=='Open':
            path=filedialog.askopenfilename(filetypes=[('Design','*.json')])
            if path:
                for k,v in json.loads(Path(path).read_text(encoding='utf8')).items():
                    if k in vars:put(k,v)
                book.select(setup)
            return
        path=filedialog.asksaveasfilename(defaultextension='.csv' if mode=='Export CSV' else '.json')
        if not path:return
        if mode=='Save':Path(path).write_text(json.dumps(read(),indent=2),encoding='utf8')
        else:
            check(report,'Calculate before exporting')
            with open(path,'w',newline='',encoding='utf-8-sig') as f:csv.writer(f).writerows(report)
    except Exception as e:messagebox.showerror(mode,str(e))
root=tk.Tk()
root.title('Distillation Column Designer '+VERSION)
root.geometry('1120x740')
if sys.platform=='win32' and Path(__file__).with_name('column.ico').exists():root.iconbitmap(default=str(Path(__file__).with_name('column.ico')))
tk.Label(root,text='Distillation Column Designer',bg='#17374e',fg='white',font=('Segoe UI',18,'bold'),padx=20,pady=12,anchor='w').pack(fill='x')
bar=ttk.Frame(root,padding=8);bar.pack(fill='x')
book=ttk.Notebook(root);book.pack(fill='both',expand=True)
setup=page('Feed')
field(setup,'Components','Benzene 0.4 2.25 78.11\nToluene 0.3 1 92.14\nCumene 0.3 0.21 120.19','Name   fraction   α   MW (g/mol)')
for k,v in [('Fractions',('Mole','Mass')),('Flow',100),('Flow basis',('kmol/h','kg/h')),('Pressure',1.01325),('Light','Toluene'),('Heavy','Cumene'),('LK recovery',.95),('HK recovery',.95),('R multiple',2/.636),('q',0)]:field(setup,k,v,{'Pressure':'Pressure (bar abs)','R multiple':'Operating R / minimum R','q':'Feed q (1 liquid, 0 vapor)'}.get(k))
modes={'Shortcut':shortcut}
report=[]
from vle import *
thermo=page('Properties')
field(thermo,'Model',models)
field(thermo,'Temperature',375,'Feed temperature (K)')
field(thermo,'Properties',defaults,'Name A B C Cp ΔHv Tc Pc ω')
field(thermo,'Interactions','','Binary interactions')
ttk.Label(thermo,text='Antoine mmHg / °C • Cp J/mol/K • ΔHv J/mol • Tc K • Pc bar\nWilson Λ12 Λ21   |   NRTL τ12 τ21 α   |   UNIQUAC τ12 τ21 r1 r2 q1 q2\nUse space-separated values at operating conditions. Example properties are estimates.').grid(row=4,columnspan=2,pady=12)
modes['Flash & saturation']=phase

from binary import binary
design=page('Column')
for k,v in [('Top x',.95),('Bottom x',.05),('Reflux',3),('Curve',('Constant α','Properties'))]:field(design,k,v)
modes['McCabe–Thiele']=binary
plotpage=page('Plot')
fig=Figure(figsize=(7,5),tight_layout=True)
canvas=FigureCanvasTkAgg(fig,master=plotpage);canvas.get_tk_widget().pack(fill='both',expand=True)
def pair():
    put('Components','Benzene .5 2.5 78.11\nToluene .5 1 92.14')
    put('Light','Benzene');put('Heavy','Toluene');put('q',1);put('Calculation','McCabe–Thiele')
    book.select(design)
ttk.Button(bar,text='Binary example',command=pair).pack(side='left')

from mesh import mesh
for k,v in [('Stages',8),('Feed stage',4),('D fraction',.5)]:field(design,k,v)
modes['MESH rating']=mesh

from sizing import size
hardware=page('Internals')
for k,v,unit in [('Internals',('Trays','Packing'),''),('Liquid density',800,'kg/m³'),('Capacity',.09,'m/s'),('Flood fraction',.75,''),('Efficiency',.65,'overall trays'),('Spacing',.61,'m'),('HETP',.6,'m'),('Gradient',.5,'kPa/tray or kPa/m'),('Active fraction',.85,'trays'),('Allowance',3,'m')]:field(hardware,k,v,k+'  '+unit)
modes['Preliminary sizing']=size

from sizing import economics
cost=page('Economics')
for k,v,unit in [('Low R',1,''),('High R',5,''),('Hours',8000,'per year'),('Heat price',25,'$/MWh'),('Cooling price',3,'$/MWh'),('Shell cost',2000,'installed $/m²'),('Annual factor',.2,'1/year'),('Steam latent',2100,'kJ/kg'),('Water rise',10,'K')]:field(cost,k,v,k+'  '+unit)
ttk.Label(cost,text='Illustrative prices. Uses Column → Top x for minimum light-key purity.').grid(row=10,columnspan=2)
modes['Reflux economics']=economics

from binary import batch
extra=page('Options')
field(extra,'Condenser',('Total','Partial'))
field(extra,'Extra feeds','\n','Stage   kmol/h   K   q\nSame composition as feed')
field(extra,'Liquid draws','\n','Stage   kmol/h')
field(extra,'Remaining',.5,'Batch fraction remaining')
modes['Rayleigh batch']=batch

# EXTENSIONS
results=page('Results')
out=tk.Text(results,wrap='none',font=('Consolas',11),padx=14,pady=10)
for axis,side,fill,fn,key in [('horizontal','bottom','x',out.xview,'xscrollcommand'),('vertical','right','y',out.yview,'yscrollcommand')]:
    sc=ttk.Scrollbar(results,orient=axis,command=fn);sc.pack(side=side,fill=fill);out.configure(**{key:sc.set})
out.pack(fill='both',expand=True)
for m in ['Open','Save','Export CSV']:ttk.Button(bar,text=m,command=lambda m=m:fileop(m)).pack(side='left',padx=3)
combo=ttk.Combobox(bar,values=list(modes),state='readonly',width=26);combo.current(0);combo.pack(side='left',padx=12);vars['Calculation']=combo,tuple(modes)
ttk.Button(bar,text='Calculate',command=execute).pack(side='right')
if '--smoke-test' in sys.argv:
    display(solve());root.update();root.destroy()
else:root.mainloop()
