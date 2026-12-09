"""Run the approved Q16 phases serially, preserving each stage of the plan."""
import subprocess
import sys
from pathlib import Path

from core.exploration_plan import area, completed, main as plan, scores

BASELINE = [(58.74303609411827, 180.1518), (56.8973, 172.2006), (81.5549, 169.5112)]
GOAL = 41.120125265882789


def summary(history):
    p=BASELINE+[scores(row) for row in history if row['phase'] in ('E1','E2')]
    return min(x for x,_ in p),min(y for _,y in p),area(p)


def run(prepared,work,stage):
    plan(prepared,work,stage)
    value=subprocess.run([sys.executable,'-m','core.exploration_run',str(prepared),
                          str(work/'run'),str(work/f'{stage}.json')],check=False)
    if value.returncode:
        raise SystemExit(value.returncode)


def main(prepared,work):
    run(prepared,work,'E1')
    status='E2 allocation reached'
    states=[summary(completed(work/'run'))]
    for gen in range(1,6):
        if states[-1][0]<=GOAL:
            status='challenging Overall MAE reached'
            break
        run(prepared,work,f'G{gen}')
        history=completed(work/'run')
        states.append(summary(history))
        print('generation',gen,'overall/high/hypervolume',states[-1],flush=True)
        if gen>=3:
            from collections import Counter
            families=Counter(x['spec']['family'] for x in history if x['phase'] in ('E1','E2'))
            before,after=states[-4],states[-1]
            if (sum(n>=3 for n in families.values())>=4
                    and before[0]-after[0]<.25 and before[1]-after[1]<.25 and after[2]-before[2]<25):
                status=f'three-generation stall through G{gen}'
                break
    (work/'stop.txt').write_text(status+'\n')
    run(prepared,work,'E3')


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
