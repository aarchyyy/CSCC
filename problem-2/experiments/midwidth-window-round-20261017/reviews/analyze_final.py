#!/usr/bin/env python3
"""Read-only frozen R5 final audit:6 AB/BA pairs x200, public6+freshhold24.
Usage: analyze_final.py MEASURE/run.log --build-log BUILD/run.log --out REVIEW.json
Freeze creation is a separate explicit operation in tools/freeze_midwidth.py.
"""
import argparse, ast, base64, datetime, hashlib, importlib.util, json, math, re, struct, sys
sys.dont_write_bytecode=True
from pathlib import Path, PurePosixPath
ROUND=Path(__file__).resolve().parents[1];P2=ROUND.parents[1]
_spec=importlib.util.spec_from_file_location('r5_screen_review',ROUND/'reviews/analyze_screen.py')
base=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(base)
Rejected=base.Rejected;require=base.require;sha=base.sha;same=base.same;keys=base.keys
number=base.number;hash_value=base.hash_value;regular_bytes=base.regular_bytes;read_json=base.read_json
strict_json=base.strict_json;filename=base.filename;Cursor=base.Cursor;MODE=base.MODE
PROTOCOL=dict(pairs=6,iters=200,panels=['public','holdout'],mode=MODE['mode'],warmups=5,
              output_offset_bytes=16,aggregation='per_case_median_of_six_paired_ratios_then_equal_case_geometric_mean',case_counts=dict(public=6,holdout=24,target_midwidth=16,unchanged_control=8))
THRESHOLDS=dict(public_without_N40_gm_min=.99,target_midwidth_gm_min=1.20,
                unchanged_control_gm_min=.99,fresh_holdout_gm_min=1.05,
                persistent_delay_fraction_max=.10,cold_dynamic_required=True)
SPEC_REL='data/holdout-specifications.json';GENERATOR_REL='validation/fresh_midwidth_data.py'
SOURCES={'current_control':'d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc',
         'midwidth_tile256_window':'6245584202bb8fa07585845bd359c83c3ea10de93d7c6e6a68b7cb0f3c3dc896'}
EXTERNAL_INPUTS=('tools/new-account/p2_new_common.py','tools/new-account/dcu-run-new')


def closed_holdout():
    for path in (ROUND/'acceptance-freeze.json',ROUND/'data/holdout'):
        require(not path.exists() and not path.is_symlink(),'exclusive freeze must precede any fresh holdout directory')
    data=ROUND/'data';tuning=data/'tuning'
    require(data.is_dir() and not data.is_symlink() and data.resolve()==data.absolute(),'unsafe/missing round data directory')
    require(tuning.is_dir() and not tuning.is_symlink() and tuning.resolve()==tuning.absolute(),'unsafe/missing exposed tuning directory')
    require(all(p.parent==tuning for p in data.rglob('*.bin')),'data blob exists outside exposed tuning panel')


def external_inputs():
    return {rel:sha(regular_bytes(P2/rel,'new-account tool dependency')) for rel in EXTERNAL_INPUTS}


def check_frozen_inputs(f):
    required=set(input_paths('midwidth_tile256_window'))
    require(isinstance(f['inputs'],dict) and required<=set(f['inputs']),'freeze omitted required source/spec/tool/input paths')
    for rel,digest in f['inputs'].items():
        parsed=PurePosixPath(rel)
        require(isinstance(rel,str) and not parsed.is_absolute() and '..' not in parsed.parts and str(parsed)==rel and '\\' not in rel,'unsafe frozen input path')
        require(sha(regular_bytes(ROUND.joinpath(*parsed.parts),'frozen input'))==hash_value(digest,'frozen input digest'),'frozen input changed: '+rel)
    same(f['external_inputs'],external_inputs(),'frozen external new-account tool dependencies')



