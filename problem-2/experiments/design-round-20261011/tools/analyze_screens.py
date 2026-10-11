"""Read raw precision rows; retain all cases, batches, and log hashes."""
import argparse, ast, hashlib, json, math, shlex, statistics
from pathlib import Path

p=argparse.ArgumentParser(); p.add_argument('logs',nargs='+'); p.add_argument('--out')
a=p.parse_args(); panels=[]
for name in a.logs:
    path=Path(name); rows={}; current=None; done=False
    assert (path.parent/'exit-code.txt').read_text().strip()=='0', 'nonzero process exit'
    command=shlex.split((path.parent/'command.sh').read_text())
    assert command[:2]==['python3','-c'] and len(command)==3
    first=command[2].splitlines()[0]
    assert first.startswith('payload = ')
    plan=ast.literal_eval(first[len('payload = '):])
    assert plan['iters']>0 and plan['rounds']>0
    if plan.get('panel','public')=='public':
        manifest=json.loads((Path(__file__).resolve().parents[1]/'reference-manifest.json').read_text())['manifest']['files']
        expected_cases=sorted(Path(x['path']).name for x in manifest if x['path'].startswith('reference/数据集/') and x['path'].endswith('.bin') and '/dynamic/' not in x['path'])
    else: expected_cases=sorted(x['file'] for x in plan['data_manifest']['cases'])
    expected_versions=plan['versions']; expected_rounds=list(range(plan['rounds']))
    for line in path.read_text().splitlines():
        if line.startswith('TIMING_VERSION '):
            current=json.loads(line[len('TIMING_VERSION '):])
        elif line.startswith('PRECISION '):
            assert current is not None
            item=json.loads(line[len('PRECISION '):]); item.update(current)
            case=Path(item['file']).name
            key=(item['version'],case,item['round'])
            assert key not in rows
            assert math.isfinite(item['candidate_ms']) and item['candidate_ms']>0
            assert item['iters']==plan['iters']
            rows[key]=item
        elif line=='SCREEN_PASS': done=True
    assert done, 'missing SCREEN_PASS'
    assert set(rows)=={(v,c,r) for v in expected_versions for c in expected_cases for r in expected_rounds}, 'missing or extra case/version/batch'
    versions=sorted({k[0] for k in rows if k[0]!='current_control'})
    cases=sorted({k[1] for k in rows}); rounds=sorted({k[2] for k in rows})
    report={}
    for v in versions:
        percase={}
        for c in cases:
            speed=[rows['current_control',c,r]['candidate_ms']/rows[v,c,r]['candidate_ms'] for r in rounds]
            percase[c]={'speedup_median':statistics.median(speed),'raw_speedups':speed,
                        'control_ms':[rows['current_control',c,r]['candidate_ms'] for r in rounds],
                        'candidate_ms':[rows[v,c,r]['candidate_ms'] for r in rounds]}
        report[v]={'equal_case_gm':math.exp(statistics.mean(math.log(c['speedup_median']) for c in percase.values())), 'cases':percase}
    panels.append({'path':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                   'rounds':rounds,'expected_cases':expected_cases,'iters':plan['iters'],'scope':'screening only; not fresh holdout acceptance',
                   'reports':report,'rows':list(rows.values())})
out={'panels':panels}
if a.out: Path(a.out).write_text(json.dumps(out,indent=2)+'\n')
for panel in panels:
    for v,r in panel['reports'].items():
        print(v, 'GM',round(r['equal_case_gm'],6))
        for c,x in r['cases'].items(): print(' ',c,round(x['speedup_median'],6),x['candidate_ms'])
