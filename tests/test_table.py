import unittest
from binary import worked, binary, batch, xy

class Tables(unittest.TestCase):
    def test_graphical(self):
        result,_=binary(dict(worked('4–3'),z=[.2,.8],Flow=100))
        self.assertAlmostEqual(result['stages'],13,delta=1)
        self.assertAlmostEqual(result['feed_stage'],11,delta=1)
    def test_batch(self):
        result,_=batch(dict(worked('9–1'),z=[.8,.2]))
        self.assertAlmostEqual(result['still_x'],.65,delta=.003)
        self.assertAlmostEqual(result['average_distillate_x'],.890,delta=.002)
    def test_reversed(self):
        with self.assertRaises(ValueError):
            xy(dict(worked('4–3'),z=[.2,.8],XY='0 0\n.3 .6\n.6 .5\n1 1'))