def final_environment():
    remote,remote_root,scripts=base.trusted_environment()
    library=base.string_expr(base.assignment(P2/'tools/new-account/p2_new_common.py','REMOTE_LIBRARY'),{})
    setup=base.string_expr(base.assignment(ROUND/'tools/research_new.py','REMOTE_SETUP'),{'REMOTE_LIBRARY':library})
    scripts['measure']=base.string_expr(base.assignment(ROUND/'tools/qualify_final_new.py','script','measure'),{'REMOTE_SETUP':setup})
    # Final build body remains byte-identical to the real screening build body.
    final_build=base.string_expr(base.assignment(ROUND/'tools/qualify_final_new.py','script','build'),{'REMOTE_SETUP':setup})
    require(final_build==scripts['build'],'final and screen build script bodies differ')
    return remote,remote_root,scripts


def specifications(control_sha):
    raw=regular_bytes(ROUND/SPEC_REL,'fresh holdout specification');spec=strict_json(raw.decode())
    require(spec['schema']=='window_midwidth_r5_holdout_specifications_v1' and spec['panel']=='holdout' and spec['baseline_source_sha256']==control_sha,'spec panel/control differs')
    generator_raw=regular_bytes(ROUND/GENERATOR_REL,'fresh holdout generator')
    require(spec['generator_sha256']==sha(generator_raw),'generator differs from declared spec')
    cases=spec['cases']
    require(isinstance(cases,list) and len(cases)==24 and len({filename(c['file']) for c in cases})==24
            and len({c['id'] for c in cases})==24,'fresh spec must contain24 unique cases')
    require(sum(c['group']=='target_midwidth' for c in cases)==16 and sum(c['group']=='unchanged_control' for c in cases)==8,
            'fresh spec group inventory differs16+8')
    seeds=[]
    for c in cases:
        require(c['panel']=='holdout' and c['group'] in ('target_midwidth','unchanged_control'),'invalid spec panel/group')
        require(all(type(c[k]) is int and 0<c[k]<=2147483647 for k in ('M','K','N')),'invalid fresh spec shape')
        require(type(c['seed']) is int and c['seed']>0,'invalid fresh spec seed');seeds.append(c['seed'])
        require(all(type(c[k]) is int and c[k]>0 for k in ('columns_seed','values_seed','dense_seed')),'invalid derived RNG seeds')
        is_mid=32<=c['M']<=512 and 256<c['N']<512 and c['N']%4==0
        require(is_mid==(c['group']=='target_midwidth'),'fresh case group inconsistent with changed dispatch')
    require(len(set(seeds))==24,'fresh spec seeds repeat')
    old=read_json(ROUND/'data/tuning/manifest.json','exposed tuning')['cases']
    require(not set(seeds)&{c['seed'] for c in old},'fresh spec reuses exposed seed')
    return raw,spec,generator_raw


def input_paths(candidate):
    rels={'control/solution_template.hip','candidates/'+candidate+'.hip',SPEC_REL,GENERATOR_REL,
          'initial-state.json','reference-manifest.json','data/tuning/manifest.json',
          'reviews/analyze_screen.py','reviews/analyze_final.py','tools/freeze_midwidth.py'}
    for folder in ('tools','validation'):
        rels.update(str(p.relative_to(ROUND)) for p in (ROUND/folder).glob('*') if p.suffix in ('.py','.hip','.json') and p.is_file())
    rels.update(str(p.relative_to(ROUND)) for p in (ROUND/'reviews').glob('analyze*.py') if p.is_file())
    tuning=read_json(ROUND/'data/tuning/manifest.json','exposed tuning inventory')
    rels.update('data/tuning/'+filename(e['file']) for e in tuning['cases'])
    rels.update(('reviews/midwidth-source-proof.json','reviews/midwidth-source-review.md',
                 'reviews/midwidth-screen-independent.json','reviews/midwidth-generator-spec-preflight.json'))
    if (ROUND/'auxiliary-protocol.json').is_file():rels.add('auxiliary-protocol.json')
    return sorted(rels)


