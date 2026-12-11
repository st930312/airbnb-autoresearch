"""Q16 trusted serial dispatcher and fixed evaluator adapter."""
import json
import os
import resource
import signal
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

from core.benchmark import read_csv
from core.exploration_worker import groups
from core.data import sha
from core.evaluate import digest, evaluate, thresholds
from core.storage import Archive
from core.t4 import BASE, probe, sandbox

WALL = 8*3600
CPU = 12*3600
PHASES = {'diagnostic':16,'E1':36,'E2':60,'E3':8}
GIB = 1024**3


def read(path):
    return json.loads(path.read_text())


def genome_key(spec):
    return digest({
        'family':spec['family'], 'mode':spec['mode'], 'variant':spec.get('variant'),
        'fold':spec.get('fold'), 'operations':spec.get('operations', []),
        'use_features':spec.get('use_features', True),
    })


def append(path, value):
    with path.open('a') as stream:
        stream.write(json.dumps(value,allow_nan=False)+'\n')
        stream.flush()
        os.fsync(stream.fileno())


def used_cpu():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_stime+r.ru_utime


def memory_tree(root):
    table = {}
    for p in Path('/proc').glob('[0-9]*/status'):
        try:
            fields = dict(x.split(':',1) for x in p.read_text().splitlines() if ':' in x)
            table[int(p.parent.name)] = (int(fields['PPid']),int(fields.get('VmRSS','0').split()[0]))
        except (OSError,KeyError,ValueError):
            continue
    seen, todo, rss = set(), [root], 0
    while todo:
        pid = todo.pop()
        if pid not in table or pid in seen:
            continue
        seen.add(pid)
        rss += table[pid][1]*1024
        todo.extend(q for q,(parent,_) in table.items() if parent==pid)
    return rss


def run_worker(prepared,dest,spec,seconds):
    cmd = ['taskset','-c',','.join(map(str,sorted(os.sched_getaffinity(0))[:2])),
           'prlimit','--as=4294967296','--fsize=67108864','--',
           *sandbox(prepared,dest),'-m','core.exploration_worker',json.dumps(spec)]
    started = time.monotonic()
    with (dest/'worker.json').open('w') as out, (dest/'stderr.txt').open('w') as err:
        with subprocess.Popen(cmd,stdout=out,stderr=err,start_new_session=True) as p:
            peak = 0
            try:
                while p.poll() is None:
                    peak = max(peak,memory_tree(p.pid))
                    if peak > 6*GIB:
                        raise RuntimeError('RSS guard exceeded')
                    time.sleep(.2)
                    if time.monotonic()-started > seconds:
                        raise TimeoutError('trial time limit')
                if p.returncode:
                    raise RuntimeError(f'worker exited {p.returncode}: '+(dest/'stderr.txt').read_text()[-650:])
            finally:
                if p.poll() is None:
                    os.killpg(p.pid,signal.SIGKILL)
                    p.wait()
    return read(dest/'worker.json'),peak


