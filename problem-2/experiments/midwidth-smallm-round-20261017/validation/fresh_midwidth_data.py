#!/usr/bin/env python3
"""Frozen, independently generated small-M midwidth holdout; never official data.

--freeze-specs writes specifications only. Actual binary generation requires an
existing, matching immutable acceptance-freeze with source/build/protocol IDs.
The same source/spec/freeze can regenerate bytes remotely for comparison.
"""
import argparse
from array import array
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import struct
import sys

ROUND=Path(__file__).resolve().parents[1]
DATA=ROUND/'data'
SPEC=DATA/'holdout-specifications.json'
CONTROL_SHA='d429c2634b07251ef19c70bd63a21531747ac7d10024f625937c112065b77acc'
MIDWIDTH_SHA='8feea640aeb47e17352533c44b702ffee622d4fc62e6eb7c2430626f7e10aa95'
MASK64=(1<<64)-1

def sha(data):return hashlib.sha256(data).hexdigest()

class StableRNG:
    def __init__(self,seed):
        self.state=seed&MASK64
        if not self.state:raise ValueError('zero RNG state')
    def u64(self):
        x=self.state;x^=x>>12;x^=(x<<25)&MASK64;x^=x>>27
        self.state=x&MASK64
        return (self.state*2685821657736338717)&MASK64
    def bounded(self,n):
        if n<=0:raise ValueError('invalid RNG population')
        limit=(1<<64)-(1<<64)%n
        while True:
            value=self.u64()
            if value<limit:return value%n
    def signed(self):
        # Integer numerator / power-of-two denominator is already exactly fp32.
        # No decimal threshold, libm, Python random or binary64->fp32 rounding.
        numerator=(self.u64()>>40)-(1<<23)
        if abs(numerator)<1<<15:numerator=(1<<15) if numerator>=0 else -(1<<15)
        return numerator/float(1<<24)
    def sample(self,population,count):
        if not 0<=count<=population:raise ValueError('sample bounds')
        remap={};result=[]
        for i in range(count):
            j=i+self.bounded(population-i)
            result.append(remap.get(j,j));remap[j]=remap.get(i,i)
        return result

def le_bytes(values):
    if values.itemsize!=4:raise ValueError('32-bit arrays required')
    if sys.byteorder!='little':
        values=array(values.typecode,values);values.byteswap()
    return values.tobytes()

def definitions():
    # Parameters are fixed before any new blob or new latency is observed.
    target=[
        (33,127,260,'uniform',dict(degree=17,order='sorted')),
        (65,263,264,'uniform',dict(degree=37,order='unsorted')),
        (127,521,280,'repeated',dict(degree=653,order='unsorted')),
        (193,1031,288,'block',dict(degree=48,block_width=64,block_rows=16,order='sorted')),
        (257,263,300,'mixed',dict(degrees=[0,1,4,17,67],order='unsorted')),
        (383,521,316,'longtail',dict(short_degree=7,long_degree=617,heavy_rows=19,order='unsorted')),
        (511,1031,320,'uniform',dict(degree=103,order='sorted')),
        (512,2053,336,'uniform',dict(degree=205,order='unsorted')),
        (257,127,352,'repeated',dict(degree=257,order='sorted')),
        (383,263,372,'block',dict(degree=48,block_width=64,block_rows=32,order='unsorted')),
        (511,521,384,'longtail',dict(short_degree=13,long_degree=701,heavy_rows=25,order='unsorted')),
        (65,1031,416,'uniform',dict(degree=516,order='sorted')),
        (257,2053,448,'uniform',dict(degree=617,order='unsorted')),
        (512,1031,472,'uniform',dict(degree=83,order='unsorted')),
        (511,2053,480,'uniform',dict(degree=41,order='unsorted')),
        (33,521,508,'emptytail',dict(degree=64,empty_tail_rows=9,order='sorted')),
    ]
    unchanged=[
        (513,263,260,'uniform',dict(degree=37,order='unsorted')),
        (769,521,320,'uniform',dict(degree=103,order='sorted')),
        (1025,1031,384,'longtail',dict(short_degree=13,long_degree=701,heavy_rows=51,order='unsorted')),
        (4097,2053,480,'uniform',dict(degree=41,order='unsorted')),
        (193,263,40,'uniform',dict(degree=13,order='unsorted')),
        (65,127,127,'mixed',dict(degrees=[0,1,3,7,31],order='unsorted')),
        (193,2053,512,'uniform',dict(degree=103,order='sorted')),
        (33,127,777,'isolated',dict(short_degree=3,long_degree=4099,heavy_row=29,order='unsorted')),
    ]
    result=[]
    for group,items in [('target_midwidth',target),('unchanged_control',unchanged)]:
        for M,K,N,pattern,parameters in items:
            number=len(result)+1;seed=20261017400+number
            name='smh%02d_n%d_%s'%(number,N,pattern)
            result.append(dict(id=name,file=name+'.bin',panel='holdout',group=group,
                M=M,K=K,N=N,pattern=pattern,parameters=parameters,seed=seed,
                columns_seed=seed^0x5D1353A7,values_seed=seed^0x21C839B5,dense_seed=seed^0x73E40D19))
    return result

