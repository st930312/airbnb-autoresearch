import unittest

from core.agent_features import beds_percentile, scarcity


class AgentFeatureTests(unittest.TestCase):
    def test_percentile_excludes_own_training_bed_count(self):
        rows = [{"neighbourhood_group":"b", "neighbourhood":"n", "room_type":"private", "beds":str(b)}
                for b in (1, 2, 2, 4)]
        feature = beds_percentile(rows, 2)
        self.assertEqual(feature(rows[0], True), 0)
        self.assertEqual(feature(rows[0], False), .125)
        self.assertEqual(feature({**rows[0], "neighbourhood":"unseen", "beds":"4"}, False), .875)
        self.assertEqual(feature({**rows[0], "beds":""}, False), .5)

    def test_scarcity_self_exclusion_and_fallback(self):
        rows = [{"latitude":"40.7", "longitude":"-74", "room_type":"private"},
                {"latitude":"40.7001", "longitude":"-74", "room_type":"private"}]
        feature = scarcity(rows, 750)
        self.assertAlmostEqual(feature(rows[0], True), 2 ** -.5)
        self.assertAlmostEqual(feature(rows[0], False), 3 ** -.5)
        self.assertAlmostEqual(feature({**rows[0], "room_type":"unknown"}, False), 2 ** -.5)
