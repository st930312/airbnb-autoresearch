import unittest
from math import log1p

from core.agent_features import fit_agent_feature


class ExpansionTest(unittest.TestCase):
    def test_coordinate_count_excludes_self(self):
        row = {"latitude": "40.1", "longitude": "-73.1"}
        feature = fit_agent_feature("agent_coordinate_repetition_v1", [row, row])
        self.assertAlmostEqual(feature(row, True), log1p(1))
        self.assertAlmostEqual(feature(row, False), log1p(2))

    def test_coarse_license_share_does_not_emit_source_labels(self):
        row = {"latitude": "40.1", "longitude": "-73.1"}
        feature = fit_agent_feature("agent_cell_license_mix_v1",
                                    [{**row, "license": "No License"}, {**row, "license": "opaque-id"}])
        self.assertAlmostEqual(feature({**row, "license": "different-id"}, False), .5)

    def test_concentration_fits_and_evaluates(self):
        rows=[{"latitude":str(40+i*.0001),"longitude":"-73","room_type":"room"} for i in range(24)]
        feature=fit_agent_feature("agent_neighbor_concentration_v1",rows)
        self.assertLess(feature(rows[0],True),0)
        self.assertLess(feature(rows[0],False),0)