def degrees_for(spec):
    M=spec['M'];p=spec['parameters'];pattern=spec['pattern']
    if pattern in ('uniform','repeated','block'):return [p['degree']]*M
    if pattern=='mixed':return [p['degrees'][r%len(p['degrees'])] for r in range(M)]
    if pattern=='emptytail':
        tail=p['empty_tail_rows']
        if not 0<tail<M:raise ValueError('invalid empty tail length')
        return [p['degree']]*(M-tail)+[0]*tail
    out=[p['short_degree']]*M
    if pattern=='longtail':out[:p['heavy_rows']]=[p['long_degree']]*p['heavy_rows']
    elif pattern=='isolated':out[p['heavy_row']]=p['long_degree']
    else:raise ValueError('unsupported pattern '+pattern)
    return out

def expected_size(spec):
    return 40+4*(spec['M']+1)+8*sum(degrees_for(spec))+4*spec['K']*spec['N']

def frozen_document():
    cases=definitions()
    return dict(schema='smallm_midwidth_r4_holdout_specifications_v1',panel='holdout',generator_sha256=sha(Path(__file__).read_bytes()),
        baseline_source_sha256=CONTROL_SHA,
        expected_candidate_source_sha256=MIDWIDTH_SHA,
        candidate_key='midwidth_tile256_smallm',
        target_dispatch='M<=512 and 256<N<512 and N%4==0; benchmark B/C addresses aligned to16B',
        format='little-endian NSSP-v1: int32 magic/version; int64 M,K,N,nnz; int32 rp/ci; fp32 values/B',
        rng='xorshift64* shifts12,25,27 multiplier2685821657736338717; rejection bounded; partial Fisher-Yates; signed integer numerator from high24 bits divided by 2^24, magnitudes clamped to 2^-9; each value exactly fp32',
        freshness='Seeds 20261017401..424; all66 R3 inputs are exposed tuning only; no fresh blob before this round immutable source/build/protocol freeze',
        groups=dict(target_midwidth=16,unchanged_control=8),case_count=24,
        data_only=True,measured_on_GPU=False,
        reference='Finite fp32 inputs; explicit original-p binary64 CPU spot sums; full output check belongs to real-card validator',
        holdout_policy='No .bin generation before acceptance-freeze binds actual candidate/control/ELF/flags, this generator/spec and timing protocol',
        scope='Independent research distribution; no hidden-test weights or award/rank claims',
        expected_total_bytes=sum(expected_size(s) for s in cases),cases=cases)

def exclusive_json(path,value):
    with path.open('x',encoding='utf-8') as f:
        json.dump(value,f,indent=2,sort_keys=True,ensure_ascii=False);f.write('\n')

def read_specs():
    if SPEC.is_symlink() or not SPEC.is_file():raise ValueError('freeze specifications first')
    document=json.loads(SPEC.read_text())
    if document!=frozen_document():raise ValueError('frozen specification/generator drift')
    return document

