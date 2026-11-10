"""只读检查，不安装依赖，不导入可选vLLM/FlashAttention。"""
import argparse
import sys
from contest import EOS_ID, REFERENCE_BACKEND, read_json, resolve_model, prefill_contract


def main():
    if sys.version_info < (3, 10):
        raise RuntimeError("请使用平台Python 3.10及以上，不要用登录节点的Python 3.6")
    parser = argparse.ArgumentParser()
    parser.add_argument("--model")
    args = parser.parse_args()
    import torch
    import transformers
    print("PyTorch:", torch.__version__, "Transformers:", transformers.__version__)
    print("HIP:", torch.version.hip, "DCU visible:", torch.cuda.is_available())
    if not torch.version.hip or not torch.cuda.is_available():
        raise RuntimeError("当前不是可用的海光DCU环境；请确认计算节点和统一镜像")
    checksum = (torch.arange(256, device="cuda", dtype=torch.float32) * 2).sum().item()
    if checksum != 65280:
        raise RuntimeError("设备冒烟计算异常")
    from baseline.numerics import attention_numerical_probe
    error = attention_numerical_probe("cuda")
    print(f"SDPA math numerical probe: PASS（与FP32对照最大误差={error:.6g}）")
    model = resolve_model(args.model)
    from pathlib import Path
    config = read_json(Path(model) / "config.json")
    expected = {"model_type": "qwen2", "hidden_size": 1536, "num_hidden_layers": 28,
                "num_attention_heads": 12, "num_key_value_heads": 2, "eos_token_id": EOS_ID}
    if any(config.get(k) != v for k, v in expected.items()):
        raise ValueError("不是规定的Qwen2.5-1.5B-Instruct模型")
    print("Device:", torch.cuda.get_device_name(0))
    print("Visible memory GiB:", round(torch.cuda.get_device_properties(0).total_memory / 1024**3, 2))
    print("Baseline prefill chunk:", prefill_contract()["prefill_chunk_size"], "tokens")
    print("Baseline attention:", REFERENCE_BACKEND, "（强制非Flash math）")
    print("Model:", model)
    print("ENVIRONMENT PASS（完整权重SHA256在参考生成/评测时核验）")


if __name__ == "__main__":
    main()
