"""Generate the offline identity index from the chemicals distribution."""
from importlib.metadata import distribution
import math
from pathlib import Path
import sqlite3
from catalog import key, DB

def build():
    dist = distribution('chemicals')
    base = Path(dist.locate_file('chemicals/Identifiers'))
    license_path = next(dist.locate_file(f) for f in dist.files if f.name == 'LICENSE.txt')
    temp = DB.with_suffix('.tmp')
    temp.unlink(missing_ok=True)
    conn = sqlite3.connect(temp)
    conn.executescript('''
        CREATE TABLE compounds(id INTEGER PRIMARY KEY, cas TEXT UNIQUE, name TEXT, formula TEXT, mw REAL);
        CREATE TABLE aliases(term TEXT, id INTEGER, rank INTEGER);
        CREATE TABLE attribution(source TEXT, license TEXT);
    ''')
    conn.execute('INSERT INTO attribution VALUES (?,?)', ('chemicals '+dist.version+' by Caleb Bell and contributors, https://github.com/CalebBell/chemicals. Adapted identifier tables.',license_path.read_text(encoding='utf8')))
    for suffix in ['example user db','pubchem small','pubchem large','Inorganic db']:
        path=base/((suffix if suffix=='Inorganic db' else 'chemical identifiers '+suffix)+'.tsv')
        with path.open(encoding='utf8') as stream:
            for line in stream:
                r=line.rstrip('\r\n').split('\t')
                if len(r)<9:continue
                cas,formula=r[1:3]
                name=(r[8] or r[7]).strip()
                try:mw=float(r[3])
                except ValueError:continue
                if not (cas and name and formula and math.isfinite(mw) and mw>0):continue
                c=conn.execute('INSERT OR IGNORE INTO compounds(cas,name,formula,mw) VALUES (?,?,?,?)',(cas,name,formula,mw))
                if not c.rowcount:continue
                terms={}
                for i,value in enumerate([cas,name,formula,*r[7:]]):
                    if value.strip():terms.setdefault(key(value),min(i,3))
                conn.executemany('INSERT INTO aliases VALUES (?,?,?)',((term,c.lastrowid,rank) for term,rank in terms.items()))
    conn.execute('CREATE INDEX lookup ON aliases(term,id,rank)')
    count=conn.execute('SELECT count(*) FROM compounds').fetchone()[0]
    print(count,'unique CAS records')
    assert count>70000
    conn.commit()
    conn.close()
    temp.replace(DB)

if __name__=='__main__':build()
