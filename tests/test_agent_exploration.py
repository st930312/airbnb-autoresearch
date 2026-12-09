import unittest
from core.agent_features import fit_agent_feature


class ExplorationTest(unittest.TestCase):
    def test_title_flags_do_not_require_identifiers(self):
        transit = fit_agent_feature("agent_title_transit_v1", [{"name":"A loft"}])
        self.assertEqual(transit({"name":"5 minutes walking to the station"}, False), 1)
        self.assertEqual(transit({"name":"A loft"}, False), 0)
        self.assertEqual(transit({"name":"stationery"}, False), 0)

    def test_host_size_uses_training_median_for_invalid_value(self):
        feature = fit_agent_feature("agent_host_log2_v1",
                                    [{"calculated_host_listings_count":"2"},
                                     {"calculated_host_listings_count":"8"}])
        self.assertEqual(feature({"calculated_host_listings_count":""}, False), 2)