def pre_freeze(candidate,build_log,screen_log):
    require(isinstance(candidate,str) and re.fullmatch('[a-zA-Z0-9_]+',candidate) and candidate!='current_control','invalid candidate')
    require(candidate=='midwidth_tile256_window','only the reviewed midwidth candidate can freeze in this round')
    closed_holdout()
    context=base.load_screen_context(['current_control',candidate])
    same(context['sources'],SOURCES,'reviewed d429/62455 source identities')
    source_review=base.analyze(screen_log,build_log)
    require(source_review['parser_pass'] is True and source_review['source_sha256']==context['sources'],'actual screen/build evidence differs')
    same({k:source_review[k] for k in ('pairs','iterations','process_count','row_count','precheck_count','postcheck_count')},
         dict(pairs=2,iterations=200,process_count=4,row_count=384,precheck_count=384,postcheck_count=384),'complete actual screening inventory')
    target=source_review['panels']['midwidth_aligned_target'];public=source_review['panels']['public_without_N40']
    require(target['case_count']==32 and target['equal_case_geometric_mean']>=THRESHOLDS['target_midwidth_gm_min'],
            'screen target inventory/gain does not justify final measurement')
    require(public['case_count']==5 and public['equal_case_geometric_mean']>=THRESHOLDS['public_without_N40_gm_min'],
            'screen public5 regression must be resolved before freeze')
    require(not any(c['delay_over_10_percent_all_pairs'] for c in source_review['cases'].values()),
            'screen contains sustained >10% case regression')
    proof=read_json(ROUND/'reviews/midwidth-source-proof.json','reviewed source boundary')
    require(proof['control_sha256']==SOURCES['current_control'] and proof['candidate_sha256']==SOURCES[candidate]
            and all(proof[k] is True for k in ('device_prefix_bytes_identical','fused_mask_suffix_bytes_identical','single_insertion_host_only')),
            'missing host-only source boundary review')
    spec_raw,spec,generator_raw=specifications(context['sources']['current_control'])
    remote,remote_root,scripts=final_environment()
    paths=input_paths(candidate)
    inputs={p:sha(regular_bytes(ROUND/p,'freeze input')) for p in paths}
    receipts=source_review['receipts']
    evidence={}
    for kind,path in [('screen',Path(screen_log).absolute()),('build',Path(build_log).absolute())]:
        require(path.is_relative_to(ROUND/'logs') and path.name=='run.log','freeze evidence must belong to this round logs')
        evidence[kind]=str(path.relative_to(ROUND))
        for name in ('run.log','command.sh','command.json','exit-code.txt'):
            p=path.parent/name;inputs[str(p.relative_to(ROUND))]=sha(regular_bytes(p,'completed '+kind+' bundle'))
    protected=base.reference_document()
    return dict(schema='window_midwidth_r5_acceptance_freeze_v1',frozen=True,round=ROUND.name,
        created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        candidates=context['sources'],binaries={v:r['binary_sha256'] for v,r in receipts.items()},
        official_binaries={v:r['official_sha256'] for v,r in receipts.items()},
        flags_sha256={v:r['flags_sha256'] for v,r in receipts.items()},
        compile_flags_sha256=next(iter(receipts.values()))['compile_flags_sha256'],
        matched_cmake_sha256=next(iter(receipts.values()))['cmake_sha256'],
        validator_sha256=context['validator']['sha256'],fixture_spec_sha256=sha(spec_raw),generator_sha256=sha(generator_raw),
        protected_reference_sha256=protected['manifest_sha256'],inputs=inputs,external_inputs=external_inputs(),
        protocol=PROTOCOL,acceptance=THRESHOLDS,
        final_measure_tool='tools/qualify_final_new.py',
        command_script_sha256={k:sha(v.encode()) for k,v in scripts.items()},
        evidence=evidence,screen_result=dict(target_midwidth_gm=source_review['panels']['midwidth_aligned_target']['equal_case_geometric_mean'],
            public5_gm=source_review['panels']['public_without_N40']['equal_case_geometric_mean'],
            accepted_for_final_measurement_only=True),
        groups=dict(target_midwidth=[c['file'] for c in spec['cases'] if c['group']=='target_midwidth'],
                    unchanged_control=[c['file'] for c in spec['cases'] if c['group']=='unchanged_control']),
        additional_required_gates=['official18plus6','static_dynamic_offset_stream','new_path_numerics',
            'cold_first_call','same_address_dynamic','per_case_regression_disposition','root_final_decision'],
        limitations=['N40 raw timing is retained separately and excluded from the conservative public5 threshold.',
            'Old90 inputs are exposed tuning; hold24 generated only after this immutable freeze.',
            'Passing these thresholds cannot establish competition rank, hidden-score gain or award probability.'])


