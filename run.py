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
from feed_ui import Rows, ComponentTable, chemical_key, normalize_values, parse_feed

def shortcut(p):
    names,z,a,mw=feed(p)
    check(p['Light'] in names and p['Heavy'] in names and p['Light']!=p['Heavy'],'Choose distinct light and heavy keys from the feed list.')
    c=FUGKDistillation(names,dict(zip(names,z)),dict(zip(names,a)),p['Flow'],p['q'],p['Pressure'],p['Light'],p['Heavy'])
    s=c.calculate(p['LK recovery'],p['HK recovery'],p['R multiple'])
    D=sum(v[0] for v in s.component_splits.values())
    return dict(min_stages=s.N_min,min_reflux=s.R_min,reflux=s.R_actual,stages=s.N_actual,Kirkbride=s.feed_stage_actual,Fenske_location=s.feed_stage_min*s.N_actual/s.N_min,distillate=D,bottoms=p['Flow']-D,notes=' '.join(s.warnings)),[['Component','D kmol/h','B kmol/h','xD','xB']]+[[k,*s.component_splits[k],s.distillate_composition[k],s.bottoms_composition[k]] for k in names]

def feed(p):
    require_alpha=p['Calculation']=='Shortcut' or (p['Calculation'] in ('McCabe–Thiele','Rayleigh batch') and p['Curve']=='Constant α')
    names, data = parse_feed(p['Components'],require_alpha=require_alpha)
    z,a,mw=np.array(data,float).T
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
    if isinstance(w,Rows):w.set(v)
    elif isinstance(w,tk.Text):w.delete('1.0','end');w.insert('1.0',v)
    elif isinstance(w,ttk.Combobox):w.set(v)
    else:w.delete(0,'end');w.insert(0,v)
def read():
    return {k:w.get('1.0','end-1c') if isinstance(w,tk.Text) else w.get() for k,(w,v) in vars.items()}
def solve():
    p=read()
    for k,(w,v) in vars.items():
        if isinstance(v,(float,int)):
            p[k]=float(p[k]);check(np.isfinite(p[k]),k+' must be finite')
    check(min(p['Flow'],p['Pressure'])>0,'Positive flow and pressure required')
    p["names"],p["z"],p["alpha"],p["mw"]=feed(p)
    if p['Flow basis']=='kg/h':p['Flow']/=p['z']@p['mw']
    if p['Calculation']=='Reflux economics':check(p['Light'] in p['names'],'Choose a light key from the feed list.')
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
                data=json.loads(Path(path).read_text(encoding='utf8'))
                for k in vars:
                    if k in data:put(k,data[k])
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
ttk.Label(setup,text='Feed components',font=('Segoe UI',12,'bold')).pack(anchor='w')
ttk.Label(setup,text='Choose a chemical or type a custom name. Enter a fraction and MW. Enter α for shortcut or constant-α calculations.').pack(anchor='w',pady=(1,5))
def refresh_keys():
    names=feed_table.names()
    for key in ('Light','Heavy'):
        if key in vars:
            widget,_=vars[key]
            widget.configure(values=names)
            if widget.get() not in names:widget.set('')
feed_table=ComponentTable(setup, refresh_keys)
feed_table.pack(fill='x')
feed_defaults='Benzene 0.4 2.25 78.11\nToluene 0.3 1 92.14\nCumene 0.3 0.21 120.19'
vars['Components']=feed_table,feed_defaults
feed_table.set(feed_defaults)
conditions=ttk.Frame(setup);conditions.pack(fill='x',pady=(8,0))
stream=ttk.LabelFrame(conditions,text='Feed conditions',padding=5)
keys=ttk.LabelFrame(conditions,text='Separation specifications',padding=5)
stream.pack(side='left',fill='both',expand=True,padx=(0,8))
keys.pack(side='left',fill='both',expand=True)
for k,v,label in [('Fractions',('Mole','Mass'),'Fraction basis'),('Flow',100,'Total feed flow'),('Flow basis',('kmol/h','kg/h'),'Flow units'),('Pressure',1.01325,'Pressure (bar abs)'),('q',0,'Feed q (1 liquid, 0 vapor)')]:
    field(stream,k,v,label)
