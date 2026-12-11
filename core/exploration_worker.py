"""Isolated Q16 candidate worker. It opens only train and unlabeled validation."""
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from catboost import CatBoostRegressor, __version__
from scipy.spatial import cKDTree

from core.agent_exploration import EXPLORATION_CATEGORICAL
from core.agent_features import OPERATORS, fit_agent_feature
from core.baseline import fit_schema, transform
from core.benchmark import read_csv
from core.evaluate import convert, digest
from core.t4_worker import PROJECTIONS, extra_feature, numeric

GROUP_FIELDS = ('latitude', 'longitude', 'room_type', 'bedrooms', 'beds', 'baths')


def groups(row):
    title = ' '.join(row['name'].casefold().split())
    values = tuple(row[k].strip().casefold() for k in GROUP_FIELDS)
    return digest([title, *values])


def fold_group(row):
    # A coarser building/layout key keeps near-identical listings in one fold.
    return digest([round(float(row['latitude']), 4), round(float(row['longitude']), 4),
                   *(row[k].strip().casefold() for k in GROUP_FIELDS[2:])])


def partition(rows):
    return np.array([int(fold_group(row)[:15], 16) % 5 for row in rows])


def coords(rows):
    return np.array([(float(r['latitude']) * 111, float(r['longitude']) * 84) for r in rows])


def values(row):
    def field(k):
        x = numeric(row, k)
        return x if math.isfinite(x) else 0.0

    return np.array([field('latitude'), field('longitude'), field('beds'), field('baths'),
                     field('bedrooms'), math.log1p(max(0, field('minimum_nights'))),
                     math.log1p(max(0, field('number_of_reviews'))),
                     math.log1p(max(0, field('number_of_reviews_ltm'))),
                     field('availability_365'), field('rating'),
                     row['room_type'] == 'Entire home/apt'])


def property_type(row):
    title = row['name'].casefold()
    match = re.match(r'^([a-z ]+?) in ', title)
    kind = match.group(1) if match else ''
    return kind if kind in {'rental unit', 'home', 'condo', 'loft', 'townhouse',
                            'guest suite', 'hotel', 'serviced apartment'} else 'other'


def peer_key(row, level):
    geographic = row['neighbourhood_group'] if level == 0 else row['neighbourhood']
    capacity = str(min(6, int(numeric(row, 'beds')))) if math.isfinite(numeric(row, 'beds')) else '?'
    return (geographic, row['room_type'], capacity) if level == 2 else (geographic, row['room_type'])