def load_final_context():
    freeze_raw=regular_bytes(ROUND/'acceptance-freeze.json','immutable acceptance freeze');f=strict_json(freeze_raw.decode())
    require(f['frozen'] is True and f['round']==ROUND.name and f['schema']=='window_midwidth_r5_acceptance_freeze_v1','wrong freeze identity')
    same(f['protocol'],PROTOCOL,'frozen protocol');same(f['acceptance'],THRESHOLDS,'frozen threshold rules')
    sources=f['candidates'];require(isinstance(sources,dict) and len(sources)==2 and 'current_control' in sources,'freeze must name control+candidate')
    versions=['current_control']+[v for v in sources if v!='current_control']
    require(all(isinstance(v,str) and re.fullmatch('[a-zA-Z0-9_]+',v) for v in versions),'unsafe frozen candidate')
    context=base.load_screen_context(versions)
    same(context['sources'],sources,'actual frozen sources')
    same(sources,SOURCES,'reviewed frozen d429/62455 identities')
    check_frozen_inputs(f)
    spec_raw,spec,generator_raw=specifications(sources['current_control'])
    require(f['fixture_spec_sha256']==sha(spec_raw) and f['generator_sha256']==sha(generator_raw)
            and f['validator_sha256']==context['validator']['sha256']
            and f['protected_reference_sha256']==context['manifest_sha256'],'frozen spec/generator/validator/protection differs')
    remote,remote_root,scripts=final_environment()
    same(f['command_script_sha256'],{k:sha(v.encode()) for k,v in scripts.items()},'frozen actual tool scripts')
    require(f['final_measure_tool']=='tools/qualify_final_new.py','incorrect frozen final tool')
    for field in ('binaries','official_binaries','flags_sha256'):
        keys(f[field],versions,'freeze '+field)
        for v in f[field].values():hash_value(v,'frozen '+field)
    for field in ('compile_flags_sha256','matched_cmake_sha256'):hash_value(f[field],'frozen '+field)
    manifest_raw=regular_bytes(ROUND/'data/holdout/manifest.json','fresh holdout manifest');manifest=strict_json(manifest_raw.decode())
    require(manifest['schema']=='window_midwidth_r5_holdout_manifest_v1' and manifest['panel']=='holdout' and manifest['data_only'] is True and manifest['measured_on_GPU'] is False,'fresh manifest provenance differs')
    require(manifest['case_count']==24 and manifest['groups']=={'target_midwidth':16,'unchanged_control':8}
            and manifest['baseline_source_sha256']==sources['current_control'],'fresh manifest scope/control differs')
    require(manifest['generator_sha256']==sha(generator_raw) and manifest['frozen_specifications_sha256']==sha(spec_raw),'manifest spec/generator mismatch')
    same(manifest['acceptance_freeze'],dict(sha256=sha(freeze_raw),path='acceptance-freeze.json'),'manifest pre-generation freeze receipt')
    entries=manifest['cases'];require(isinstance(entries,list) and len(entries)==24,'fresh manifest must contain24 cases')
    cases=[c for c in context['cases'] if c['panel']=='public'];metadata={c['relative']:context['metadata'][c['relative']] for c in cases};groups={}
    old_hashes={e['sha256'] for e in context['cases']}
    for e in context['cases']:
        if e['panel']=='public':groups[e['file']]='public'
    for entry,spec_case in zip(entries,spec['cases']):
        same({k:entry[k] for k in spec_case},spec_case,'generated manifest versus predeclared spec/order')
        require(entry['sha256'] not in old_hashes,'fresh input overlaps old exposed/public content')
        shape=base.dataset(ROUND/'data/holdout'/filename(entry['file']),entry['sha256'],entry)
        rel='experiments/'+ROUND.name+'/data/holdout/'+entry['file']
        cases.append(dict(panel='holdout',file=entry['file'],sha256=entry['sha256'],relative=rel));metadata[rel]=shape;groups[entry['file']]=entry['group']
    require(len(cases)==30 and len({c['file'] for c in cases})==30 and len({c['sha256'] for c in cases})==30,'duplicate/incomplete final inventory')
    hold_dir=ROUND/'data/holdout'
    require({p.name for p in hold_dir.iterdir()}=={c['file'] for c in entries}|{'manifest.json'},'extra/missing fresh panel files')
    require(type(manifest['total_bytes']) is int and manifest['total_bytes']==sum(e['bytes'] for e in entries)==spec['expected_total_bytes'],
            'fresh panel total bytes differs from frozen specification')
    same(f['groups'],{g:[c['file'] for c in spec['cases'] if c['group']==g] for g in ('target_midwidth','unchanged_control')},'frozen group membership')
    context.update(scope='final_acceptance',rounds=6,iters=200,panels=['public','holdout'],frozen=f,
        freeze_raw=freeze_raw,freeze_sha256=sha(freeze_raw),cases=cases,metadata=metadata,groups=groups,
        scripts=scripts,manifest_hashes=dict(holdout=sha(manifest_raw),specification=sha(spec_raw)),
        freshness=dict(scope='new_predeclared_frozen_holdout',actual_fresh_holdout_reviewed=True,
            fresh_holdout_cases=24,target_midwidth_cases=16,unchanged_control_cases=8,old90_all_exposed=True))
    return context


