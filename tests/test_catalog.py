import unittest
from catalog import search
from feed_ui import COMMON

class Catalog(unittest.TestCase):
    def test_identity(self):
        for query,cas in [('ethyl alcohol','64-17-5'),('110-54-3','110-54-3'),('C6H6','71-43-2'),('WATER','7732-18-5'),('n-hexane','110-54-3')]:
            self.assertEqual(search(query)[0]['cas'],cas)
    def test_isomers(self):
        self.assertTrue({'106-97-8','75-28-5'} <= {r['cas'] for r in search('C4H10')})
    def test_dropdown(self):
        self.assertGreaterEqual(len(COMMON),80)
        self.assertAlmostEqual(COMMON['Propane'],44.096,places=2)
    def test_miss(self):
        self.assertEqual(search('zzzznotachemical'),[])
