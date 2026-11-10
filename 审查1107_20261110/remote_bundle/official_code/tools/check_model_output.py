"""真实模型短输出诊断：不读取或生成参考，不判定正式正确性。"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from baseline.baseline import BaselineRunner
from contest import ROOT, load_records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model")
    args = parser.parse_args()
    runner = BaselineRunner(args.model)
    for index, row in enumerate(load_records(ROOT / "data" / "dataset_A_correctness.jsonl")[:3], 1):
        result = runner.generate(row["prompt"], max_new_tokens=32)
        tokens = result["tokens"]
        print(json.dumps({"sample": index, "prompt": row["prompt"], "tokens": tokens,
                          "text": runner.tokenizer.decode(tokens, skip_special_tokens=False)},
                         ensure_ascii=False), flush=True)
        if len(tokens) == 32 and len(set(tokens)) == 1:
            raise RuntimeError("短输出全部为同一token，请停止发布并排查；不是有效性通过")
        if tokens != runner.standard_tokens(row["prompt"], max_new_tokens=32):
            raise RuntimeError("手写decode与HF generate不一致")
    print("数值与解码交叉检查通过；请人工查看以上文本。此诊断不是正式验收，也没有生成参考。")


if __name__ == "__main__":
    main()