def local_post_record(context):
    """Deterministic identity receipt after load_final_context rechecks local bytes."""
    return dict(schema='window_midwidth_r5_local_post_identity_v1',round=ROUND.name,
        freeze_sha256=context['freeze_sha256'],source_sha256=context['sources'],
        validator_sha256=context['validator']['sha256'],
        protected_manifest_sha256=context['manifest_sha256'],
        frozen_input_count=len(context['frozen']['inputs']),
        frozen_input_sha256=context['frozen']['inputs'],
        external_input_sha256=context['frozen']['external_inputs'],
        data_manifest_sha256=context['manifest_hashes'],cases=context['cases'],
        command_script_sha256={k:sha(v.encode()) for k,v in context['scripts'].items()})


def paired_reports(rows,context):
    reports,_=base.paired_reports(rows,context);panels={}
    groups={
        'public':[c for c in context['cases'] if c['panel']=='public'],
        'public_without_N40':[c for c in context['cases'] if c['panel']=='public' and context['metadata'][c['relative']]['N']!=40],
        'public_N40_unchanged':[c for c in context['cases'] if c['panel']=='public' and context['metadata'][c['relative']]['N']==40],
        'holdout':[c for c in context['cases'] if c['panel']=='holdout'],
        'target_midwidth':[c for c in context['cases'] if context['groups'][c['file']]=='target_midwidth'],
        'unchanged_control':[c for c in context['cases'] if context['groups'][c['file']]=='unchanged_control'],
    }
    minimums=dict(public_without_N40='public_without_N40_gm_min',holdout='fresh_holdout_gm_min',
                  target_midwidth='target_midwidth_gm_min',unchanged_control='unchanged_control_gm_min')
    for label,cases in groups.items():
        require(cases,'empty final group '+label)
        value=base.gm([reports[c['file']]['median_of_paired_ratios'] for c in cases])
        raw_pair_gm=base.gm([reports[c['file']]['paired_ratio_geometric_mean'] for c in cases])
        threshold=THRESHOLDS[minimums[label]] if label in minimums else None
        worst=max(cases,key=lambda c:reports[c['file']]['median_delay_percent'])['file']
        panels[label]=dict(case_count=len(cases),case_files=[c['file'] for c in cases],equal_case_geometric_mean=value,
            latency_delay_percent=100*(1/value-1),aggregation=PROTOCOL['aggregation'],
            median_ratio_equal_case_geometric_mean=value,raw_pair_ratio_equal_case_geometric_mean=raw_pair_gm,minimum=threshold,threshold_met=value>=threshold if threshold is not None else None,
            per_pair=[dict(pair=p,order='AB' if p%2==0 else 'BA',equal_case_geometric_mean=base.gm([reports[c['file']]['pairs'][p]['control_over_candidate_ratio'] for c in cases])) for p in range(6)],
            worst_case=worst,worst_median_latency_delay_percent=reports[worst]['median_delay_percent'],
            worst_geometric_latency_delay_percent=reports[worst]['geometric_latency_delay_percent'])
    return reports,panels


