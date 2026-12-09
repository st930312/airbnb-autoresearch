import unittest
from math import log1p

from core.agent_features import fit_agent_feature


class ContinuationFeatureTests(unittest.TestCase):
    def test_review_age_uses_training_anchor(self):
        compute = fit_agent_feature("agent_review_age_cap_v1", [{"last_review": "2024-01-31"}])
        self.assertAlmostEqual(compute({"last_review": "2024-01-01"}, False), log1p(30))
        self.assertEqual(compute({"last_review": "2024-02-10"}, False), 0)
        self.assertAlmostEqual(compute({"last_review": "invalid"}, False), log1p(731))

    def test_license_never_emits_source_text(self):
        compute = fit_agent_feature("agent_license_state_v1", [{"license": "No License"}])
        self.assertEqual(compute({"license": "No License"}, False), "unlicensed")
        self.assertEqual(compute({"license": "ID123"}, False), "reported")

    def test_surprisal_falls_back_to_global_room_share(self):
        rows = [{"room_type": "A", "neighbourhood": "x"},
                {"room_type": "B", "neighbourhood": "y"}]
        compute = fit_agent_feature("agent_neighborhood_room_surprisal_v1", rows)
        self.assertAlmostEqual(compute({"room_type":"A","neighbourhood":"unseen"},False),log1p(1))