def feature_state(train, target, query, family, variant):
    """Fit exclusively on the passed rows. Caller supplies the fold subset."""
    if family in ('market', 'encoding', 'target', 'auxiliary', 'hybrid'):
        source_groups = [groups(row) for row in train]
        members = set(source_groups)
        by_overlap = defaultdict(list)
        for i, row in enumerate(query):
            key = groups(row)
            by_overlap[key if key in members else None].append(i)
        if set(by_overlap) != {None}:
            matrix = ref = None
            for key, indices in by_overlap.items():
                eligible = [i for i, group in enumerate(source_groups) if group != key]
                if not eligible:
                    raise ValueError('no distinct reference rows')
                piece, local = feature_state([train[i] for i in eligible], target[eligible],
                                             [query[i] for i in indices], family, variant)
                if matrix is None:
                    matrix = np.empty((len(query), piece.shape[1]))
                    ref = np.empty(len(query))
                matrix[indices], ref[indices] = piece, local
            return matrix, ref
    prior = float(np.median(target))
    if family in ('market', 'target', 'hybrid'):
        refxy = coords(train)
        queryxy = coords(query)
        subtype = variant % 6
        if subtype in (2, 3, 5):
            refxy = np.column_stack([refxy, [values(r)[2] * .30 for r in train],
                                     [2 * values(r)[-1] for r in train]])
            queryxy = np.column_stack([queryxy, [values(r)[2] * .30 for r in query],
                                       [2 * values(r)[-1] for r in query]])
        k = min([12, 30, 20, 48, 60, 10][subtype], len(train))
        distances, indices = cKDTree(refxy).query(queryxy, k=k)
        if k == 1:
            indices, distances = indices[:, None], distances[:, None]
        prices = target[indices]
        median = np.median(prices, axis=1)
        q25, q75 = np.quantile(prices, [.25, .75], axis=1)
        weights = 1.0 / (.08 + distances)
        weighted = np.sum(weights * prices, axis=1) / weights.sum(axis=1)
        ref = [median, median, median, weighted, weighted, median][subtype]
        matrix = np.column_stack([np.log1p(ref), np.log1p(q75-q25), distances[:, -1],
                                  np.log1p(weighted)])
        if family == 'hybrid':
            extra, _ = feature_state(train, target, query, 'encoding', subtype)
            matrix = np.column_stack([matrix, extra])
        return matrix, ref
    if family == 'encoding':
        tables = []
        for level in range(3):
            accum = defaultdict(list)
            for row, value in zip(train, target, strict=True):
                accum[peer_key(row, level)].append(value)
            tables.append({key: (len(items), float(np.median(items)),
                                 float(np.quantile(items, .75))) for key, items in accum.items()})
        out = []
        for row in query:
            parent = prior
            row_out = []
            for level, table in enumerate(tables):
                n, estimate, upper = table.get(peer_key(row, level), (0, prior, prior))
                shrink = [4, 10, 24, 48, 12, 7][variant % 6]
                parent = (n * estimate + shrink * parent) / (n + shrink)
                row_out.extend([math.log1p(parent), math.log1p(n)])
                if variant in (1, 3, 5):
                    row_out.append(math.log1p((n * upper + shrink * parent) / (n + shrink)))
            out.append(row_out)
        return np.array(out), np.full(len(query), prior)
    x = np.array([values(row) for row in train])
    q = np.array([values(row) for row in query])
    if family == 'auxiliary':
        center, scale = x.mean(axis=0), np.maximum(x.std(axis=0), 1e-6)
        x, q = (x-center)/scale, (q-center)/scale
        if variant % 2:
            x, q = np.column_stack([x, x*x]), np.column_stack([q, q*q])
        lam = [8, 24, 60, 2, 15, 90][variant % 6]
        fitted = np.linalg.solve(x.T @ x + np.eye(x.shape[1])*lam, x.T @ np.log1p(target))
        score = q @ fitted + np.log1p(target).mean()
        _, _, components = np.linalg.svd(x, full_matrices=False)
        embedding = q @ components[:3].T
        return np.column_stack([score, embedding, np.linalg.norm(q,axis=1)]), np.full(len(query), prior)
    if family == 'symbolic':
        # Shallow expressions over observed listing quantities. No y-based selection here.
        beds, baths, bedrooms, stay, review, recent, available, rating, entire = q[:, 2:].T
        support = np.array([beds/(1+bedrooms), baths/(1+beds),
                            (recent+1)/(1+review), entire*beds, available/(1+stay),
                            rating*review/(1+review)]).T
        branch = [support[:, [0, 1]], support[:, [2, 4]], support[:, [3, 5]],
                  np.column_stack([support[:, 0]*support[:, 1], support[:, 2]*support[:, 5]]),
                  np.column_stack([support[:, 3]*support[:, 0], support[:, 4]*support[:, 5]]),
                  support][variant % 6]
        return branch, np.full(len(query), prior)
    if family == 'residual':
        bedrooms, beds, baths = q[:, 4], q[:, 2], q[:, 3]
        cats = defaultdict(list)
        available = [row for row in train if row['rating'].strip() not in ('', 'No rating', 'New')]
        for row in available:
            r = numeric(row, 'rating')
            if math.isfinite(r):
                cats[(row['neighbourhood_group'], row['room_type'])].append(r)
        global_rating = float(np.median([v for a in cats.values() for v in a])) if cats else 4.5
        prior_rating, observed, new, kinds = [], [], [], []
        for row in query:
            current = numeric(row, 'rating')
            peer = cats.get((row['neighbourhood_group'], row['room_type']), [])
            estimate = (sum(peer)+10*global_rating)/(len(peer)+10)
            observed.append(math.isfinite(current))
            prior_rating.append(current if math.isfinite(current) else estimate)
            new.append(row['rating'].strip() == 'New')
            kinds.append(property_type(row) in {'condo','loft','townhouse','hotel'})
        full = np.column_stack([prior_rating, observed, new, kinds, beds-bedrooms,
                                baths/(1+beds), q[:, -1]*np.maximum(0, beds-bedrooms)])
        indices = ([0, 1, 2], [3, 4], [4, 5, 6], [0, 1, 2, 3], [1, 2, 3, 4, 6],
                   list(range(full.shape[1])))[variant % 6]
        return full[:, indices], np.full(len(query), prior)
    raise ValueError(f'unsupported family {family}')