def main(prepared,root,plan):
    root.mkdir(exist_ok=True)
    report = root/'events.jsonl'
    history = [json.loads(line) for line in report.read_text().splitlines()] if report.exists() else []
    archive = Archive(root/'archive.sqlite')
    archive.reconcile()
    probe_text = probe(prepared)
    print(probe_text,flush=True)
    refs = {k:read(prepared/f'{k}.json') for k in ('B1','B2')}
    file_hashes = {i:sha(prepared/f'{i}.csv') for i in ('train','valid_X','valid_y')}
    if any(file_hashes != r['input_hashes'] for r in refs.values()):
        raise ValueError('baseline file hash mismatch')
    protocol = read(BASE/'configs/protocol.json')
    train = read_csv(prepared/'train.csv')
    labels = [(r['id'],float(r['price'])) for r in read_csv(prepared/'valid_y.csv')]
    train_labels = dict((r['id'],float(r['price'])) for r in train)
    cut = thresholds(train_labels.values())
    code = {f:sha(BASE/f) for f in ('core/exploration_worker.py','core/exploration_run.py',
                                   'core/evaluate.py','configs/protocol.json',
                                   'configs/catboost_fixed.json','uv.lock')}
    context = {'inputs':file_hashes,'code':code}
    context_path = root/'context.json'
    if context_path.exists() and read(context_path)!=context:
        prior=read(context_path)
        frozen=('core/evaluate.py','configs/protocol.json','configs/catboost_fixed.json','uv.lock')
        unchanged=(prior['inputs']==context['inputs']
                   and all(prior['code'][k]==context['code'][k] for k in frozen))
        diagnostics_only=(len([e for e in history if e['status']=='completed'])==15
                          and all(e['phase']=='diagnostic' for e in history))
        runner_only=all(prior['code'][k]==context['code'][k]
                        for k in prior['code'] if k!='core/exploration_run.py')
        if not unchanged or not (diagnostics_only or runner_only):
            raise ValueError('execution context changed outside a versioned boundary')
        context_copy=root/('diagnostic-context.json' if diagnostics_only else 'pre-aux-audit-context.json')
        if context_copy.exists():
            context_copy=root/f'prior-context-{digest(prior)[:10]}.json'
        context_copy.write_text(context_path.read_text())
    context_path.write_text(json.dumps(context,indent=2)+'\n')
    start_marker = root/'start.json'
    if not start_marker.exists():
        start_marker.write_text(json.dumps({'utc':time.time()})+'\n')
    clock = read(start_marker)['utc']
    attempts = [r for r in history if r['status']=='running']
    phase_count = Counter(r['phase'] for r in attempts)
    spent_cpu = sum(r.get('cpu',0) for r in history)
    train_keys={groups(row) for row in train}
    valid_keys={groups(row) for row in read_csv(prepared/'valid_X.csv')}
    # Five fold fits, one full reference fit, and one additional fit for
    # every overlapping fingerprint excluded separately during inference.
    aux_cost=6+len(train_keys&valid_keys)
    aux=sum(aux_cost for r in attempts if r['spec']['family']=='auxiliary')
    if aux>360:
        raise ValueError('historical auxiliary reservation exceeds approved budget')
    (root/'aux-budget.json').write_text(json.dumps({'cost_per_aux_candidate':aux_cost,
                                                   'limit':360})+'\n')
    previously = {r['id'] for r in history if r['status'] in ('running','cache_hit','budget_skip')}
    found = {genome_key(r['spec']):r['id'] for r in history if r['status']=='completed'}
    for spec in read(plan):
        id_,phase=spec['id'],spec['phase']
        if id_ in previously:
            continue
        key = genome_key(spec)
        if key in found and not spec.get('repeat'):
            entry = {'id':id_,'phase':phase,'status':'cache_hit','source':found[key],'key':key,'spec':spec}
            append(report,entry)
            archive.emit(id_,'cache_hit',entry)
            continue
        seconds = min(180,WALL-(time.time()-clock),(CPU-spent_cpu)/2)
        disk = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
        aux_units = aux_cost if spec['family']=='auxiliary' else 0
        if aux+aux_units>360:
            entry={'id':id_,'phase':phase,'status':'budget_skip','reason':'auxiliary fit cap',
                   'key':key,'spec':spec}
            append(report,entry)
            archive.emit(id_,'budget_skip',entry)
            continue
        if (phase_count[phase]>=PHASES[phase] or sum(phase_count.values())>=120
                or seconds<1 or disk>4*GIB-64*1024**2):
            raise SystemExit('approved budget exhausted')
        phase_count[phase]+=1
        aux+=aux_units
        entry={'id':id_,'phase':phase,'status':'running','aux':aux_units,'key':key,'spec':spec}
        append(report,entry)
        archive.emit(id_,'running',entry)
        dest=root/id_
        dest.mkdir()
        start=time.monotonic()
        cpu_before=used_cpu()
        try:
            result,peak=run_worker(prepared,dest,spec,seconds)
            ref=refs['B1' if spec['mode']=='raw' else 'B2']
            eff=dict(result['effective'])
            expected=dict(ref['effective_config'])
            # CatBoost reports the fitted prior for the response. It is not a model knob.
            for parameter in ('best_score_',):
                eff.pop(parameter,None)
                expected.pop(parameter,None)
            if (result['config']!=ref['config'] or result['version']!=ref['catboost'] or eff!=expected):
                different=[k for k in set(eff)|set(expected) if eff.get(k)!=expected.get(k)]
                raise ValueError(f'frozen model drift: {sorted(different)}')
            predictions=result['prediction']
            if 'fold' in spec:
                checking = [(i,train_labels[i]) for i,_ in predictions]
            else:
                checking = labels
            metrics=evaluate(checking,predictions,cut,'raw',protocol)
            if metrics['protocol_hash']!=ref['metrics']['protocol_hash']:
                raise ValueError('fixed evaluator hash changed')
            entry.update(status='completed',metrics=metrics,detail=result['detail'],
                         prediction_hash=digest(predictions),rss_tree=peak)
            found[key]=id_
        except Exception as e:
            entry.update(status='failed',error=str(e))
        finally:
            runtime=time.monotonic()-start
            observed=used_cpu()-cpu_before
            spent_cpu+=observed
            entry.update(wall=runtime,cpu=observed)
            append(report,entry)
            archive.emit(id_,entry['status'],entry,state={'last':id_,'phases':dict(phase_count)})
            archive.checkpoint(root/'snapshots',id_,context=context,artifacts=(plan,))
            if entry['status']=='completed':
                m=entry['metrics']; print(id_,m['overall']['mae'],m['groups']['p90_p99']['mae'],
                                          f'{runtime:.2f}s',flush=True)
            else:
                print(id_,entry['error'],flush=True)
                if 'frozen model drift' in entry['error'] or 'evaluator hash' in entry['error']:
                    raise SystemExit(entry['error'])


if __name__=='__main__':
    main(*(Path(value).resolve() for value in sys.argv[1:]))
