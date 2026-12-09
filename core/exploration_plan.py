"""Preserve phase plans and derive later Q16 batches from visible evidence."""
import json
import sys
from collections import defaultdict
from pathlib import Path

from core.evaluate import metrics, thresholds
from core.benchmark import read_csv


def read(path):
    return json.loads(path.read_text())


def completed(root):
    return [x for line in (root/'events.jsonl').read_text().splitlines()
            if (x:=json.loads(line))['status']=='completed']


def scores(entry):
    m=entry['metrics']
    return m['overall']['mae'],m['groups']['p90_p99']['mae']


def fronts(entries):
    return [x for x in entries if not any(
        all(a<=b for a,b in zip(scores(y),scores(x))) and scores(y)!=scores(x)
        for y in entries)]


def area(points):
    end=400
    total=0
    for x,y in sorted(set(points)):
        if x<100 and y<end:
            total+=(100-x)*(end-y)
            end=y
    return total


def save(path,data):
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    temp.replace(path)


def diagnostics(prepared,root):
    raw={r['id']:r for r in read_csv(prepared/'train.csv')}
    y={id_:float(r['price']) for id_,r in raw.items()}
    _,p90,p99=thresholds(y.values())
    annotations={}
    for name in ('B2','G20-06','G01-02'):
        rows={}
        for k in range(5):
            prediction=read(root/f'D-{name}-{k}'/'worker.json')['prediction']
            assert not set(rows).intersection(id_ for id_,price in prediction)
            rows.update(prediction)
        assert rows.keys()==y.keys()
        cohorts=defaultdict(list)
        for id_,pred in rows.items():
            a=y[id_]
            r=raw[id_]
            quartile='P90-P99' if p90<=a<p99 else 'P99+' if a>=p99 else 'under-P90'
            cohorts['all'].append((a,pred))
            cohorts[quartile].append((a,pred))
            cohorts['room:'+r['room_type']].append((a,pred))
            if quartile=='P90-P99':
                cohorts['high:'+r['room_type']].append((a,pred))
            if r['rating'].strip() in ('','No rating','New'):
                cohorts['rating:'+r['rating'].strip()].append((a,pred))
        annotations[name]={k:metrics(pairs) for k,pairs in sorted(cohorts.items())}
    return annotations


def pilot(diag):
    b=diag['B2']
    high=b['P90-P99']
    entire=b.get('high:Entire home/apt',high)
    no_rating=b.get('rating:No rating',b['all'])
    evidence={
        'market':f'B2 OOF P90–P99 MAE {high["mae"]:.2f}, bias {high["bias"]:.2f}; compare peers and support.',
        'encoding':f'High entire-unit n={entire["n"]}, OOF bias {entire["bias"]:.2f}; partial pooling by location and size.',
        'target':f'B2 OOF high bias {high["bias"]:.2f}; compare price reference as feature vs response offset.',
        'auxiliary':f'OOF overall RMSE {b["all"]["rmse"]:.2f}; combine low-rank layout and auxiliary log-price score.',
        'symbolic':f'High entire-unit MAE {entire["mae"]:.2f}; fixed shallow capacity/activity expressions.',
        'residual':f'OOF unrated n={no_rating["n"]}, MAE {no_rating["mae"]:.2f}; preserve states and test hierarchical support.',
    }
    out=[]
    for variant in range(6):
        for family,why in evidence.items():
            t={'id':f'E1-{family}-{variant}','phase':'E1','variant':variant,'family':family,
               'mode':'log1p','parent':'B2','evidence':why}
            if family=='target':
                t.update(mode='relative_log' if variant%2==0 else 'relative_usd',
                         use_features=variant>=2)
            out.append(t)
    return out


