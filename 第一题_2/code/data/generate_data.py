"""组委会离线构造8K~32K输入；只生成C集，默认不覆盖现有数据。"""
from pathlib import Path
import argparse
import hashlib
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from contest import ROOT, CONTEXT_WINDOW, input_identity, load_records, resolve_model, sha256_file, write_json


def fit_prompt(tokenizer, seed, target):
    def encode(text):
        return tokenizer(text, add_special_tokens=True, truncation=False, padding=False)["input_ids"]
    unit = seed + "\n"
    candidate = unit * (target // max(1, len(encode(unit))) + 4)
    while len(encode(candidate)) < target:
        candidate += unit
    low, high = 1, len(candidate)
    best = ""
    best_count = 0
    while low <= high:
        middle = (low + high) // 2
        count = len(encode(candidate[:middle]))
        if count <= target:
            if count > best_count:
                best, best_count = candidate[:middle], count
            low = middle + 1
        else:
            high = middle - 1
    # BPE分词数量并非严格随字符数单调，邻域检查后再核验实际token数。
    for end in range(max(1, len(best) - 24), min(len(candidate), len(best) + 24) + 1):
        text = candidate[:end]
        count = len(encode(text))
        if best_count < count <= target:
            best, best_count = text, count
        if best_count == target:
            break
    if not target - 8 <= best_count <= target or best_count < 8192:
        raise ValueError(f"无法构造目标{target} token，实际{best_count}")
    return best


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model")
    parser.add_argument("--source", default=str(ROOT / "data/longcontext_seeds.jsonl"))
    parser.add_argument("--out", default=str(ROOT / "data/dataset_C_longcontext.jsonl"))
    parser.add_argument("--manifest", default=str(ROOT / "data/dataset_C_manifest.json"))
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    if not args.overwrite and (Path(args.out).exists() or Path(args.manifest).exists()):
        parser.error("输出已存在；学生不要重生成。组委会确认更换数据时才使用--overwrite")
    from transformers import AutoTokenizer
    model = resolve_model(args.model)
    tokenizer = AutoTokenizer.from_pretrained(model, local_files_only=True)
    seeds = load_records(args.source)
    rows = []
    for index, target in enumerate((8192, 16384, 24576, CONTEXT_WINDOW - 256)):
        seed = f"[固定长输入样例 {index + 1}]\n" + seeds[index % len(seeds)]["prompt"]
        prompt = fit_prompt(tokenizer, seed, target)
        identity = input_identity(tokenizer, {"prompt": prompt}, long_context=True)
        rows.append({"prompt": prompt, **identity, "source": "synthetic_repetition_of_supplied_seed",
                     "target_input_tokens": target})
        print(f"C{index + 1}: {identity['prompt_len']} input tokens，输出预算256", flush=True)
    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w" if args.overwrite else "x", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    write_json(args.manifest, {
        "source": "教师材料包的3条短文本种子，经重复扩展构造；不是LongBench真实样本或知识准确率基准",
        "source_sha256": sha256_file(args.source), "dataset_sha256": sha256_file(output),
        "tokenizer_sha256": sha256_file(Path(model) / "tokenizer.json"),
        "context_window": CONTEXT_WINDOW, "reserved_output_tokens": 256,
        "note": "32K档为接近32K上限：32512输入+最多256输出，不修改原模型RoPE/上下文配置",
        "samples": [{k: v for k, v in row.items() if k != "prompt"} for row in rows],
    }, overwrite=args.overwrite)


if __name__ == "__main__":
    main()
