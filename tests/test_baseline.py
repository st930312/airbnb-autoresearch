import math
import unittest

from core.baseline import fit_schema, median_predict, transform


class BaselineTests(unittest.TestCase):
    def test_train_schema_keeps_categories_and_missingness(self):
        train = [{"id": "001", "name": "listing", "host_name": "host", "price": 10,
                  "rating": "New", "beds": "2", "license": "__MISSING__"}]
        schema = fit_schema(train)
        self.assertEqual(schema.fields, ("rating", "beds", "license"))
        self.assertEqual(transform(train, schema), [["New", 2.0, "__MISSING__"]])
        valid = [{"rating": "No rating", "beds": "", "license": None}]
        transformed = transform(valid, schema)[0]
        self.assertEqual(transformed[0], "No rating")
        self.assertTrue(math.isnan(transformed[1]))
        self.assertEqual(transformed[2], "__MISSING___")

    def test_median_predictor(self):
        self.assertEqual(median_predict([100, 200, 900, 1], ["01", "02"]), [("01", 150.0), ("02", 150.0)])
