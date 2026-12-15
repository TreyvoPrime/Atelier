import unittest
from forge.environment_landmarks import reserve_landmarks
from forge.urban_grammar import rect

class LandmarkTests(unittest.TestCase):
    def test_reservation(self):
        s={'landmarks':[{'id':'hall','archetype':'government','center':[20,20],'width':12,'depth':10}]}
        self.assertEqual(len(reserve_landmarks(s,[],[])),1)
        with self.assertRaises(ValueError): reserve_landmarks(s,[rect((20,20),0,4,4)],[])
    def test_duplicate(self):
        row={'id':'hall','archetype':'government','center':[20,20],'width':12,'depth':10}
        with self.assertRaises(ValueError): reserve_landmarks({'landmarks':[row,row]},[],[])
