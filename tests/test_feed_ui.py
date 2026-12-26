import unittest
from feed_ui import decode_rows, encode_rows, normalize_values, parse_feed

class FeedFields(unittest.TestCase):
    def test_old_saved_design_roundtrip(self):
        rows='Benzene 0.4 2.25 78.11\nToluene 0.6 1 92.14'
        self.assertEqual(encode_rows(decode_rows(rows,4)),rows)
        self.assertEqual(parse_feed(rows)[0],['Benzene','Toluene'])

    def test_incomplete_rows_roundtrip(self):
        rows=[['Ethyl acetate','.5','','88.11'],['Water','.5','','18.015']]
        self.assertEqual(decode_rows(encode_rows(rows),4)[0],['Ethyl_acetate','.5','','88.11'])
        with self.assertRaisesRegex(ValueError,'Ethyl_acetate.*relative volatility'):
            parse_feed(encode_rows(rows))
        self.assertEqual(len(parse_feed(encode_rows(rows),require_alpha=False)[0]),2)

    def test_normalize_percent_or_flows(self):
        total,fractions=normalize_values(['40','30','30'])
        self.assertEqual(total,100)
        self.assertEqual(fractions,[.4,.3,.3])
        self.assertEqual(normalize_values(['2','6']),(8,[.25,.75]))

    def test_invalid_inputs(self):
        for text in ('A .5 2 10\na .5 1 12','A .4 2 10\nB .5 1 12',
                     'A .5 nan 10\nB .5 1 12','A .5 2 inf\nB .5 1 12'):
            with self.subTest(text=text),self.assertRaises(ValueError):
                parse_feed(text)
        for values in ([],['1','0'],['1','NaN'],['','2'],['1','-1']):
            with self.subTest(values=values),self.assertRaises(ValueError):
                normalize_values(values)
