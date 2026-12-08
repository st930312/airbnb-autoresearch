import unittest

from core.formal_search import key, propose, hypervolume, shortlist


class FormalSearchTests(unittest.TestCase):
    def setUp(self):
        self.points = {
            key("B1", ()): (88, 176),
            key("B1", ("numeric_bedrooms",)): (83, 174),
            key("B2", ()): (58, 180),
            key("B2", ("rating_confidence",)): (57, 179),
        }

    def test_round_balances_branches_and_deduplicates(self):
        seen = set(self.points)
        moves = propose(self.points, seen, 1, False)
        candidates = [candidate for candidate, _, _ in moves]
        self.assertEqual(len(set(candidates)), 20)
        self.assertEqual(len([member for member in candidates if member[0] == "B1"]), 10)
        self.assertFalse(set(candidates) & self.points.keys())
        self.assertEqual(moves, propose(self.points, set(self.points), 1, False))

    def test_hypervolume_recognizes_front_expansion_without_new_extreme(self):
        previous = {"a": (60, 180), "b": (80, 170)}
        expanded = {**previous, "c": (65, 175)}
        self.assertGreater(hypervolume(expanded), hypervolume(previous))

    def test_shortlist_keeps_two_objective_anchors(self):
        picks = shortlist(self.points)
        self.assertEqual({row["key"] for row in picks}, {k for k in self.points if k[1]})
