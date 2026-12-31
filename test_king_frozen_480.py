import unittest
from king_frozen_480 import training_rows, validate_prior

class FrozenComponentTests(unittest.TestCase):
    def test_original_matched_train_only(self):
        x={'close':1,'options':[1]};y={'close':1,'options':[2]};a={'close':2,'options':[3]};b={'close':2,'options':[]}
        rows=training_rows([('a','train',[x,y]),('b','train',[a,b]),('c','later',[x,y])])
        self.assertEqual(rows,[x])
    def test_prior_reproduction_required(self):
        validate_prior({'a':{'x':1}},{'a':{'x':1},'extra':False})
        with self.assertRaises(ValueError):validate_prior({'a':{'x':1}},{'a':{'x':2}})
        with self.assertRaises(ValueError):validate_prior({'a':{'x':1}},{})
