import unittest
from continuity import validate
class CanonTests(unittest.TestCase):
 def test_magic_early(self): self.assertTrue(validate(4,[{'events':['kaeryn_conscious_magic']}]))
 def test_poison_order(self): self.assertFalse(validate(12,[{'events':['rhaiven_poisoned']},{'events':['kaeryn_conscious_magic']}]))
 def test_death(self): self.assertTrue(validate(4,[{'actors':[{'id':'VOC-003','mode':'present'}]}]))
 def test_romance(self): self.assertTrue(validate(11,[{'events':['romantic_confession']}]))
 def test_love(self): self.assertFalse(validate(10,[{'events':['mutual_love']}]))
 def test_entry(self): self.assertTrue(validate(2,[{'actors':[{'id':'ALLY-04'}]}]))
if __name__=='__main__': unittest.main()