def review_measure(evidence,receipts,context):
    cursor=Cursor(evidence['lines']);payload=base.expected_payload(context,'measure')
    same(cursor.json('QUALIFICATION_PLAN'),{k:payload[k] for k in ('versions','sources','rounds','iters','panels','cases','scope')},'measurement plan/command binding')
    rows={};prechecks={};postchecks={};reference_metrics={};inventory=[]
    for pair in range(context['rounds']):
        order=context['versions'] if pair%2==0 else list(reversed(context['versions']))
        for position,version in enumerate(order):
            same(cursor.json('QUALIFY_PROCESS_BEGIN'),dict(pair=pair,version=version,order=position,receipt=receipts[version]),'AB/BA process/receipt identity')
            command=['timeout','1800',context['remote']+'/versions/'+version+'/matched_bench-build/matched_bench',str(context['iters'])]
            command += [context['remote_root']+'/'+c['relative'] for c in context['cases']]
            same(cursor.json('COMMAND'),command,'actual matched argv')
            same(cursor.json('MATCHED_MODE'),MODE,'matched stream/offset/warmups/no naive timing')
            for case in context['cases']:
                path=context['remote_root']+'/'+case['relative']
                pre=cursor.json('MATCHED_PRECHECK');keys(pre,('file','pass'),'original precheck')
                require(pre['file']==path and pre['pass'] is True,'original correctness PRE failed/mismatched')
                post=cursor.json('MATCHED_POSTCHECK')
                keys(post,('file','finite','guards','max_error','reference_norm','tolerance','pass'),'postcheck')
                require(post['file']==path and all(post[k] is True for k in ('finite','guards','pass')),'POST finite/guards/pass failed')
                error=number(post['max_error'],'POST error');norm=number(post['reference_norm'],'POST norm')
                tolerance=number(post['tolerance'],'POST tolerance',positive=True)
                require(math.isclose(tolerance,1e-3+1e-4*norm,rel_tol=1e-11,abs_tol=5e-16) and error<=tolerance,'original global tolerance mismatch/failure')
                immutable=dict(reference_norm=norm,tolerance=tolerance)
                if case['file'] in reference_metrics:same(immutable,reference_metrics[case['file']],'input reference across versions/pairs')
                else:reference_metrics[case['file']]=immutable
                shape=context['metadata'][case['relative']]
                if shape['nnz']==0:require(norm==0 and tolerance==.001,'zero nnz reference mismatch')
                row=cursor.json('PRECISION')
                keys(row,('file','iters','candidate_ms','baseline_ms','speedup','gflops','mode'),'timing observation')
                same({k:row[k] for k in ('file','iters','baseline_ms','speedup','mode')},
                     dict(file=path,iters=context['iters'],baseline_ms=None,speedup=None,mode=MODE['mode']),'timing case/iters/scope')
                duration=number(row['candidate_ms'],'event duration',positive=True)
                throughput=number(row['gflops'],'throughput')
                require(math.isclose(throughput,2*shape['nnz']*shape['N']/(duration*1e6),rel_tol=2e-11,abs_tol=1e-12),'GFLOPs inconsistent with actual input/duration')
                key=(pair,version,case['file']);require(key not in rows,'duplicate timing record')
                rows[key]=row;prechecks[key]=pre;postchecks[key]=post
            cursor.exact('MATCHED_ALL_DATASETS_PASSED')
            same(cursor.json('QUALIFY_PROCESS_END'),dict(pair=pair,version=version,exit_code=0),'process exit inventory')
            inventory.append(dict(pair=pair,version=version,order=position,exit_code=0))
    identities={}
    for version in context['versions']:
        post=cursor.json('FINAL_POST_IDENTITY')
        expected={k:receipts[version][k] for k in ('version','source_sha256','official_sha256','binary_sha256','validator_sha256','flags_sha256','compile_flags_sha256','cmake_sha256')}
        expected.update(official_copies_identical=True,wrapper_links_identical=True)
        same(post,expected,'complete post-run source/ELF/validator/flags/CMake/copy/link identity')
        identities[version]=post
    same(cursor.json('FINAL_POST_FIXTURES'),context['cases'],'all final input post-run identities')
    same(cursor.json('FINAL_POST_FREEZE'),dict(sha256=context['freeze_sha256'],bytes_identical=True),'immutable freeze post-run identity')
    same(cursor.json('FINAL_POST_PROTECTED'),dict(manifest_sha256=context['manifest_sha256'],unchanged=True),'protected reference post-run identity')
    cursor.exact('QUALIFICATION_PASS');require(cursor.index==len(cursor.lines),'extra/trailing records after PASS')
    expected=6*2*30
    require(len(inventory)==12 and len(rows)==len(prechecks)==len(postchecks)==expected,'expected12processes/360 PRE+POST+timings')
    cases,panels=paired_reports(rows,context)
    return dict(inventory=inventory,row_count=len(rows),precheck_count=len(prechecks),postcheck_count=len(postchecks),
        cases=cases,panels=panels,post_run_identities=identities,regression_review_required=any(c['delay_over_10_percent_pairs'] for c in cases.values()),
        raw_rows=[dict(pair=p,version=v,**row,precheck=prechecks[(p,v,name)],postcheck=postchecks[(p,v,name)]) for (p,v,name),row in rows.items()])



