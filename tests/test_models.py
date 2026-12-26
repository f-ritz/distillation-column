from vle import *
import unittest
def sample():
    p=dict(Model='Raoult',Properties=defaults,Pressure=1.01325,Temperature=370,names=['Benzene','Toluene'],z=np.array([.5,.5]),Flow=100)
    p['fluid']=Fluid(p,p['names'])
    return p
class Cases(unittest.TestCase):
    def test_flash(self):
        p=sample()
        f=p['fluid'];z=p['z']
        b,d=f.point(z),f.point(z,True)
        v,x,y=f.flash((b+d)/2,z)
        self.assertTrue(0<v<1)
        np.testing.assert_allclose(x*(1-v)+y*v,z)
    def test_models(self):
        p=sample()
        for m,arg in zip(models[1:4],['1 1','0 0 .3','1 1 1 1 1 1']):
            p.update(Model=m,Interactions=arg)
            np.testing.assert_allclose(Fluid(p,p['names']).gamma(p['z']),1)
        for m in EOS_NAMES:
            p.update(Model=m)
            f=Fluid(p,p['names'])
            self.assertTrue(f.point(p['z'])<f.point(p['z'],True))
    def test_binary(self):
        from binary import binary
        p=sample()
        p.update(alpha=[2.5,1],Curve='Constant α',Reflux=3,q=1,**{'Top x':.95,'Bottom x':.05})
        s,_=binary(p)
        self.assertAlmostEqual(s['distillate'],50)
        self.assertAlmostEqual(s['feed_pinch_R'],1.1)
    def test_mesh(self):
        from mesh import mesh
        p=sample()
        p.update(Stages=8,Reflux=3,q=1,**{'D fraction':.5,'Feed stage':4})
        s,_=mesh(p)
        self.assertLess(abs(s['energy_error_kW']),1e-5)
        self.assertGreater(s['xD Benzene'],.8)
    def test_sizing(self):
        from sizing import size
        p=sample()
        p.update(Stages=8,Reflux=3,q=1,Internals='Trays',Capacity=.09,Spacing=.6,Efficiency=.7,HETP=.5,Gradient=.6,Allowance=3,mw=np.array([78,92]),**{'D fraction':.5,'Feed stage':4,'Liquid density':800,'Active fraction':.8,'Flood fraction':.75})
        s,_=size(p)
        self.assertEqual(s['physical_trays'],10)
        p['Internals']='Packing'
        self.assertEqual(size(p)[0]['active_height_m'],3.5)
        from sizing import economics
        p.update(Light='Benzene',Hours=8000,**{'Low R':2,'High R':4,'Heat price':25,'Cooling price':3,'Shell cost':2000,'Annual factor':.2,'Steam latent':2100,'Water rise':10,'Top x':.7})
        s,rows=economics(p)
        self.assertEqual(s['annual_cost'],min(r[7] for r in rows if r[-1]=='OK'))
    def test_extra(self):
        from mesh import mesh
        p=sample()
        p.update(Stages=8,Reflux=3,q=1,Condenser='Partial',**{'D fraction':.5,'Feed stage':4,'Extra feeds':'5 10 370 1','Liquid draws':'6 5'})
        s,_=mesh(p)
        self.assertEqual(s['B_kmol_h'],50)
        self.assertLess(abs(s['energy_error_kW']),.0001)
    def test_batch(self):
        from binary import batch
        p=sample()
        p.update(Remaining=.5,Curve='Constant α',alpha=[2,1])
        x=batch(p)[0]['still_x']
        self.assertAlmostEqual(np.log(.5/x)+2*np.log((1-x)/.5),np.log(2),4)
    def test_recycle(self):
        from train import train
        p=sample()
        p.update(Reflux=3,q=1,Sequence='Column D 8 4 3 0.5\nColumn B 6 3 2 0.5',Recycle=.15,**{'Extra feeds':'','Liquid draws':''})
        self.assertLess(train(p)[0]['component_error'],1e-6)
    def test_flash22(self):
        s,_=fixed_flash(dict(names=list('ABCD'),z=np.array([.3,.1,.15,.45]),Flow=1000,**{'K values':'7 2.4 .8 .3'}))
        self.assertAlmostEqual(s['vapor_fraction'],.51,delta=.002)
    def test_external31(self):
        p=sample()
        p.update(Flow=10000,mw=np.ones(2),z=np.array([.3,.7]),Reflux=3,Enthalpies='125.52 251.04 376.56 1380.72',**{'Balance basis':'Mass','Top x':.8,'Bottom x':.05})
        s,_=external(p)
        self.assertAlmostEqual(s['distillate'],3333,delta=.4)
        self.assertAlmostEqual(s['reboiler_kW']*3600/4.184,4099650,delta=400)
