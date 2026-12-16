import unittest
from dataclasses import replace
from genesis import Genome, Event, History, generate, recipe, revise, protected, digest, critique

class GenesisTests(unittest.TestCase):
    def setUp(self):
        self.g = Genome("merchant", "radawn", 24, 6, 9, 1, "stone", "gable", "roof", 35, 40)

    def test_determinism(self):
        self.assertEqual(generate("a", "radawn", 44, 80), generate("a", "radawn", 44, 80))

    def test_culture(self):
        self.assertEqual(generate("a", "radawn", 44, 90).style, "imperial")
        self.assertEqual(generate("a", "lakstin", 44, 90).style, "timber")

    def test_variation(self):
        gs = [generate(str(i), "radawn", i, 70) for i in range(30)]
        self.assertGreater(len({(g.width, g.roof, g.color, g.ornament) for g in gs}), 10)

    def test_history_replay(self):
        h = History(self.g).append(Event(45, "extend", 2)).append(Event(90, "reroof", "hip"))
        self.assertEqual(h.at(0), self.g)
        self.assertEqual(h.at(44).levels, 1)
        self.assertEqual(h.at(45).levels, 2)
        self.assertEqual(h.at(89).roof, "gable")
        self.assertEqual(h.at(90).roof, "hip")
        self.assertEqual(h.at(240).identity, self.g.identity)

    def test_append_does_not_change_past(self):
        h = History(self.g).append(Event(20, "repaint", "blue"))
        later = h.append(Event(30, "repair", None))
        self.assertEqual(h.document(25), later.document(25))
        self.assertNotEqual(h.document(35)["fingerprint"], later.document(35)["fingerprint"])
        self.assertEqual(later.document(35)["years_since_repair"], 5)

    def test_bad_order(self):
        with self.assertRaises(ValueError):
            History(self.g).append(Event(30, "repair", None)).append(Event(20, "repair", None))

    def test_stair_constraints(self):
        with self.assertRaises(ValueError):
            History(replace(self.g, depth=3)).append(Event(45, "extend", 2))

    def test_invalid_event(self):
        with self.assertRaises(ValueError):
            History(self.g).append(Event(12, "reroof", "invalid"))
        with self.assertRaises(ValueError):
            History(self.g).append(Event(12, "repair", "invalid"))

    def test_recipe_dimensions_and_door(self):
        for seed in range(200):
            g = generate(str(seed), "radawn" if seed % 2 else "lakstin", seed, seed % 101)
            r = recipe(g)
            self.assertEqual(len(r["front"]), g.levels)
            self.assertTrue(all(len(row) == g.width // 3 for row in r["front"]))
            self.assertEqual(r["front"][0].count("door"), 1)
            self.assertEqual(r["stair"], g.levels == 2)
            self.assertEqual(len(r["styles"]), g.levels)

    def test_cortex_protects_layout(self):
        for seed in range(100):
            g = generate(str(seed), "radawn", seed, seed % 101)
            best, report = revise(g)
            self.assertEqual(protected(g), protected(best))
            self.assertGreaterEqual(critique(best), critique(g))
            self.assertEqual(report["protected"], digest(protected(g)))

    def test_cortex_budget(self):
        best, report = revise(self.g, budget=1)
        self.assertEqual(best, self.g)
        self.assertEqual(report["evaluated"], 1)
        with self.assertRaises(ValueError):
            revise(self.g, 0)

    def test_narrative_traits(self):
        h = History(self.g).append(Event(40, "patronage", 90))
        self.assertEqual(h.at(40).ornament, 100)
        self.assertEqual(h.at(39).wealth, 40)

if __name__ == "__main__":
    unittest.main()
