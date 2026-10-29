"""只调度HF原生forward，不重写注意力/RoPE/权重；完整历史保存在KV Cache。

同一个包装用于手写decode与HF generate的prefill，防止独立复核又走整段而OOM。
分块与未分块的前向等价性另外通过真实小型Qwen2模型测试。
"""
from __future__ import annotations

import torch
from transformers import Qwen2ForCausalLM
from transformers.cache_utils import DynamicCache


class ChunkedPrefillQwen2ForCausalLM(Qwen2ForCausalLM):
    prefill_chunk_size = 1024

    def set_prefill_chunk_size(self, size):
        if type(size) is not int or not 1 <= size <= 32768:
            raise ValueError("prefill_chunk_size必须为1到32768的整数")
        self.prefill_chunk_size = size

    def forward(
        self, input_ids=None, attention_mask=None, position_ids=None,
        past_key_values=None, inputs_embeds=None, labels=None, use_cache=None,
        output_attentions=None, output_hidden_states=None, return_dict=None,
        cache_position=None, num_logits_to_keep=1, **loss_kwargs,
    ):
        use_cache = self.config.use_cache if use_cache is None else use_cache
        # 保持HF的短输入/单token路径；显式使用DynamicCache避免tuple缓存转换。
        if use_cache and past_key_values is None:
            past_key_values = DynamicCache()
        common = dict(use_cache=use_cache, output_attentions=output_attentions,
                      output_hidden_states=output_hidden_states, return_dict=return_dict,
                      num_logits_to_keep=num_logits_to_keep, **loss_kwargs)
        length = input_ids.shape[1] if input_ids is not None else (
            inputs_embeds.shape[1] if inputs_embeds is not None else 0)
        if length <= self.prefill_chunk_size:
            return super().forward(
                input_ids=input_ids, inputs_embeds=inputs_embeds, attention_mask=attention_mask,
                position_ids=position_ids, past_key_values=past_key_values, labels=labels,
                cache_position=cache_position, **common)

        # 这是比赛推理专用入口；不能用最后一块输出假冒完整训练或隐藏状态结果。
        if self.training or labels is not None or not use_cache:
            raise ValueError("分块预填充仅支持eval模式、无labels且use_cache=True的推理")
        if input_ids is None or inputs_embeds is not None:
            raise ValueError("长输入分块必须使用完整input_ids")
        if not isinstance(past_key_values, DynamicCache):
            raise ValueError("分块预填充固定使用DynamicCache，不支持静态或滑动窗口缓存")
        if (output_attentions or output_hidden_states or self.config.output_attentions
                or self.config.output_hidden_states or return_dict is False):
            raise ValueError("分块推理不返回完整attention/hidden_states，需return_dict=True")
        if num_logits_to_keep != 1:
            raise ValueError("分块推理只计算最后一个位置的logits，num_logits_to_keep须为1")

        past_length = past_key_values.get_seq_length()
        if attention_mask is not None and (
                attention_mask.ndim != 2 or attention_mask.shape[-1] != past_length + length):
            raise ValueError("attention_mask必须覆盖完整历史与全部新增输入，不得缩短上下文")
        if cache_position is None:
            cache_position = torch.arange(past_length, past_length + length, device=input_ids.device)
        if cache_position.ndim != 1 or cache_position.numel() != length:
            raise ValueError("cache_position与新增输入长度不符")
        if position_ids is None:
            position_ids = cache_position.unsqueeze(0)
        if position_ids.shape[-1] != length:
            raise ValueError("position_ids必须保留完整输入的全局位置")

        common["return_dict"] = True
        for start in range(0, length, self.prefill_chunk_size):
            end = min(start + self.prefill_chunk_size, length)
            # 每块仅有<=chunk_size个query，但key/value包含此前所有token。
            output = super().forward(
                input_ids=input_ids[:, start:end],
                attention_mask=None if attention_mask is None else attention_mask[:, :past_length + end],
                position_ids=position_ids[:, start:end],
                cache_position=cache_position[start:end],
                past_key_values=past_key_values, **common)
            past_key_values = output.past_key_values
            if past_key_values.get_seq_length() != past_length + end:
                raise RuntimeError("分块KV Cache长度错误；拒绝丢失历史或重复输入")
            if end == length:
                return output
            # 不保留中间块logits/临时张量；只有KV Cache跨块存活。
            del output
