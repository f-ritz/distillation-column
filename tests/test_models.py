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
