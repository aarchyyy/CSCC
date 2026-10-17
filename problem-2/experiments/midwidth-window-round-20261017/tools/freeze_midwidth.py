#!/usr/bin/env python3
"""Create the exclusive acceptance freeze after reviewing actual screen logs."""
import argparse, importlib.util, json, sys
from pathlib import Path
sys.dont_write_bytecode=True
R=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('r5_final_review',R/'reviews/analyze_final.py')
review=importlib.util.module_from_spec(spec);spec.loader.exec_module(review)
p=argparse.ArgumentParser();p.add_argument('--candidate',default='midwidth_tile256_window')
p.add_argument('--build-log',type=Path,required=True);p.add_argument('--screen-log',type=Path,required=True)
a=p.parse_args()
value=review.pre_freeze(a.candidate,a.build_log,a.screen_log)
target=R/'acceptance-freeze.json'
with target.open('x') as f:json.dump(value,f,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
review.check_frozen_inputs(value)
print('ACCEPTANCE_FROZEN '+json.dumps(dict(path=str(target),sha256=review.sha(target.read_bytes()),inputs=len(value['inputs']),binaries=value['binaries'])))