for k,default in [('Light','Toluene'),('Heavy','Cumene')]:
    widget=field(keys,k,feed_table.names(),k+' key')
    vars[k]=widget,default
    widget.set(default)
for k,v,label in [('LK recovery',.95,'Light key recovery in D'),('HK recovery',.95,'Heavy key recovery in B'),('R multiple',2/.636,'Operating R / minimum R')]:
    field(keys,k,v,label)
def enter_component_flows():
    names=feed_table.names()
    if len(names)<2 or len(names)!=len(feed_table.rows) or len(set(n.casefold() for n in names))!=len(names):
        messagebox.showerror('Component flows','Give each component a unique name first.',parent=root)
        return
    dialog=tk.Toplevel(root);dialog.title('Enter individual feed flows');dialog.transient(root)
    panel=ttk.Frame(dialog,padding=15);panel.pack(fill='both',expand=True)
    ttk.Label(panel,text='Flow units').grid(row=0,column=0,sticky='w')
    unit=ttk.Combobox(panel,values=('kmol/h','kg/h'),state='readonly',width=15)
    unit.set(vars['Flow basis'][0].get());unit.grid(row=0,column=1,pady=5)
    fields=[]
    existing=None
    try:
        cfg=read()
        _,z,_,mw=feed(dict(cfg, Calculation='Flash & saturation'))
        shares=z if cfg['Flow basis']=='kmol/h' else z*mw/(z@mw)
        if float(cfg['Flow'])>0:existing=float(cfg['Flow'])*shares
    except (ValueError, TypeError):
        pass
    for i,name in enumerate(names,1):
        ttk.Label(panel,text=name.replace('_',' ')).grid(row=i,column=0,sticky='w',padx=5,pady=3)
        entry=ttk.Entry(panel,width=18);entry.grid(row=i,column=1,pady=3);fields.append(entry)
        if existing is not None:entry.insert(0,f'{existing[i-1]:.10g}')
    def apply():
        try:
            total,fractions=normalize_values([e.get() for e in fields])
            if feed_table.names()!=names:raise ValueError('The feed changed. Reopen this dialog.')
            for row,frac in zip(feed_table.rows,fractions):row['vars'][1].set(f'{frac:.12g}')
            put('Flow',f'{total:.12g}');put('Flow basis',unit.get())
            put('Fractions','Mole' if unit.get()=='kmol/h' else 'Mass')
            dialog.destroy()
        except ValueError as exc:messagebox.showerror('Component flows',str(exc),parent=dialog)
    ttk.Label(panel,text='Units apply to the entered numbers.').grid(row=len(names)+1,columnspan=2,pady=3)
    ttk.Button(panel,text='Apply flows',command=apply).grid(row=len(names)+2,columnspan=2,pady=8)
    dialog.grab_set();fields[0].focus_set();fields[0].selection_range(0,'end')
    return dialog,unit,fields,apply
ttk.Button(feed_table.actions,text='Enter component flows',command=enter_component_flows).pack(side='left',padx=6)
modes={'Shortcut':shortcut}
report=[]
from vle import *
thermo=page('Properties')
property_controls=ttk.Frame(thermo);property_controls.pack(anchor='w')
field(property_controls,'Model',models)
field(property_controls,'Temperature',375,'Feed temperature (K)')
field(property_controls,'Interactions','','Binary interactions')
ttk.Label(thermo,text='Pure-component properties',font=('Segoe UI',12,'bold')).pack(anchor='w',pady=(12,4))
property_table=Rows(thermo,('Chemical','Antoine A','Antoine B','Antoine C','Cp (J/mol/K)','ΔHv (J/mol)','Tc (K)','Pc (bar)','ω'),
                    (18,10,10,10,12,12,10,10,8),choices=feed_table.names(),height=175)
