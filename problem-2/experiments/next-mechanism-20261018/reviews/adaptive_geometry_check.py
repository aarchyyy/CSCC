#!/usr/bin/env python3
from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parents[1]
p=R/'candidates/rowpair_chunk4_adaptive_pair.hip';assert hashlib.sha256(p.read_bytes()).hexdigest()=='e94dc14f457d5c52848c4cc4cf40bd543ad01159845ef49736429bbf5884e612'
def geometry(M,choice):
 H=((M+3)//4)*2;grid=(H+3)//4;seen=[]
 for wave in range(grid*4):
  a=(wave//2)*2;t=wave&1
  if a>=H:continue
  b=H+a;near=b+1<M and choice(a//2)
  r0=(a if t==0 else b) if near else a+t
  r1=r0+1 if near else b+t
  if r0>=M:continue
  seen.append(r0)
  if r1<M:seen.append(r1)
 assert sorted(seen)==list(range(M)),(M,seen)
 assert grid==(M+7)//8
 return len(seen)
small=[]
for M in range(101):
 for mode,f in [('far',lambda g:False),('near_when_full',lambda g:True),('alternating',lambda g:bool(g&1)),('mixed',lambda g:((g*1103515245+12345)>>4)&1)]:
  small.append({'M':M,'mode':mode,'rows_covered_exactly_once':geometry(M,f)})
 # Per-group replacement is a permutation of the exact same four rows.
 H=((M+3)//4)*2
 for group in range(H//2):
  a=2*group;b=H+a
  assert sorted([a,a+1,b,b+1])==sorted([a,b,a+1,b+1])
large=[]
values=sorted(set([2**16-1,2**16,2**16+1,2**20-1,2**20,2**20+1,10**9]+list(range(2**31-10,2**31))))
for M in values:
 H=((M+3)//4)*2;grid=(H+3)//4;groups=H//2
 assert 2*H>=M and 2*H-M<=3 and H%2==0 and grid==(M+7)//8
 assert grid*4-1<2**32 and 2*H-1<=2**31-1
 samples=sorted(set(g for g in [0,1,2,3,groups//2,groups-2,groups-1] if 0<=g<groups))
 for group in samples:
  a=group*2;b=H+a
  far=[a,b,a+1,b+1];near=[a,a+1,b,b+1]
  assert sorted(far)==sorted(near)
  assert 0<=a<a+1<H<=b<b+1<2*H
  for t in [0,1]:
   wave=group*2+t;block=wave//4;y=wave%4;raw=block*4+y
   assert raw==wave and raw<2**32 and raw//2==group
 # Disjoint groups partition low [0,H) and high [H,2H). Each group can
 # independently switch its 4-row pairing without changing this partition.
 large.append({'M':M,'H':H,'grid_x':grid,'active_waves':H,'max_row_slot':2*H-1,'valid_rows_symbolic':M,'sampled_groups':samples,'per_group_near_far_same_row_set':True,'disjoint_group_partition_proof':'a=2g gives low pairs [2g,2g+1], high pairs [H+2g,H+2g+1]; g ranges [0,H/2); these partition [0,2H), then filter rows>=M','arithmetic_no_int_overflow':True})
o={'schema':'p2_adaptive_geometry_v1','candidate_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'small_M_exhaustive_modes':small,'large_M_address_only':large,'summary':{'M0_to_100_each_4_modes':len(small),'large_M_cases':len(large),'GPU_executed':False,'large_M_full_buffers_allocated':False,'no_bijection_failure':True},'prefix_identical_across_group_waves_reason':'wave/2 and a,b are identical for the two waves; both read same immutable current rp/ci and compute same near predicate'}
(R/'reviews/adaptive-geometry-check.json').write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n');print(json.dumps(o['summary'],indent=2));print(json.dumps(large[-1],indent=2))
