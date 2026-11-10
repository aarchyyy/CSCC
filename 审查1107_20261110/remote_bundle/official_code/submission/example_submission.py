"""优化接口示例：USE_PLAN=1 SDPA；=2 vLLM；AWQ须另行实现及确认规则。"""
import os
import time
from contest import EOS_ID, CONTEXT_WINDOW, resolve_model
from baseline.baseline import BaselineRunner


class SDPARunner(BaselineRunner):
    def __init__(self, model_id):
        super().__init__(model_id, attention_backend=os.environ.get("ATTN_IMPLEMENTATION", "sdpa"))


class VLLMRunner:
    def __init__(self, model_id):
        from vllm import LLM
        model = resolve_model(model_id)
        self.engine = LLM(model=model, tokenizer=model, dtype="half",
                          max_model_len=CONTEXT_WINDOW, max_num_seqs=16,
                          gpu_memory_utilization=float(os.environ.get("VLLM_MEMORY_UTILIZATION", "0.8")))
        self.tokenizer = self.engine.get_tokenizer()
        if self.tokenizer.eos_token_id != EOS_ID:
            raise ValueError("vLLM tokenizer EOS不符合规定")

    def generate_batch(self, prompts, max_new_tokens=256):
        from vllm import SamplingParams
        # 以显式token ID输入，确保与tokenizer(prompt)规则一致。
        input_ids = [self.tokenizer(p, truncation=False, padding=False)["input_ids"] for p in prompts]
        if any(len(ids) + max_new_tokens > CONTEXT_WINDOW for ids in input_ids):
            raise ValueError("输入加输出超过32768，禁止自动截断")
        # 使用唯一显式停止ID，覆盖引擎可能从generation_config带入的额外EOS。
        params = SamplingParams(temperature=0.0, top_p=1.0, top_k=-1,
                                repetition_penalty=1.0, max_tokens=max_new_tokens,
                                ignore_eos=True, stop_token_ids=[EOS_ID])
        outputs = self.engine.generate([{"prompt_token_ids": ids} for ids in input_ids], params, use_tqdm=False)
        results = []
        for output in outputs:
            metrics = output.metrics
            if metrics is None or any(getattr(metrics, k, None) is None for k in
                                      ("arrival_time", "first_token_time", "finished_time")):
                raise RuntimeError("当前DCU vLLM未提供计时字段，不能伪造TTFT；请适配平台版本")
            tokens = list(output.outputs[0].token_ids)
            results.append({"tokens": tokens, "text": output.outputs[0].text,
                            "prompt_len": len(output.prompt_token_ids),
                            "ttft_s": metrics.first_token_time - metrics.arrival_time,
                            "total_s": metrics.finished_time - metrics.arrival_time})
        return results

    def generate(self, prompt, max_new_tokens=256):
        return self.generate_batch([prompt], max_new_tokens)[0]


def create_runner(model_id):
    plan = os.environ.get("USE_PLAN", "1")
    if plan == "1":
        return SDPARunner(model_id)
    if plan == "2":
        return VLLMRunner(model_id)
    raise ValueError("仅提供方案1/2；AWQ没有完整实现和正式量化阈值，不能伪装为已运行")
