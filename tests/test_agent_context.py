import unittest

from core.agent_context import bathroom_surplus, group_deviation, studio_rarity


class ContextTest(unittest.TestCase):
    def test_group_deviation_excludes_the_training_row(self):
        train = [{"g": "a", "x": "1"}, {"g": "a", "x": "3"}, {"g": "a", "x": "5"}]
        fitted = group_deviation(train, "x", (("g",),), 2)
        self.assertEqual(fitted(train[0], True), -3)
        self.assertEqual(fitted(train[0], False), -2)
        self.assertEqual(fitted({"g":"new", "x":""}, False), 0)

    def test_bathrooms_unavailable_keeps_neutral_residual(self):
        row = {"room_type": "Entire home/apt", "bedrooms": "Studio", "baths": "1"}
        fitted = bathroom_surplus([row], 1)
        self.assertEqual(fitted({**row, "baths":"Not specified"}, False), 0)

    def test_studio_is_semantic_value_with_leave_one_out_rate(self):
        row = {"neighbourhood_group":"b","neighbourhood":"n","room_type":"r","bedrooms":"Studio"}
        fitted = studio_rarity([row, {**row, "bedrooms":"1"}], 20)
        self.assertEqual(fitted(row, True), 1)
        self.assertEqual(fitted(row, False), .5)
        self.assertEqual(fitted({**row, "bedrooms":"1"}, False), 0)
