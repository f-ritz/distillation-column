"""Editable desktop inputs with the existing JSON/text serialization format."""
import math
import tkinter as tk
from tkinter import ttk, messagebox
from catalog import search

# Rounded molecular weights (g/mol) for quick offline entry. No inferred K or alpha.
COMMON = {
    'Acetone': 58.08, 'Benzene': 78.11, 'Cumene': 120.19,
    'Ethanol': 46.07, 'Ethyl acetate': 88.11, 'Ethylbenzene': 106.17,
    'Heptane': 100.20, 'Hexane': 86.18, 'Isopropanol': 60.10,
    'Methanol': 32.04, 'Octane': 114.23, 'Pentane': 72.15,
    'Toluene': 92.14, 'Water': 18.015, 'Xylene': 106.17,
}
# Common process chemicals in the short dropdown. Full catalog via Find.
if __import__('catalog').DB.exists():
    for cas in """74-82-8 74-84-0 74-98-6 106-97-8 75-28-5 78-78-4 463-82-1
        111-84-2 124-18-5 1120-21-4 112-40-3 629-50-5 629-59-4 629-62-9
        544-76-3 629-78-7 593-45-3 629-92-5 112-95-8 74-85-1 115-07-1 106-98-9
        115-11-7 106-99-0 109-67-1 592-41-6 110-82-7 287-92-3 108-87-2 95-47-6
        108-38-3 106-42-3 100-42-5 91-20-3 108-95-2 71-23-8 71-36-3 78-92-2
        75-65-0 78-83-1 71-41-0 107-21-1 57-55-6 56-81-5 64-19-7 64-18-6
        79-09-4 78-93-3 108-10-1 60-29-7 1634-04-4 109-99-9 75-05-8
        79-20-9 123-86-4 75-09-2 67-66-3 56-23-5 107-06-2 108-90-7
        124-38-9 7727-37-9 7782-44-7 1333-74-0 7664-41-7 630-08-0 7440-37-1""".split():
        match=search(cas,1)
        if match and match[0]['cas']==cas:
            label=match[0]['name']
            COMMON.setdefault(label[:1].upper()+label[1:],match[0]['mw'])
COMMON_BY_KEY = {k.replace(' ', '_').casefold(): (k, v) for k, v in COMMON.items()}


def chemical_key(name):
    return '_'.join(str(name).strip().split())


def decode_rows(text, width):
    result = []
    for line in str(text).splitlines():
        values = line.split()
        if not values:
            continue
        if len(values) != width:
            raise ValueError(f'Each row needs {width} fields. Check "{line}".')
        result.append(['' if v == '?' or v.startswith('EDIT_') else v for v in values])
    return result


def encode_rows(rows):
    return '\n'.join(' '.join([chemical_key(row[0]) or '?', *(str(v).strip() or '?' for v in row[1:])])
                     for row in rows if any(str(v).strip() for v in row))


def normalize_values(values):
    try:
        numbers = [float(v) for v in values]
    except (ValueError, TypeError) as exc:
        raise ValueError('Enter a positive number in every component row.') from exc
    if not numbers or any(not math.isfinite(n) or n <= 0 for n in numbers):
        raise ValueError('Enter a positive finite number in every component row.')
    try:
        total = math.fsum(numbers)
    except OverflowError as exc:
        raise ValueError('Check the total.') from exc
    if not math.isfinite(total) or total <= 0:
        raise ValueError('Check the total.')
    return total, [n / total for n in numbers]


def parse_feed(text, require_alpha=True):
    rows = decode_rows(text, 4)
    names, rows = [r[0] for r in rows], [r[1:] for r in rows]
    if len(names) < 2:
        raise ValueError('Add at least two feed components.')
    if not all(names) or len(set(s.casefold() for s in names)) != len(names):
        raise ValueError('Give each component a unique chemical name.')
    data = []
    for name, row in zip(names, rows):
        for i, (label, value) in enumerate(zip(('fraction', 'relative volatility', 'molecular weight'), row)):
            if i == 1 and not require_alpha and not value:
                row[i] = '1'  # Unused by the selected calculation.
                continue
            try:
                number = float(value)
                if math.isfinite(number) and number > 0:
                    continue
            except (TypeError, ValueError):
                pass
            raise ValueError(f'{name}: enter a positive finite {label}.')
        data.append([float(v) for v in row])
    try:
        total = math.fsum(r[0] for r in data)
    except OverflowError as exc:
        raise ValueError('Check the fraction total.') from exc
    if abs(total - 1) > 1e-6:
        raise ValueError(f'Feed fractions total {total:.8g}. Enter fractions totaling 1 or click Normalize.')
    return names, data