def acceptance_receipt(path):
    if path is None:raise ValueError('holdout remains closed: --acceptance-freeze is mandatory')
    if path.is_symlink() or not path.is_file():raise ValueError('unsafe/missing acceptance freeze')
    path=path.resolve()
    if path!=ROUND/'acceptance-freeze.json':raise ValueError('acceptance freeze must be this round acceptance-freeze.json')
    content=path.read_bytes();frozen=json.loads(content)
    if frozen.get('frozen') is not True or frozen.get('round')!=ROUND.name or frozen.get('schema')!='smallm_midwidth_r4_acceptance_freeze_v1':
        raise ValueError('unfrozen/wrong round')
    if frozen.get('candidates')!={'current_control':CONTROL_SHA,'midwidth_tile256_smallm':MIDWIDTH_SHA}:
        raise ValueError('frozen source identities differ')
    protocol=dict(pairs=6,iters=200,panels=['public','holdout'],mode='matched_ns_only_event_v1',
        warmups=5,output_offset_bytes=16,case_counts=dict(public=6,holdout=24,target_midwidth=16,unchanged_control=8),
        aggregation='per_case_median_of_six_paired_ratios_then_equal_case_geometric_mean')
    if frozen.get('protocol')!=protocol:raise ValueError('frozen timing protocol differs')
    thresholds=dict(public_without_N40_gm_min=.99,target_midwidth_gm_min=1.20,
        unchanged_control_gm_min=.99,fresh_holdout_gm_min=1.05,
        persistent_delay_fraction_max=.10,cold_dynamic_required=True)
    if frozen.get('acceptance')!=thresholds:raise ValueError('frozen acceptance thresholds differ')
    for key in ('binaries','official_binaries','flags_sha256'):
        identities=frozen.get(key)
        if not isinstance(identities,dict) or set(identities)!=set(frozen['candidates']):
            raise ValueError('source/build identity inventory missing: '+key)
        for value in identities.values():
            if not isinstance(value,str) or len(value)!=64 or any(c not in '0123456789abcdef' for c in value):
                raise ValueError('invalid frozen build identity: '+key)
    expected={'validation/fresh_midwidth_data.py':sha(Path(__file__).read_bytes()),
              'data/holdout-specifications.json':sha(SPEC.read_bytes()),
              'control/solution_template.hip':CONTROL_SHA,
              'candidates/midwidth_tile256_smallm.hip':MIDWIDTH_SHA}
    if not isinstance(frozen.get('inputs'),dict) or any(frozen['inputs'].get(k)!=v for k,v in expected.items()):
        raise ValueError('freeze does not bind exact generator and specification bytes')
    if frozen.get('fixture_spec_sha256')!=expected['data/holdout-specifications.json'] or frozen.get('generator_sha256')!=expected['validation/fresh_midwidth_data.py']:
        raise ValueError('top-level freeze/spec/generator mismatch')
    for rel,wanted in frozen['inputs'].items():
        if not isinstance(rel,str):raise ValueError('unsafe frozen input path')
        parsed=PurePosixPath(rel)
        if not rel or parsed.is_absolute() or '..' in parsed.parts or '\\' in rel:
            raise ValueError('unsafe frozen input path')
        actual=ROUND.joinpath(*parsed.parts)
        if actual.is_symlink() or actual.resolve()!=actual or not actual.is_file() or sha(actual.read_bytes())!=wanted:
            raise ValueError('frozen input changed: '+rel)
    return dict(path='acceptance-freeze.json',sha256=sha(content))