property_table.pack(fill='x')
vars['Properties']=property_table,defaults
property_table.set(defaults)
def match_properties():
    old={chemical_key(row[0]):row for row in property_table.values() if row[0]}
    built_in={r[0]:r for r in (line.split() for line in defaults.splitlines())}
    names=feed_table.names()
    property_table.set_choices(names)
    # Preserve entered values. Add blank fields when no sample data exist.
    rows=[old.get(n,built_in.get(n,[n]+['']*8)) for n in names]
    from feed_ui import encode_rows
    property_table.set(encode_rows(rows))
ttk.Button(property_table.actions,text='Match feed components',command=match_properties).pack(side='left',padx=6)
ttk.Label(thermo,text='Antoine uses mmHg / °C. Wilson Λ12 Λ21  |  NRTL τ12 τ21 α  |  UNIQUAC τ12 τ21 r1 r2 q1 q2\nUse space-separated interaction values. Illustrative property data require independent verification.').pack(anchor='w',pady=8)
def property_choices(event):
    if book.select()==str(thermo):property_table.set_choices(feed_table.names())
book.bind('<<NotebookTabChanged>>',property_choices)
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
pool=ThreadPoolExecutor(1)
from catalog import search as local_search

def lookup(target=None):
    dialog=tk.Toplevel(root)
    dialog.title('Choose a chemical')
    dialog.transient(root)
    panel=ttk.Frame(dialog,padding=15)
    panel.pack(fill='both',expand=True)
    ttk.Label(panel,text='Search offline by name, synonym, CAS number or molecular formula').pack(anchor='w')
    query=ttk.Entry(panel,width=56)
    query.pack(fill='x',pady=6)
    table=ttk.Frame(panel)
    table.pack(fill='both',expand=True)
    hits=ttk.Treeview(table,columns=('name','cas','formula','mw'),show='headings',selectmode='browse',height=13)
    for col,label,width in zip(hits['columns'],('Chemical','CAS','Formula','MW (g/mol)'),(335,115,130,100)):
        hits.heading(col,text=label)
        hits.column(col,width=width,stretch=col=='name')
    scroll=ttk.Scrollbar(table,command=hits.yview)
    hits.configure(yscrollcommand=scroll.set)
    scroll.pack(side='right',fill='y')
    hits.pack(fill='both',expand=True)
    detail=ttk.Label(panel,wraplength=665)
    detail.pack(anchor='w',pady=5)
    actions=ttk.Frame(panel)
    actions.pack(fill='x')
    options={}
    generation=0
    def render(matches,source):
        hits.delete(*hits.get_children())
        options.clear()
        for item in matches:
            key=hits.insert('','end',values=(item['name'],item.get('cas') or '—',item['formula'],item['mw']))
            options[key]=item
        detail.configure(text=f'{source} · {len(options)} shown. Check the CAS number before selecting.' if options else 'No results. Try a shorter name or another identifier.')
    def refresh(event=None):
        nonlocal generation
        generation+=1
        term=query.get().strip()
        render(local_search(term) if term else [],'Offline')
        if not term:detail.configure(text='Type to search. Only the PubChem button sends your query online.')
    def online():
        nonlocal generation
        from core.chemical_database import search_chemicals
        term=query.get().strip()
        if not term:return
        generation+=1
        stamp=generation
        render([], '')
        detail.configure(text='Searching PubChem…')
        job=pool.submit(search_chemicals,term,15)
        def done():
            if generation!=stamp:return
            if not job.done():return dialog.after(150,done)
            try:render(job.result(),'PubChem')
            except Exception as exc:detail.configure(text=str(exc))
        done()
    def select(event=None):
        if not hits.selection():return
        item=options[hits.selection()[0]]
        try:
            if target is not None:feed_table.choose(target,item)
            else:
                name=item['name']
                from feed_ui import COMMON_BY_KEY
                name=COMMON_BY_KEY.get(chemical_key(name).casefold(),(name,))[0]
                feed_table.add_chemical(name,item['mw'])
        except ValueError as exc:detail.configure(text=str(exc));return
        dialog.destroy()
        book.select(setup)
    def describe(event):
        if hits.selection():
            item=options[hits.selection()[0]]
            detail.configure(text=item['name']+'  ·  '+str(item.get('cas') or 'CAS unavailable'))
    hits.bind('<<TreeviewSelect>>',describe)
    hits.bind('<Double-Button-1>',select)
    hits.bind('<Return>',select)
    value=tk.StringVar()
    query.configure(textvariable=value)
    value.trace_add('write',lambda *args:refresh())
    query.variable=value
    ttk.Button(actions,text='Search PubChem online',command=online).pack(side='left')
    ttk.Button(actions,text='Replace chemical' if target else 'Add to feed',command=select).pack(side='right')
    value.set(target['vars'][0].get().replace('_',' ') if target else '')
    dialog.grab_set()
    query.focus_set()
    query.selection_range(0,'end')
    return value,hits,select