def derive(train, valid, y, family, variant):
    fold = partition(train)
    result = reference = None
    for i in range(5):
        source = np.where(fold != i)[0]
        destination = np.where(fold == i)[0]
        if not len(destination):
            continue
        matrix, ref = feature_state([train[j] for j in source], y[source],
                                    [train[j] for j in destination], family, variant)
        if result is None:
            result = np.empty((len(train), matrix.shape[1]))
            reference = np.empty(len(train))
        result[destination], reference[destination] = matrix, ref
    vx, vr = feature_state(train, y, valid, family, variant)
    if not all(np.isfinite(m).all() for m in (result, reference, vx, vr)):
        raise ValueError('non-finite feature')
    return result, vx, reference, vr, digest(fold.tolist())


def inverse(pred, ref, mode):
    if mode in ('relative_log', 'log1p'):
        pred = np.expm1(pred + (np.log1p(ref) if mode == 'relative_log' else 0))
    elif mode == 'relative_usd':
        pred = pred + ref
    if not np.isfinite(pred).all():
        raise ValueError('non-finite USD prediction')
    return pred


def matrices(train, valid, operations):
    schema = fit_schema(train)
    removed = {PROJECTIONS[k] for k in operations if k in PROJECTIONS}
    retained = [i for i,k in enumerate(schema.fields) if k not in removed]
    ops = [k for k in operations if k not in PROJECTIONS]
    learned = {k:fit_agent_feature(k,train) for k in ops if k in OPERATORS}
    def matrix(rows, training):
        out = [[row[i] for i in retained] for row in transform(rows,schema)]
        for vector,row in zip(out,rows,strict=True):
            vector.extend(learned[k](row,training) if k in learned else extra_feature(k,row) for k in ops)
        return out
    categorical = [j for j,i in enumerate(retained) if schema.fields[i] in schema.categorical]
    categorical += [len(retained)+j for j,k in enumerate(ops) if k in EXPLORATION_CATEGORICAL]
    return matrix(train,True),matrix(valid,False),categorical


def main(spec):
    train = read_csv(Path('/input/train.csv'))
    valid = read_csv(Path('/input/valid_X.csv'))
    if 'fold' in spec:
        mask = partition(train)
        valid = [r for i,r in enumerate(train) if mask[i] == spec['fold']]
        train = [r for i,r in enumerate(train) if mask[i] != spec['fold']]
        # Rebuild dictionaries so training-only labels never reach the transform.
        valid = [{k:v for k,v in row.items() if k!='price'} for row in valid]
    y = np.array([float(row['price']) for row in train])
    x, vx, categorical = matrices(train,valid,spec.get('operations',[]))
    mode = spec['mode']
    detail = {'n_train':len(train),'n_scored':len(valid)}
    if spec['family'] != 'anchor':
        add, vadd, ref, vref, fold_hash = derive(train,valid,y,spec['family'],spec['variant'])
        detail['fold_hash'] = fold_hash
        detail['eda'] = [{'unique':int(len(np.unique(col))),
                          'pearson':float(np.corrcoef(col,y)[0,1]) if np.std(col)>1e-10 else None}
                         for col in add.T]
        if spec.get('use_features',True):
            for dst, extra in ((x,add),(vx,vadd)):
                for row,new in zip(dst,extra,strict=True):
                    row.extend(new.tolist())
    else:
        ref, vref = np.zeros(len(train)), np.zeros(len(valid))
    target = y-ref if mode=='relative_usd' else (
        np.log1p(y)-np.log1p(ref) if mode=='relative_log' else np.array(convert(y,mode)))
    config = json.loads(Path('/project/configs/catboost_fixed.json').read_text())
    config.pop('status')
    config.update(thread_count=2,verbose=False,allow_writing_files=False)
    model = CatBoostRegressor(**config)
    model.fit(x,target,cat_features=categorical)
    pred = inverse(model.predict(vx,thread_count=2),vref,mode)
    print(json.dumps({'config':config,'effective':model.get_all_params(),'version':__version__,
                      'detail':detail,'prediction':[(r['id'],float(p)) for r,p in zip(valid,pred,strict=True)]},
                     allow_nan=False))


if __name__=='__main__':
    main(json.loads(sys.argv[1]))
