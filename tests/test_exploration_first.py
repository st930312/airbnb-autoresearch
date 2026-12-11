import unittest

import numpy as np

from core.exploration_run import genome_key
from core.exploration_worker import derive, feature_state, inverse, partition


def listing(i):
    row = {'id': str(i), 'latitude':str(40.6+i/10000),'longitude':'-73.9',
           'name':'Rental unit in sample', 'room_type':'Entire home/apt',
           'neighbourhood_group':'X','neighbourhood':'Y','bedrooms':'1',
           'beds':'1','baths':'1','minimum_nights':'30','rating':'New',
           'number_of_reviews':'0','number_of_reviews_ltm':'0','availability_365':'180'}
    return row


class ExplorationFirstTest(unittest.TestCase):
    def test_same_fold_target_cannot_change_its_market_features(self):
        rows = [listing(i) for i in range(100)]
        y = np.arange(20,120,dtype=float)
        folds=partition(rows)
        selected=folds==folds[0]
        valid=[listing(200)]
        for family in ('market','encoding','auxiliary','hybrid'):
            original=derive(rows,valid,y,family,1)
            perturbed=derive(rows,valid,np.where(selected,y*100,y),family,1)
            np.testing.assert_allclose(original[0][selected],perturbed[0][selected])
            np.testing.assert_allclose(original[2][selected],perturbed[2][selected])

    def test_duplicate_reference_filtered_from_supervised_state(self):
        rows=[listing(i) for i in range(20)]
        duplicate={**rows[0],'id':'different'}
        self.assertEqual(partition([rows[0],duplicate])[0],partition([rows[0],duplicate])[1])
        for family in ('market','encoding','auxiliary'):
            a=feature_state(rows,np.full(20,100.),[duplicate],family,0)
            b=feature_state(rows,np.array([10_000.]+[100.]*19),[duplicate],family,0)
            np.testing.assert_allclose(a[0],b[0])

    def test_cache_identity_normalizes_default_inputs(self):
        spec = {'family':'target','mode':'relative_usd','variant':3}
        self.assertEqual(genome_key(spec), genome_key({**spec,'operations':[],'use_features':True}))
        self.assertNotEqual(genome_key(spec), genome_key({**spec,'use_features':False}))

    def test_inverse_with_listing_specific_reference(self):
        true=np.array([100.,250.,0.])
        ref=np.array([200.,50.,100.])
        np.testing.assert_allclose(inverse(np.log1p(true)-np.log1p(ref),ref,'relative_log'),true,atol=1e-12)
        np.testing.assert_allclose(inverse(true-ref,ref,'relative_usd'),true)