class Rows(ttk.Frame):
    """Scrollable grid of individually editable fields, saved in legacy row format."""
    def __init__(self, parent, headings, widths, *, choices=(), height=160, on_change=None):
        super().__init__(parent)
        self.widths, self.choices = widths, tuple(choices)
        self.rows, self.on_change, self.busy = [], on_change, False
        self.canvas = tk.Canvas(self, height=height, highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky='nsew')
        self.body = ttk.Frame(self.canvas, padding=3)
        self.window = self.canvas.create_window(0, 0, anchor='nw', window=self.body)
        sy = ttk.Scrollbar(self, orient='vertical', command=self.canvas.yview)
        sx = ttk.Scrollbar(self, orient='horizontal', command=self.canvas.xview)
        sy.grid(row=0, column=1, sticky='ns'); sx.grid(row=1, column=0, sticky='ew')
        self.canvas.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.body.bind('<Configure>', self._resize)
        self.canvas.bind('<Configure>', self._resize)
        self.columnconfigure(0, weight=1)
        for i, heading in enumerate(headings):
            ttk.Label(self.body, text=heading).grid(row=0, column=i, padx=5, pady=(3, 6), sticky='w')
        self.body.columnconfigure(0, weight=1)
        self.actions = ttk.Frame(self)
        self.actions.grid(row=2, column=0, sticky='ew', pady=5)
        ttk.Button(self.actions, text='+ Add row', command=self.add_blank).pack(side='left', padx=(0, 6))

    def _resize(self, event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox('all'))
        width = max(self.canvas.winfo_width(), self.body.winfo_reqwidth())
        if int(float(self.canvas.itemcget(self.window, 'width'))) != width:
            self.canvas.itemconfigure(self.window, width=width)
    
    def _changed(self, *args):
        if not self.busy and self.on_change:
            self.on_change()

    def _row(self, values):
        assert len(values) == len(self.widths)
        row = {'vars': [tk.StringVar(value=v) for v in values], 'widgets': [],
               'previous': chemical_key(values[0])}
        for i, var in enumerate(row['vars']):
            if i == 0:
                widget = ttk.Combobox(self.body, textvariable=var, width=self.widths[i], values=self.choices)
                widget.bind('<<ComboboxSelected>>', lambda e, row=row: self.name_selected(row))
                widget.bind('<FocusOut>', lambda e, row=row: self.name_selected(row))
            else:
                widget = ttk.Entry(self.body, textvariable=var, width=self.widths[i])
            row['widgets'].append(widget)
            var.trace_add('write', self._changed)
        row['remove'] = ttk.Button(self.body, text='Remove', width=8, command=lambda r=row: self.remove(r))
        self.rows.append(row)
        return row

    def name_selected(self, row):
        row['previous'] = chemical_key(row['vars'][0].get())

    def regrid(self):
        for i, row in enumerate(self.rows, 1):
            for j, widget in enumerate(row['widgets']):
                widget.grid(row=i, column=j, sticky='ew', padx=5, pady=3)
            row['remove'].grid(row=i, column=len(row['widgets']), padx=5, pady=3)
        self._changed()

    def add(self, values):
        row = self._row(values)
        self.regrid()
        self.update_idletasks()
        self.canvas.yview_moveto(1)
        return row

    def add_blank(self):
        row = self.add([''] * len(self.widths))
        row['widgets'][0].focus_set()

    def remove(self, row):
        for w in [*row['widgets'], row['remove']]:
            w.destroy()
        self.rows.remove(row)
        self.regrid()

    def values(self):
        return [[v.get().strip() for v in row['vars']] for row in self.rows]

    def get(self):
        return encode_rows(self.values())

    def set(self, text):
        values = decode_rows(text, len(self.widths))
        self.busy = True
        try:
            for row in self.rows:
                for w in [*row['widgets'], row['remove']]:
                    w.destroy()
            self.rows.clear()
            for fields in values:
                self._row(fields)
        finally:
            self.busy = False
        self.regrid()
        self.canvas.yview_moveto(0)

    def set_choices(self, values):
        self.choices = tuple(values)
        for row in self.rows:
            row['widgets'][0].configure(values=self.choices)


