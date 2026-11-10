"""采集实际本地模型及DCU环境指纹；可逐字段比较官方指纹。"""
from pathlib import Path
import argparse
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from contest import collect_environment, fingerprint_differences, read_json, resolve_model, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model")
    parser.add_argument("--model-dir", help="兼容旧工具，指定本地权重目录")
    parser.add_argument("--out")
    parser.add_argument("--compare", help="官方环境指纹JSON，或包含fingerprint的参考文件")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    fingerprint = collect_environment(resolve_model(args.model_dir or args.model))
    print(json.dumps(fingerprint, ensure_ascii=False, indent=2))
    if args.out:
        write_json(args.out, fingerprint, overwrite=args.overwrite)
    if args.compare:
        expected = read_json(args.compare)
        differences = fingerprint_differences(expected.get("fingerprint", expected), fingerprint)
        print(json.dumps({"differences": differences}, ensure_ascii=False, indent=2))
        return 2 if differences else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