def analyze(log,build_log=None):
    context=load_final_context()
    declared=base.load_payload(log)
    require(declared.get('scope')=='final_acceptance','final parser rejects screening evidence')
    require(build_log is not None,'explicit original frozen matched build bundle is required')
    build=base.bundle(build_log,'build',context);receipts=base.build_receipts(build,context)
    frozen=context['frozen']
    same({v:r['official_sha256'] for v,r in receipts.items()},frozen['official_binaries'],'frozen official ELF identities')
    same(str(Path(build_log).absolute().relative_to(ROUND)),frozen['evidence']['build'],'original build log selected by freeze')
    measure=base.bundle(log,'measure',context);result=review_measure(measure,receipts,context)
    # Reject local drift that occurs while the raw log is being reviewed.
    check_frozen_inputs(frozen)
    require(sha(regular_bytes(ROUND/'acceptance-freeze.json','freeze after review'))==context['freeze_sha256'],'freeze changed during review')
    local_post_path=Path(log).absolute().parent/'local-post-identity.json'
    local_post_raw=regular_bytes(local_post_path,'required local post-run identity receipt')
    same(strict_json(local_post_raw.decode()),local_post_record(context),'local post-run frozen input/dataset identity')
    thresholds_met=all(p['threshold_met'] for p in result['panels'].values() if p['threshold_met'] is not None)
    sustained=[name for name,case in result['cases'].items() if case['delay_over_10_percent_all_pairs']]
    return dict(schema='window_midwidth_r5_final_review_v1',parser_pass=True,
        status='FINAL_MATCHED_EVIDENCE_PASS',scope='final_acceptance',evidence_kind='saved_runner_logs',
        actual_GPU_validation_claim='Complete supplied runner command/output bundles reviewed; no independent live device rehash.',
        final_acceptance_decision=False,all_delivery_gates_complete=False,versions=context['versions'],
        source_sha256=context['sources'],validator_sha256=context['validator']['sha256'],
        protected_manifest_sha256=context['manifest_sha256'],freeze_sha256=context['freeze_sha256'],
        frozen_input_count=len(frozen['inputs']),external_input_sha256=frozen['external_inputs'],
        data_manifest_sha256=context['manifest_hashes'],freshness=context['freshness'],
        iterations=200,pairs=6,process_count=12,primary_aggregation=PROTOCOL['aggregation'],parser_sha256=sha(regular_bytes(Path(__file__).absolute(),'final parser source')),
        base_parser_sha256=sha(regular_bytes(ROUND/'reviews/analyze_screen.py','base parser source')),
        tool_sha256=sha(regular_bytes(ROUND/'tools/qualify_final_new.py','final qualification tool')),
        command_script_sha256={k:sha(v.encode()) for k,v in context['scripts'].items()},
        receipts=receipts,build_evidence={k:v for k,v in build.items() if k!='lines'},
        measure_evidence={k:v for k,v in measure.items() if k!='lines'},
        local_post_identity=dict(path=str(local_post_path),sha256=sha(local_post_raw),verified=True),**result,
        numerical_thresholds_met=thresholds_met,sustained_gt10_percent_cases=sustained,
        matched_measurement_eligible_for_root_review=thresholds_met and not sustained,
        outstanding_required_gates=frozen['additional_required_gates'],
        limitations=[
            'Parser PASS means complete and identity-bound measurement evidence, not a promotion decision.',
            'Official18+6, extended static/dynamic/offset/stream, cold/dynamic auxiliary and runtime/Pod reviews remain separate.',
            'N40 is retained in raw public6 and reviewed separately; public5 threshold excludes its unchanged arithmetic.',
            'Every adverse case/pair must be dispositioned; no hidden-test weights, rank or award probability are inferred.',
            'The primary estimator was fixed before fresh data generation: per-case median of all six paired ratios, then equal-case GM; every pair and raw-pair GM remains reported.',
            'Six AB/BA pairs cannot prove a hardware ceiling or arbitrary finite-input correctness.'])


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('log',type=Path)
    p.add_argument('--build-log',type=Path,required=True);p.add_argument('--out',type=Path);args=p.parse_args(argv)
    try:
        result=analyze(args.log,args.build_log)
    except (Rejected,OSError,ValueError,KeyError,TypeError,IndexError,SyntaxError,OverflowError,ZeroDivisionError,struct.error) as error:
        result=dict(schema='window_midwidth_r5_final_review_v1',parser_pass=False,status='FINAL_MATCHED_EVIDENCE_FAIL',
                    evidence_kind='incomplete_or_rejected_runner_logs',actual_GPU_validation_claim=False,
                    final_acceptance_decision=False,all_delivery_gates_complete=False,error=str(error))
    output=json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
    if args.out:
        require(not args.out.is_symlink(),'review output is a symlink')
        if args.out.exists():require(args.out.read_text()==output,'refusing to overwrite changed review evidence')
        else:
            with args.out.open('x') as stream:stream.write(output)
    print(output,end='');return 0 if result['parser_pass'] else 1


if __name__=='__main__':sys.exit(main())
