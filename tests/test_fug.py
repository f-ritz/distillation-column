import unittest
from core.fug import *
class Book(unittest.TestCase):
    def test_ch7(self):
        c=FUGKDistillation('BTC',dict(B=.4,T=.3,C=.3),dict(B=2.25,T=1,C=.21),q=0,lk='T')
        s=c.calculate(.95,.95,2/.636)
        for val,target in zip([s.N_min,s.R_min,s.N_actual,s.component_recoveries['B']],[3.77,.636,5.65,.998]):
            self.assertAlmostEqual(val,target,delta=.015)
    def test_d1(self):
        D=.386/.978
        s=FUGKDistillation('AB',dict(A=.4,B=.6),dict(A=2.4,B=1)).calculate(D*.992/.4,(1-D)*.986/.6,1.1)
        self.assertAlmostEqual(s.N_actual,24.6,delta=.08)
    def test_middle(self):
        c=FUGKDistillation('ABC',dict(A=.3,B=.4,C=.3),dict(A=4,B=2,C=1))
        self.assertAlmostEqual(c.calculate(.95,.95).component_recoveries['B'],.5)
        with self.assertRaises(ValueError):c.calculate(max_stages=2)