def encode(spec):
    columns_rng=StableRNG(spec['columns_seed']);values_rng=StableRNG(spec['values_seed']);dense_rng=StableRNG(spec['dense_seed'])
    M,K,N=spec['M'],spec['K'],spec['N'];p=spec['parameters'];pattern=spec['pattern']
    rp=array('i',[0]);ci=array('i');values=array('f');duplicates=unsorted=0
    for row,degree in enumerate(degrees_for(spec)):
        if pattern=='block':
            width=p['block_width'];start=((row//p['block_rows'])*width*3)%K
            columns=[(start+c)%K for c in columns_rng.sample(width,degree)]
        elif pattern=='repeated' or degree>K:
            columns=[columns_rng.bounded(K) for _ in range(degree)]
        else:columns=columns_rng.sample(K,degree)
        if p['order']=='sorted':columns.sort()
        elif p['order']=='unsorted':
            if len(columns)>1 and not any(a>b for a,b in zip(columns,columns[1:])):columns.reverse()
        else:raise ValueError('unknown column order')
        duplicates+=int(len(set(columns))!=len(columns))
        unsorted+=int(any(a>b for a,b in zip(columns,columns[1:])))
        ci.extend(columns);values.extend(values_rng.signed() for _ in columns);rp.append(len(ci))
    B=array('f',(dense_rng.signed() for _ in range(K*N)))
    if rp[0]!=0 or rp[-1]!=len(ci) or len(ci)!=len(values) or len(rp)!=M+1 or len(B)!=K*N:
        raise ValueError('invalid CSR/B shape')
    if list(b-a for a,b in zip(rp,rp[1:]))!=degrees_for(spec) or any(c<0 or c>=K for c in ci):
        raise ValueError('invalid CSR indices/degrees')
    if any(not math.isfinite(x) for x in values) or any(not math.isfinite(x) for x in B):raise ValueError('nonfinite input')
    if p['order']=='sorted' and unsorted:raise ValueError('invalid sorted rows')
    row_degrees=degrees_for(spec);rows={0,min(7,M-1),M-1,max(range(M),key=lambda r:row_degrees[r])}
    if pattern=='isolated':rows.add(p['heavy_row'])
    spots=[]
    for row in sorted(rows):
        for column in sorted({0,N//2,N-1}):
            result=0.0
            for pos in range(rp[row],rp[row+1]):result+=float(values[pos])*float(B[ci[pos]*N+column])
            rounded=struct.unpack('<f',struct.pack('<f',result))[0]
            if not math.isfinite(result) or not math.isfinite(rounded):raise ValueError('nonfinite CPU reference')
            spots.append(dict(row=row,column=column,double_reference=result,reference_rounded_fp32=rounded))
    pieces=[le_bytes(x) for x in (rp,ci,values,B)]
    blob=struct.pack('<iiqqqq',0x5053534E,1,M,K,N,len(ci))+b''.join(pieces)
    if len(blob)!=expected_size(spec):raise ValueError('encoded size mismatch')
    record=dict(spec,nnz=len(ci),bytes=len(blob),sha256=sha(blob),
        row_ptr_sha256=sha(pieces[0]),col_idx_sha256=sha(pieces[1]),values_sha256=sha(pieces[2]),B_sha256=sha(pieces[3]),
        allocated_B_bytes=4*K*N,allocated_C_bytes=4*M*N,logical_B_bytes=4*len(ci)*N,effective_flops=2*len(ci)*N,
        row_stats=dict(min=min(row_degrees),max=max(row_degrees),mean=sum(row_degrees)/M,
                       empty=sum(d==0 for d in row_degrees)),
        pattern_details=dict(duplicate_rows=duplicates,unsorted_rows=unsorted,column_order=p['order']),
        double_reference_spots=spots,local_format_and_finite_validation='PASS')
    return blob,record

def safe_output(requested,verify):
    if requested.is_symlink():raise ValueError('symlink output forbidden')
    path=requested.resolve()
    if path==DATA.resolve() or not path.is_relative_to(DATA.resolve()):raise ValueError('output outside round data/')
    if verify:
        if not path.is_dir():raise ValueError('missing panel to verify')
    elif path.exists():raise ValueError('exclusive output already exists')
    return path

def main():
    if sys.float_info.radix!=2 or sys.float_info.mant_dig!=53 or array('f').itemsize!=4 or array('i').itemsize!=4:
        raise ValueError('requires IEEE binary64 Python float and 32-bit float/int arrays')
    parser=argparse.ArgumentParser();parser.add_argument('--freeze-specs',action='store_true')
    parser.add_argument('--panel',choices=['holdout'],default='holdout');parser.add_argument('--out',type=Path)
    parser.add_argument('--acceptance-freeze',type=Path);parser.add_argument('--verify-existing',action='store_true')
    args=parser.parse_args()
    if args.freeze_specs:
        if args.out or args.acceptance_freeze or args.verify_existing:parser.error('--freeze-specs is exclusive')
        DATA.mkdir(parents=True,exist_ok=True);exclusive_json(SPEC,frozen_document())
        print('MIDWIDTH_SPECIFICATIONS_FROZEN '+json.dumps(dict(path=str(SPEC),sha256=sha(SPEC.read_bytes()),cases=24)))
        return
    document=read_specs();receipt=acceptance_receipt(args.acceptance_freeze)
    out=safe_output(args.out or DATA/'holdout',args.verify_existing)
    if args.verify_existing:
        manifest=json.loads((out/'manifest.json').read_text())
        expected_files={s['file'] for s in document['cases']}|{'manifest.json'}
        if {p.name for p in out.iterdir()}!=expected_files:raise ValueError('unexpected/missing output files')
        if manifest['generator_sha256']!=document['generator_sha256'] or manifest['frozen_specifications_sha256']!=sha(SPEC.read_bytes()) or manifest['acceptance_freeze']!=receipt:
            raise ValueError('manifest binding mismatch')
    else:out.mkdir(parents=True,exist_ok=False)
    records=[]
    for spec in document['cases']:
        blob,record=encode(spec);path=out/spec['file'];records.append(record)
        if args.verify_existing:
            if path.is_symlink() or path.read_bytes()!=blob:raise ValueError('regenerated byte mismatch '+spec['file'])
        else:
            with path.open('xb') as f:f.write(blob)
    result=dict(schema='smallm_midwidth_r4_holdout_manifest_v1',panel='holdout',case_count=24,groups=document['groups'],
        generator_sha256=document['generator_sha256'],frozen_specifications_sha256=sha(SPEC.read_bytes()),
        baseline_source_sha256=CONTROL_SHA,expected_candidate_source_sha256=MIDWIDTH_SHA,
        candidate_key='midwidth_tile256_smallm',acceptance_freeze=receipt,data_only=True,measured_on_GPU=False,
        total_bytes=sum(r['bytes'] for r in records),cases=records)
    if args.verify_existing:
        if manifest!=result:raise ValueError('regenerated manifest mismatch')
        print('MIDWIDTH_HOLDOUT_BYTE_VERIFICATION_PASS '+json.dumps(dict(cases=24,total_bytes=result['total_bytes'],manifest_sha256=sha((out/'manifest.json').read_bytes()))))
    else:
        exclusive_json(out/'manifest.json',result)
        print('MIDWIDTH_HOLDOUT_GENERATED '+json.dumps(dict(cases=24,total_bytes=result['total_bytes'],manifest_sha256=sha((out/'manifest.json').read_bytes()),acceptance_freeze=receipt)))

if __name__=='__main__':main()