class ComponentTable(Rows):
    def __init__(self, parent, on_change):
        super().__init__(parent, ('Chemical', 'Feed fraction', 'Relative volatility α', 'MW (g/mol)'),
                         (25, 15, 20, 16), choices=sorted(COMMON), height=140)
        self.external_change = on_change
        self.on_change = self.refresh
        ttk.Button(self.actions, text='Normalize fractions', command=self.normalize).pack(side='left', padx=6)
        ttk.Button(self.actions, text='Clear feed', command=self.clear_feed).pack(side='left', padx=6)
        self.total = ttk.Label(self.actions, text='Total fraction: —')
        self.total.pack(side='right', padx=5)

    def _row(self, values):
        row=super()._row(values)
        action=ttk.Button(self.body,text='Find…',width=7,command=lambda: self.lookup(row))
        row['widgets'].append(action)
        return row

    def choose(self,row,record):
        if row not in self.rows:raise ValueError('Select a current feed row.')
        name=record['name']
        known=COMMON_BY_KEY.get(chemical_key(name).casefold())
        if known:name=known[0]
        if any(r is not row and chemical_key(r['vars'][0].get()).casefold()==chemical_key(name).casefold() for r in self.rows):
            raise ValueError('That chemical is already in the feed.')
        if row['previous']!=chemical_key(name):row['vars'][2].set('')
        row['previous']=chemical_key(name)
        row['vars'][0].set(name)
        row['vars'][3].set(str(record['mw']))
        row['widgets'][1].focus_set()

    def clear_feed(self):
        if messagebox.askyesno('Clear feed', 'Replace the current component rows with two empty rows?', parent=self.winfo_toplevel()):
            self.set('?' + ' ?'*3 + '\n' + '?' + ' ?'*3)

    def name_selected(self, row):
        name = chemical_key(row['vars'][0].get())
        if name == row['previous']:
            return
        known = COMMON_BY_KEY.get(name.casefold())
        row['previous'] = chemical_key(known[0]) if known else name
        if known:
            row['vars'][0].set(known[0])
        row['vars'][2].set('')
        row['vars'][3].set(str(known[1]) if known else '')
        self.refresh()

    def names(self):
        return tuple(dict.fromkeys(chemical_key(v[0]) for v in self.values() if v[0]))

    def refresh(self):
        try:
            total = math.fsum(float(r[1]) for r in self.values())
            valid = math.isfinite(total) and abs(total-1)<1e-6
            self.total.configure(text=f'Total fraction: {total:.8g}' + ('  ✓' if valid else '  (target 1)'))
        except (ValueError, OverflowError):
            self.total.configure(text='Total fraction: incomplete')
        self.external_change()

    def normalize(self):
        try:
            _, fractions = normalize_values([r[1] for r in self.values()])
            for row, value in zip(self.rows, fractions):
                row['vars'][1].set(f'{value:.12g}')
        except ValueError as exc:
            messagebox.showerror('Normalize fractions', str(exc), parent=self.winfo_toplevel())

    def add_chemical(self, name, molecular_weight):
        fields = [str(name), '', '', str(molecular_weight)]
        key = chemical_key(name).casefold()
        if key in (n.casefold() for n in self.names()):
            raise ValueError('That chemical is already in the feed.')
        for row in self.rows:
            if not any(v.get().strip() for v in row['vars']):
                row['previous'] = chemical_key(name)
                for var, value in zip(row['vars'], fields):
                    var.set(value)
                row['widgets'][1].focus_set()
                return
        row = self.add(fields)
        row['widgets'][1].focus_set()