feed_table.lookup=lookup
ttk.Button(feed_table.actions,text='Find chemical…',command=lookup).pack(side='left',padx=6)
def derive():
    try:
        put('Calculation','Flash & saturation')
        p,(s,rows)=solve()
        w=p['fluid']
        k=w.K(p['Temperature'],p['z'],p['z'])
        check(not w.cubic,'Cubic α requires equilibrium phase compositions')
        check(p['Heavy'] in p['names'],'Choose a heavy key from the feed list.')
        k=k/k[p['names'].index(p['Heavy'])]
        put('q',s['estimated_q'])
        lines=[r.split() for r in p['Components'].splitlines() if r.strip()]
        for r,a in zip(lines,k):r[2]=str(a)
        put('Components','\n'.join(' '.join(r) for r in lines))
        display((p,(s,rows)))
    except Exception as e:messagebox.showerror('Flash',str(e))
ttk.Button(thermo,text='Estimate feed q and α at feed T',command=derive).pack(anchor='w')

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
    preset("7–1 to 7–3")
    original=read()
    feed_table.add_chemical('Ethyl acetate',88.11)
    assert 'Ethyl_acetate' in feed_table.names() and 'Ethyl_acetate' in vars['Light'][0]['values']
    assert feed_table.rows[-1]['vars'][3].get()=='88.11'
    feed_table.remove(feed_table.rows[-1])
    assert read()['Components']==original['Components']
    new_row=feed_table.add(['','','',''])
    new_row['widgets'][0].set('Water')
    feed_table.name_selected(new_row)
    assert new_row['vars'][3].get()=='18.015' and not new_row['vars'][2].get()
    match_properties()
    assert property_table.values()[-1]==['Water']+['']*8
    feed_table.remove(new_row)
    match_properties()
    assert property_table.get()==original['Properties']
    book.select(setup)
    dialog,unit,entries,apply=enter_component_flows()
    unit.set('kmol/h')
    for entry,value in zip(entries,(20,15,15)):
        entry.delete(0,'end');entry.insert(0,str(value))
    apply()
    assert read()['Flow']=='50' and read()['Fractions']=='Mole'
    assert [float(r[1]) for r in feed_table.values()]==[.4,.3,.3]
    put('Flow',100)
    for row,value in zip(feed_table.rows,(40,30,30)):row['vars'][1].set(value)
    feed_table.normalize()
    assert abs(sum(float(r[1]) for r in feed_table.values())-1)<1e-10
    display(solve())
    for k in vars:put(k,original[k])
    assert read()==original
    match_properties()
    assert property_table.get()==original['Properties']
    preset('7–1 to 7–3')
    book.select(setup)
    row=feed_table.rows[0]
    term,hits,choose=lookup(row)
    term.set('110-54-3')
    hits.selection_set(hits.get_children()[0])
    choose()
    assert row['vars'][0].get()=='Hexane' and abs(float(row['vars'][3].get())-86.17536)<.001
    assert row['vars'][1].get()=='0.4' and row['vars'][2].get()==''
    row['vars'][2].set('2.25')
    display(solve())
    root.destroy()
else:root.mainloop()
