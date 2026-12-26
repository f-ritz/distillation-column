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
    if p["Calculation"] not in ("Shortcut","External balances","Fixed K flash") and not (p["Calculation"] in ("McCabe–Thiele","Rayleigh batch") and p["Curve"]!="Properties"):p["fluid"]=Fluid(p,p["names"])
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
                redraw()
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

from binary import binary,worked
field(page('VLE data'),'XY','0 0\n0.5 0.7\n1 1','Table curve · liquid x and vapor y per line')
design=page('Column')
for k,v in [('Top x',.95),('Bottom x',.05),('Reflux',3),('Curve',('Constant α','Properties','Table'))]:field(design,k,v)
modes['McCabe–Thiele']=binary
plotpage=page('Plot')
fig=Figure(figsize=(7,5),tight_layout=True)
canvas=FigureCanvasTkAgg(fig,master=plotpage);canvas.get_tk_widget().pack(fill='both',expand=True)
def pair():
    preset("7–1 to 7–3")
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

from train import train
sheet=page('Flowsheet')
field(sheet,'Recycle',0,'Final forward fraction recycled')
sequence=field(sheet,'Sequence','Column D 8 4 3 0.5\nColumn B 6 3 2 0.5','Unit   forward D/B   stages   feed   R   D/F\nFlash   forward D/B   K')
layout=tk.Canvas(sheet,width=900,height=240,bg='#eef6f7')
layout.grid(row=3,columnspan=2,sticky='ew',pady=15)
scroll=ttk.Scrollbar(sheet,orient='horizontal',command=layout.xview);scroll.grid(row=4,columnspan=2,sticky='ew')
layout.configure(xscrollcommand=scroll.set)
def redraw(*args):
    layout.delete('all')
    lines=sequence.get('1.0','end-1c').splitlines()
    layout.create_text(35,98,text='Feed',fill='#17374e')
    for i,line in enumerate(lines):
        x=135+165*i
        layout.create_line(x-80,98,x-49,98,arrow='last')
        tag='unit'+str(i)
        layout.create_rectangle(x-49,41,x+49,149,fill='#17374e',tags=tag)
        layout.create_text(x,94,text=str(i+1)+'\n'+' '.join(line.split()[:2]),fill='white',tags=tag)
        layout.create_line(x,41,x,15,x+60,15,arrow='last',fill='#167575')
        layout.create_line(x+49,98,x+85,98)
        layout.tag_bind(tag,'<Button-1>',lambda e,i=i:edit(i))
    X=165*len(lines)+55
    layout.create_text(X+40,98,text='Product')
    if vars['Recycle'][0].get() not in ('0','0.0',''):layout.create_line(X,98,X,200,65,200,65,98,arrow='last',fill='#167575')
    layout.configure(scrollregion=layout.bbox('all'))
def edit(i):
    lines=sequence.get('1.0','end-1c').splitlines()
    item=simpledialog.askstring('Unit','Edit row or clear to remove',initialvalue=lines[i])
    if item is None:return
    if item.strip():lines[i]=item
    else:lines.pop(i)
    put('Sequence','\n'.join(lines));redraw()
def append(line):
    sequence.insert('end',('\n' if sequence.get('1.0','end-1c') else '')+line);redraw()
ttk.Button(sheet,text='Add column',command=lambda:append('Column D 8 4 3 0.5')).grid(row=2,column=0)
ttk.Button(sheet,text='Add flash',command=lambda:append('Flash B 375')).grid(row=2,column=1)
sequence.bind('<KeyRelease>',redraw);vars['Recycle'][0].bind('<KeyRelease>',redraw)
redraw()
modes['Flowsheet']=train

field(extra,'K values','7 2.4 .8 .3','Fixed flash K values')
field(extra,'Balance basis',('Mole','Mass'),'External balance basis')
field(extra,'Enthalpies','125.52 251.04 376.56 1380.72','hF hD hB HV (kJ/kg or kJ/kmol)')
modes['Fixed K flash']=fixed_flash
modes['External balances']=external
def preset(which):
    for k,(obj,v) in vars.items():put(k,v[0] if isinstance(v,tuple) else v)
    if which in ('4–3','9–1'):
        for k,v in worked(which).items():put(k,v)
    elif which=='2–2':
        put('Components','C3 .30 7 44\nC4 .10 2.4 58\nC5 .15 .8 72\nC6 .45 .3 86')
        put('Flow',1000);put('Pressure',2);put('Temperature',323.15);put('Calculation','Fixed K flash')
    elif which=='3–1':
        put('Components','Ethanol .3 2 46.07\nWater .7 1 18.015')
        put('Fractions','Mass');put('Flow basis','kg/h');put('Balance basis','Mass')
        put('Flow',10000);put('Top x',.8);put('Calculation','External balances')
    elif which=='7.D1':
        pair();D=.386/.978
        put('Components','Benzene .4 2.4 78.11\nToluene .6 1 92.14')
        put('Flow',10);put('LK recovery',D*.992/.4);put('HK recovery',(1-D)*.986/.6)
        put('R multiple',1.1);put('Calculation','Shortcut')
    book.select(setup);redraw()
examples=ttk.Menubutton(bar,text='Wankat')
menu=tk.Menu(examples,tearoff=False);examples.configure(menu=menu);examples.pack(side='left')
for item in ['2–2','3–1','4–3','7–1 to 7–3','7.D1','9–1']:menu.add_command(label=item,command=lambda i=item:preset(i))
def lookup():
    from core.chemical_database import search_chemicals
    name=simpledialog.askstring('PubChem','Name or CAS to send to PubChem')
    if not name:return
    job=pool.submit(search_chemicals,name,5)
    def done():
        if not job.done():return root.after(150,done)
        try:
            options=job.result()
            check(options,'No matches or service unavailable')
            idx=simpledialog.askinteger('Select result','\n'.join(f"{i+1}. {v['name']}   {v['formula']}   MW {v['mw']}" for i,v in enumerate(options)),minvalue=1,maxvalue=len(options))
            if idx:
                v=options[idx-1]
                put('Components',read()['Components'].strip()+'\n'+v['name'].replace(' ','_')+' EDIT_fraction EDIT_alpha '+str(v['mw']))
                book.select(setup)
        except Exception as e:messagebox.showerror('Lookup',str(e))
    done()
pool=ThreadPoolExecutor(1)
ttk.Button(bar,text='PubChem',command=lookup).pack(side='left')
def derive():
    try:
        put('Calculation','Flash & saturation')
        p,(s,rows)=solve()
        put('q',s['estimated_q'])
        w=p['fluid']
        k=w.K(p['Temperature'],p['z'],p['z'])
        check(not w.cubic,'Cubic α requires equilibrium phase compositions')
        k=k/k[p['names'].index(p['Heavy'])]
        lines=[r.split() for r in p['Components'].splitlines() if r.strip()]
        for r,a in zip(lines,k):r[2]=str(a)
        put('Components','\n'.join(' '.join(r) for r in lines))
        display((p,(s,rows)))
    except Exception as e:messagebox.showerror('Flash',str(e))
ttk.Button(thermo,text='Estimate feed q and α at feed T',command=derive).grid(row=5,columnspan=2)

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
    for key in modes:
        preset("7–1 to 7–3")
        if key in ("McCabe–Thiele","Rayleigh batch","External balances"):pair()
        if key=="Fixed K flash":preset("2–2")
        put("Calculation",key)
        display(solve());root.update()
    for case in ("4–3","9–1","7.D1","3–1"):
        preset(case);display(solve());root.update()
    root.destroy()
else:root.mainloop()