def next_generation(entries,gen,anchor):
    evidence=[r for r in entries if r['phase'] in ('E1','E2')]
    histogram=defaultdict(list)
    for r in evidence:
        histogram[r['spec']['family']].append(r)
    best=min(evidence,key=lambda r:scores(r)[0])
    high=min(evidence,key=lambda r:scores(r)[1])
    parents=[best,high]
    strongest=sorted(histogram,key=lambda f:min(scores(c)[0] for c in histogram[f]))
    leaders=[min(histogram[f],key=lambda r:scores(r)[0]) for f in strongest]
    existing={tuple((k,str(x['spec'].get(k))) for k in
                    ('family','variant','mode','operations','use_features')) for x in entries}
    out=[]
    quotas=(
        (4,3,2,2,1),(5,2,3,1,1),(5,2,2,1,2),(5,2,2,1,2),(5,3,3,1,0)
    )[gen-1]
    for action,cap in zip(('macro','restart','residual','crossover','micro'),quotas,strict=True):
        taken=0
        for offset in range(120):
            if taken>=cap:
                break
            parent=(leaders if offset%3 else parents)[offset%len(leaders if offset%3 else parents)]
            base=parent['spec']
            variant=(base['variant'] + offset + gen)%6
            family=base['family']
            operations=None
            use_features=base.get('use_features',True)
            mode=base['mode']
            if action=='macro':
                family=('market','encoding','hybrid','auxiliary','target','residual')[offset%6]
                mode=('relative_usd','relative_log')[offset%2] if family=='target' else ('raw','log1p')[(offset//3)%2]
                operations=anchor if offset%3==0 else None
            elif action=='restart':
                family=('auxiliary','residual','symbolic','encoding','market','hybrid')[offset%6]
                mode=('raw','log1p')[(offset//3)%2]
                operations=anchor[:2] if offset%3==0 else None
            elif action=='residual':
                family=('market','target','hybrid','encoding','residual')[offset%5]
                mode=('relative_log' if offset%2 else 'relative_usd') if family=='target' else ('raw' if offset%2 else 'log1p')
                operations=anchor if offset%2==0 else anchor[:2]
            elif action=='crossover':
                family='hybrid'
                mode=('raw','log1p')[offset%2]
                operations=anchor if offset%3!=0 else anchor[:2]
            elif action=='micro':
                family=base['family']
                operations=base.get('operations') or None
            b,r=scores(parent)
            m=parent['metrics']
            bias=m['groups']['p90_p99']['bias']
            pooled=histogram.get(family,[])
            related=min(pooled,key=lambda candidate:scores(candidate)[0]) if pooled else None
            support=related['detail'].get('eda',[])[:2] if related else []
            hypothesis={
                'macro':'Change model inputs or target space to explain residual missed by the parent.',
                'restart':'Use a distinct stable family and representation to avoid the current local basin.',
                'residual':'Use high-price bias and paired subgroup errors to test a different market representation.',
                'crossover':'Combine market neighbors and hierarchical encoding to cover complementary groups.',
                'micro':'Check local sensitivity around an already observed family.'
            }[action]
            t={'id':f'E2-G{gen:02}-{len(out)+1:02}','phase':'E2','family':family,'mode':mode,
               'variant':variant,'generation':gen,'action':action,'parent':parent['id'],
               'evidence':f'{hypothesis} Parent MAE {b:.4f}/{r:.4f}, high n={m["groups"]["p90_p99"]["n"]} bias={bias:.4f}; same family comparator: {related["id"] if related else "unexplored"}, train EDA {support}; endpoints {scores(best)} and {scores(high)}.'}
            if operations is not None:
                t['operations']=operations
            if not use_features and family=='target':
                t['use_features']=False
            k=tuple((n,str(t.get(n))) for n in ('family','variant','mode','operations','use_features'))
            if k in existing:
                continue
            existing.add(k)
            out.append(t)
            taken+=1
    if len(out)!=12:
        raise ValueError(f'only {len(out)} unique proposals')
    return out


def e3(entries,anchor):
    trials=[r for r in entries if r['phase'] in ('E1','E2')]
    b=min(trials,key=lambda x:scores(x)[0])
    h=min(trials,key=lambda x:scores(x)[1])
    ans=[]
    for r in dict((x['id'],x) for x in (b,h)).values():
        t={**r['spec'],'parent':r['id'],'id':f'E3-repeat-{len(ans)+1}',
           'phase':'E3','repeat':True,'evidence':f'Reproduce Pareto endpoint {scores(r)}.'}
        ans.append(t)
    for name,mode,ops in [('B2','log1p',[]),('G20-06','log1p',anchor)]:
        ans.append({'id':f'E3-anchor-{name}','phase':'E3','family':'anchor','mode':mode,'operations':ops,
                    'evidence':'Regenerate exact historical anchor for paired validation comparison.'})
    if b['spec']['family'] in ('market','target','hybrid'):
        t={**b['spec'],'id':'E3-reference-only','phase':'E3','parent':b['id'],
           'use_features':False,'evidence':'Retain reference target; remove the market X block.'}
        if t['mode'] not in ('relative_usd','relative_log'):
            t['mode']='relative_log'
            t['family']='target'
        ans.append(t)
    return ans


def main(prepared,work,stage):
    root=work/'run'
    p=Path(__file__).resolve().parents[1]
    hist=completed(root)
    anchor=read(p/'configs/agent_generations/20.json')[5]['features']
    out=work/f'{stage}.json'
    if out.exists():
        return
    if stage=='E1':
        diag=diagnostics(prepared,root)
        save(work/'oof-diagnostics.json',diag)
        plan=pilot(diag)
    elif stage=='E3':
        plan=e3(hist,anchor)
    else:
        plan=next_generation(hist,int(stage[2:]),anchor)
    save(out,plan)


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),sys.argv[3])
