"""共享契约、模型完整性与参考格式。导入时不初始化加速器。"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import math
import os
import platform
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODEL_ID = "Qwen/Qwen2.5-1.5B-Instruct"
EOS_ID = 151645
MAX_NEW_TOKENS = 256
CONTEXT_WINDOW = 32768
VOCAB_SIZE = 151936
SCHEMA_VERSION = 6
REFERENCE_BACKEND = "sdpa_math"


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def prefill_contract():
    runtime = read_json(ROOT / "config" / "baseline_runtime.json")
    size = runtime.get("prefill_chunk_size")
    if type(size) is not int or not 1 <= size <= CONTEXT_WINDOW:
        raise ValueError("基线分块大小必须为1到32768的整数")
    expected = {"implementation": "hf_sdpa_math_chunked_prefill_v2", "cache_type": "DynamicCache",
                "num_logits_to_keep": 1, "attention_backend": REFERENCE_BACKEND,
                "logits_validation": "every_forward_finite"}
    if any(runtime.get(k) != v for k, v in expected.items()):
        raise ValueError("基线运行配置不符合固定的HF非Flash分块契约")
    return runtime


def write_json(path, value, *, overwrite=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w" if overwrite else "x", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def input_sha256(prompt):
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def resolve_model(explicit=None):
    requested = explicit or os.environ.get("MODEL_PATH") or os.environ.get("MODEL")
    if requested and requested != MODEL_ID:
        path = Path(requested).expanduser().resolve()
        if not (path / "config.json").is_file():
            raise FileNotFoundError(f"本地模型不存在: {path}；请设置 MODEL_PATH 或 --model")
        return str(path)
    candidates = [ROOT / "models" / "Qwen2.5-1.5B-Instruct",
                  Path.home() / "Qwen2.5-1.5B-Instruct",
                  Path.home() / "models" / "Qwen2.5-1.5B-Instruct",
                  Path("/public/SothisAI/learning_center/models/Qwen2.5-1.5B-Instruct")]
    if requested == MODEL_ID and os.environ.get("MODEL_PATH"):
        candidates.insert(0, Path(os.environ["MODEL_PATH"]).expanduser())
    for path in candidates:
        if (path / "config.json").is_file():
            return str(path.resolve())
    try:
        from huggingface_hub import snapshot_download
        return snapshot_download(MODEL_ID, local_files_only=True)
    except Exception as exc:
        raise FileNotFoundError("没有本地模型；请指定 --model /实际模型目录，不会自动联网下载") from exc


def model_fingerprint(model):
    """实际读取全部权重，不使用远端最新revision冒充本地权重来源。"""
    model = Path(model)
    manifest = read_json(ROOT / "config" / "model_integrity.json")
    hashes = {}
    for entry in manifest["files"]:
        path = model / entry["name"]
        if not path.is_file() or path.stat().st_size != entry["size"]:
            raise ValueError(f"规定模型缺少文件或大小不符: {path}")
        digest = sha256_file(path)
        if digest != entry["sha256"]:
            raise ValueError(f"模型/分词器文件不符合固定权重清单: {entry['name']}")
        hashes[entry["name"]] = digest
    origin = read_json(ROOT / "config" / "model_origin.json")
    return {"model_id": MODEL_ID, "revision": origin["revision"],
            "revision_source": origin["revision_source"], "files_sha256": hashes}


def command_output(args):
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=10)
        return result.stdout.strip() if result.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def collect_environment(model):
    import torch
    versions = {}
    for name in ("transformers", "vllm", "flash-attn", "tokenizers"):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    device = {"name": None, "gfx_arch": None, "total_memory_bytes": None}
    if torch.cuda.is_available():
        props = torch.cuda.get_device_properties(0)
        device = {"name": props.name, "gfx_arch": getattr(props, "gcnArchName", None),
                  "total_memory_bytes": props.total_memory}
    dtk_versions = {}
    roots = [os.environ.get("DTKROOT"), os.environ.get("ROCM_PATH"), "/opt/dtk", "/opt/rocm"]
    for root in filter(None, roots):
        for relative in (".info/version", ".info/version-dev", "version", "version.json"):
            path = Path(root) / relative
            if path.is_file():
                dtk_versions[str(path)] = path.read_text(encoding="utf-8", errors="replace").strip()
    return {
        "model": model_fingerprint(model), "device": device,
        "software": {"python": platform.python_version(), "os": platform.platform(),
                     "torch": torch.__version__, "hip": torch.version.hip,
                     "packages": versions, "hipcc": command_output(["hipcc", "--version"]),
                     "dtk_root": os.environ.get("DTKROOT") or os.environ.get("ROCM_PATH"),
                     "dtk_version_files": dtk_versions,
                     "hy_smi": command_output(["hy-smi", "--version"])},
    }


def fingerprint_differences(reference, current):
    differences = []
    def compare(a, b, prefix):
        if isinstance(a, dict) and isinstance(b, dict):
            for key in sorted(set(a) | set(b)):
                compare(a.get(key), b.get(key), f"{prefix}.{key}" if prefix else key)
        elif a != b:
            differences.append({"field": prefix, "reference": a, "current": b})
    compare(reference, current, "")
    return differences


def decoding_contract():
    return {"dtype": "float16", "do_sample": False, "max_new_tokens": MAX_NEW_TOKENS,
            "eos_token_id": EOS_ID, "include_eos": True, "stop_at_first_eos": True,
            "chat_template": False, "truncation": False, "padding": False,
            "add_special_tokens": True, "repetition_penalty": 1.0}


def load_records(path):
    rows = []
    for line_number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict) or not isinstance(row.get("prompt"), str) or not row["prompt"]:
            raise ValueError(f"{path}:{line_number} 必须包含非空prompt字符串")
        actual = input_sha256(row["prompt"])
        if row.get("input_sha256", actual) != actual:
            raise ValueError(f"{path}:{line_number} 输入SHA256不匹配")
        rows.append({**row, "input_sha256": actual})
    if not rows:
        raise ValueError(f"空数据集: {path}")
    return rows


def input_identity(tokenizer, record, *, long_context=False):
    ids = tokenizer(record["prompt"], add_special_tokens=True,
                    truncation=False, padding=False)["input_ids"]
    count = len(ids)
    if count + MAX_NEW_TOKENS > CONTEXT_WINDOW:
        raise ValueError(f"输入{count}+输出预算256超过原模型32768窗口；禁止静默截断或扩展RoPE")
    if long_context and count < 8192:
        raise ValueError(f"C集输入只有{count} token，不是8K~32K长输入")
    if "prompt_len" in record and record["prompt_len"] != count:
        raise ValueError("数据声明的prompt_len与当前tokenizer不一致")
    return {"input_sha256": input_sha256(record["prompt"]), "prompt_len": count,
            "input_ids_sha256": hashlib.sha256(
                json.dumps(ids, separators=(",", ":")).encode("ascii")).hexdigest()}


def validate_tokens(tokens, vocab_size, max_tokens=MAX_NEW_TOKENS):
    if not isinstance(tokens, list) or not tokens or len(tokens) > max_tokens:
        raise ValueError("tokens必须为非空列表，且不能超过生成长度预算")
    if any(type(t) is not int or not 0 <= t < vocab_size for t in tokens):
        raise ValueError("tokens包含非法token ID")
    if EOS_ID in tokens and tokens.index(EOS_ID) != len(tokens) - 1:
        raise ValueError("EOS必须为最后一个输出token，不能包含EOS之后的内容")
    if len(tokens) < max_tokens and tokens[-1] != EOS_ID:
        raise ValueError("输出未达到256 token却提前结束，且末尾不是规定EOS")


def reference_output_diagnostics(tokens):
    """参考发布保护，不把正常生成满256但未遇EOS的情况误判为错误。"""
    if len(tokens) == MAX_NEW_TOKENS and len(set(tokens)) == 1:
        raise ValueError(f"参考输出为256个相同token（ID={tokens[0]}），疑似数值异常或退化；拒绝保存/使用参考")
    longest = current = 1
    for previous, token in zip(tokens, tokens[1:]):
        current = current + 1 if previous == token else 1
        longest = max(longest, current)
    warnings = []
    if longest >= 32 or (len(tokens) >= 64 and len(set(tokens)) <= 4):
        warnings.append("输出存在异常重复迹象，发布前需人工检查文本；重复本身不等于数值错误")
    return {"output_length": len(tokens), "unique_tokens": len(set(tokens)),
            "longest_identical_run": longest, "ended_with_eos": tokens[-1] == EOS_ID,
            "warnings": warnings}


def validate_results(results, identities, vocab_size):
    if not isinstance(results, list) or len(results) != len(identities):
        raise ValueError("返回条数与输入条数不一致")
    for result, identity in zip(results, identities):
        if not isinstance(result, dict):
            raise ValueError("每条输出必须是dict")
        validate_tokens(result.get("tokens"), vocab_size)
        if result.get("prompt_len") != identity["prompt_len"]:
            raise ValueError("返回prompt_len不符：可能截断、套模板或打乱顺序")
        if not isinstance(result.get("text"), str):
            raise ValueError("缺少text字符串")
        for field in ("ttft_s", "total_s"):
            value = result.get(field)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise ValueError(f"{field}必须为有限正数")
        if result["total_s"] < result["ttft_s"]:
            raise ValueError("total_s不能小于ttft_s")


def align_reference(reference, identities, fingerprint, *, formal=False):
    if reference.get("schema_version") != SCHEMA_VERSION or reference.get("contract") != decoding_contract():
        raise ValueError("旧参考格式或生成契约不匹配；请由组委会重新生成")
    if reference.get("model") != MODEL_ID or reference.get("eos_token_id") != EOS_ID or reference.get("max_new_tokens") != 256:
        raise ValueError("参考模型/EOS/生成长度不匹配")
    if reference.get("generator", {}).get("attention_backend") != REFERENCE_BACKEND:
        raise ValueError("参考未使用固定的HF SDPA math非FlashAttention后端")
    if reference.get("generator", {}).get("prefill_execution") != prefill_contract():
        raise ValueError("参考的分块大小或执行方式不匹配；请用当前统一配置重新生成A/C参考")
    if reference.get("generator", {}).get("finite_logits_check") is not True:
        raise ValueError("参考缺少逐次前向NaN/Inf检查记录，请重新生成")
    if formal and reference.get("reference_kind") != "official":
        raise ValueError("正式评测不能使用本地调试参考")
    if formal and not all(reference.get("generator", {}).get(key) is True
                          for key in ("independent_hf_check", "repeat_check")):
        raise ValueError("正式参考缺少独立HF对照或重复生成检查记录")
    stored = reference.get("fingerprint")
    if not isinstance(stored, dict) or stored.get("model") != fingerprint.get("model"):
        raise ValueError("参考与当前模型权重/tokenizer指纹不匹配")
    differences = fingerprint_differences(stored, fingerprint)
    if formal and differences:
        raise ValueError("正式参考环境不匹配: " + json.dumps(differences, ensure_ascii=False))
    by_hash = {}
    for item in reference.get("items", []):
        key = item.get("input_sha256")
        if not isinstance(key, str) or key in by_hash:
            raise ValueError("参考输入身份缺失或重复")
        by_hash[key] = item
    matched = []
    for identity in identities:
        item = by_hash.get(identity["input_sha256"])
        if item is None or any(item.get(k) != v for k, v in identity.items()):
            raise ValueError("参考缺少该输入或tokenizer编码不匹配: " + identity["input_sha256"])
        validate_tokens(item.get("tokens"), VOCAB_SIZE)
        reference_output_diagnostics(item["tokens"])
        matched.append(item)
    return matched, differences
