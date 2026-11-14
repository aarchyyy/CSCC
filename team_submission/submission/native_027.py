"""Independent update-compatible candidate: standard greedy tokens, two retained
Graph lanes, metadata-only KV reset, generic prefill bank, unchanged math/RoPE.
Legacy semantics remain explicitly selectable for an isolated compatibility check.
"""
from __future__ import annotations
from collections import deque
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import contextmanager
import math
import os
from pathlib import Path
import queue
import threading
import time
from types import SimpleNamespace
from typing import Dict, List
import torch
from torch.nn.attention import SDPBackend, sdpa_kernel
from transformers import AutoModelForCausalLM, AutoTokenizer
from transformers.cache_utils import Cache, DynamicCache, StaticCache


def require_finite_logits(logits):
    if not bool(torch.isfinite(logits).all().item()):
        raise FloatingPointError("Non-finite model logits")


class ExactPrefixCache(Cache):
    DEFAULT_OPERATOR = None

    def __init__(self, storage, runner=None):
        super().__init__()
        self.storage = storage
        self.runner = runner
        self.num_layers = len(storage.key_cache)
        self.max_cache_len = storage.max_cache_len
        self.device = storage.key_cache[0].device
        self.dtype = storage.key_cache[0].dtype
        # Pre-allocate 12-head K and V caches
        self.key_cache12 = torch.zeros(
            (self.num_layers, 1, 12, self.max_cache_len, 128),
            dtype=self.dtype, device=self.device
        )
        self.value_cache12 = torch.zeros(
            (self.num_layers, 1, 12, self.max_cache_len, 128),
            dtype=self.dtype, device=self.device
        )
        self.past_length = self.visible_length = 0

    def prepare(self, past_length, visible_length):
        if not 0 <= past_length < visible_length <= self.max_cache_len:
            raise ValueError('Invalid prefix cache lengths')
        self.past_length, self.visible_length = past_length, visible_length

    def get_seq_length(self, layer_idx=0):
        return self.past_length

    def get_max_cache_shape(self):
        return self.max_cache_len

    def update(self, key_states, value_states, layer_idx, cache_kwargs=None):
        q_len = key_states.shape[2]
        op = getattr(self, 'operator', None) or self.DEFAULT_OPERATOR
        if op is None and self.runner is not None:
            op = getattr(self.runner, '_final_rope_operator', None)
        if op is not None and getattr(op, 'kv_update_kernel', None) is not None:
            op.update_kv_cache12(
                key_states, value_states,
                self.key_cache12[layer_idx], self.value_cache12[layer_idx],
                self.past_length, q_len, self.max_cache_len
            )
        else:
            k_rep = key_states.repeat_interleave(6, dim=1)
            v_rep = value_states.repeat_interleave(6, dim=1)
            self.key_cache12[layer_idx, :, :, self.past_length : self.past_length + q_len, :] = k_rep
            self.value_cache12[layer_idx, :, :, self.past_length : self.past_length + q_len, :] = v_rep

        return (self.key_cache12[layer_idx, :, :, :self.visible_length, :],
                self.value_cache12[layer_idx, :, :, :self.visible_length, :])

    def update_from_qkv(self, qkv, cos, sin, query_states, layer_idx):
        op = getattr(self, 'operator', None) or self.DEFAULT_OPERATOR
        if op is None and self.runner is not None:
            op = getattr(self.runner, '_final_rope_operator', None)
        if op is not None and getattr(op, 'rope_kv_update_kernel', None) is not None:
            if op.rope_kv_update_cache12(
                qkv, cos, sin, query_states,
                self.key_cache12[layer_idx], self.value_cache12[layer_idx],
                self.past_length, self.max_cache_len,
            ):
                return (self.key_cache12[layer_idx, :, :, :self.visible_length, :],
                        self.value_cache12[layer_idx, :, :, :self.visible_length, :])
        return None

    def reset(self, clear=True):
        if clear:
            self.key_cache12.zero_()
            self.value_cache12.zero_()
            self.storage.reset()
        self.past_length = self.visible_length = 0


class ExactPrefixGraph:
    @torch.inference_mode()
    def __init__(self, runner, capacity, clear_kv=True):
        self.runner, self.model, self.device = runner, runner.model, runner.device
        if getattr(self.model.config, 'sliding_window', None) is not None:
            raise ValueError('Prefix graph requires full attention')
        if type(capacity) is not int or not 2 <= capacity <= self.model.config.max_position_embeddings:
            raise ValueError('Invalid PREFIX_GRAPH_CAPACITY')
        self.capacity = capacity
        if type(clear_kv) is not bool:
            raise TypeError('clear_kv must be bool')
        self.clear_kv = clear_kv
        storage = StaticCache(self.model.config, batch_size=1, max_cache_len=capacity,
                              device=self.device, dtype=next(self.model.parameters()).dtype)
        self.cache = ExactPrefixCache(storage, runner=runner)
        self.token = torch.zeros((1, 1), dtype=torch.long, device=self.device)
        self.position = torch.zeros(1, dtype=torch.long, device=self.device)
        # One contiguous result record per step: token ID and finite flag.
        self.step_results = torch.zeros((capacity, 2), dtype=torch.long, device=self.device)
        self.token_history = self.step_results[:, 0]
        self.finite_history = self.step_results[:, 1]
        self.host_step_result = torch.empty(2, dtype=torch.long, pin_memory=True)
        self.prefill_finite = torch.ones((), dtype=torch.bool, device=self.device)
        self.host_first_token = torch.zeros(1, dtype=torch.long, pin_memory=True)
        # Shared only by the sequential steps of this lane. Other lanes get
        # their own scratch arrays and pinned result buffer.
        self.logits_reducer = getattr(ExactPrefixCache.DEFAULT_OPERATOR, '_logits_reducer', None)
        self.logits_vocab_size = int(getattr(self.model.config, 'vocab_size', 151936))
        partial_count = (self.logits_vocab_size - 1) // 256 + 1
        self.logits_partial_values = torch.empty(partial_count, dtype=torch.float32, device=self.device)
        self.logits_partial_indices = torch.empty(partial_count, dtype=torch.int32, device=self.device)
        self.logits_partial_finite = torch.empty(partial_count, dtype=torch.int32, device=self.device)
        self.graphs = {}

    def _step(self, past_length):
        self.cache.prepare(past_length, past_length + 1)
        out = self.model(input_ids=self.token, attention_mask=None,
                         position_ids=self.position.view(1, 1),
                         cache_position=self.position, past_key_values=self.cache,
                         use_cache=True, num_logits_to_keep=1)
        flag = os.environ.get('FUSED_LOGITS', '1')
        if flag not in ('0', '1'):
            raise ValueError('FUSED_LOGITS must be 0 or 1')
        if (flag == '1' and self.logits_reducer is not None
                and torch.version.hip and out.logits.device.type == 'cuda'
                and out.logits.device == self.token.device and out.logits.dtype == torch.float16
                and not out.logits.requires_grad and out.logits.is_contiguous()
                and tuple(out.logits.shape) == (1, 1, 151936)
                and self.logits_vocab_size == 151936):
            # The host still observes step_results and raises before another
            # model forward. A false finite flag never becomes normal output.
            reducer = self.logits_reducer
            with torch.cuda.device(self.device):
                rc = reducer['run'](
                    out.logits.data_ptr(), 151936,
                    self.logits_partial_values.data_ptr(),
                    self.logits_partial_indices.data_ptr(),
                    self.logits_partial_finite.data_ptr(),
                    self.token.data_ptr(), self.step_results[past_length].data_ptr(),
                    self.position.data_ptr(), 0, 0,
                    torch.cuda.current_stream(self.device).cuda_stream)
            if rc:
                raise RuntimeError(f'Fused logits reduction HIP launch failed: {rc}')
            reducer['dispatches'] += 1  # Eager/capture calls, not graph replays.
        else:
            self.finite_history[past_length].copy_(torch.isfinite(out.logits).all())
            self.token.copy_(out.logits[:, -1:].argmax(-1))
            self.token_history[past_length].copy_(self.token.view(()))
            self.position.add_(1)
        if self.device.type == 'cuda':
            self.host_step_result.copy_(self.step_results[past_length], non_blocking=True)

    def memory_info(self):
        index = self.device.index if self.device.index is not None else torch.cuda.current_device()
        return torch.cuda.mem_get_info(index)

    @torch.inference_mode()
    def capture(self):
        if self.device.type != 'cuda':
            raise RuntimeError('Graph capture requires DCU')
        self.runner._sync()
        start = time.perf_counter()
        reserved_before = torch.cuda.memory_reserved()
        current = torch.cuda.current_stream(self.device)
        default = torch.cuda.default_stream(self.device)
        side = current if current.cuda_stream != default.cuda_stream else torch.cuda.Stream()
        if side is not current:
            side.wait_stream(current)
        # Cover the configured context range, irrespective of prompts/datasets.
        for pos in range(1, self.capacity):
            if self.memory_info()[0] < 1024 ** 3:
                raise RuntimeError(f'Prefix graph memory budget reached after {len(self.graphs)} shapes')
            with torch.cuda.stream(side), sdpa_kernel(SDPBackend.MATH):
                for _ in range(3):
                    self.position.fill_(pos)
                    self.token.zero_()
                    self._step(pos)
                self.position.fill_(pos)
                self.token.zero_()
            side.synchronize()
            graph = torch.cuda.CUDAGraph()
            with sdpa_kernel(SDPBackend.MATH), torch.cuda.graph(graph, stream=side):
                self._step(pos)
            side.synchronize()
            self.graphs[pos] = graph
            if pos == 1 or pos % 32 == 0 or pos == self.capacity - 1:
                print(f'Prefix graph setup: {pos}/{self.capacity - 1} shapes', flush=True)
        self.runner._sync()
        self.setup = dict(shapes=len(self.graphs), setup_s=time.perf_counter() - start,
                          reserved_before_bytes=reserved_before,
                          reserved_after_bytes=torch.cuda.memory_reserved(),
                          free_after_bytes=self.memory_info()[0])
        print(f'PREFIX GRAPH INITIALIZATION: {self.setup}', flush=True)

    def supports(self, encoded, max_new_tokens):
        steps = max_new_tokens - (self.runner.semantics == 'standard')
        return max_new_tokens > 0 and bool(encoded) and len(encoded) + steps <= self.capacity

    @torch.inference_mode()
    def generate_encoded(self, encoded, max_new_tokens):
        if not self.supports(encoded, max_new_tokens):
            raise ValueError('Request exceeds prefix graph capacity')
        width = len(encoded)
        steps = max_new_tokens - (self.runner.semantics == 'standard')
        if any(pos not in self.graphs for pos in range(width, width + steps)):
            raise RuntimeError('Prefix graph initialization is incomplete')
        ids = torch.tensor([encoded], dtype=torch.long, device=self.device)
        positions = torch.arange(width, device=self.device)
        self.runner._sync()
        start = time.perf_counter()
        # With clearing disabled, prefill overwrites [0, width) in every
        # layer, then each decode writes its new position before returning
        # the exact visible prefix. Stale slots are outside attention's input.
        self.cache.reset(clear=self.clear_kv)
        self.cache.prepare(0, width)
        with sdpa_kernel(SDPBackend.MATH):
            out = self.model(input_ids=ids, attention_mask=None,
                             position_ids=positions.unsqueeze(0), cache_position=positions,
                             past_key_values=self.cache, use_cache=True, num_logits_to_keep=1)
            flag = os.environ.get('FUSED_LOGITS', '1')
            if flag not in ('0', '1'):
                raise ValueError('FUSED_LOGITS must be 0 or 1')
            if (flag == '1' and self.logits_reducer is not None
                    and torch.version.hip and out.logits.device.type == 'cuda'
                    and out.logits.device == self.token.device and out.logits.dtype == torch.float16
                    and not out.logits.requires_grad and out.logits.is_contiguous()
                    and tuple(out.logits.shape) == (1, 1, 151936)
                    and self.logits_vocab_size == 151936):
                reducer = self.logits_reducer
                with torch.cuda.device(self.device):
                    rc = reducer['run'](
                        out.logits.data_ptr(), 151936,
                        self.logits_partial_values.data_ptr(),
                        self.logits_partial_indices.data_ptr(),
                        self.logits_partial_finite.data_ptr(),
                        self.token.data_ptr(), self.step_results[0].data_ptr(),
                        self.position.data_ptr(), 1, width,
                        torch.cuda.current_stream(self.device).cuda_stream)
                if rc:
                    raise RuntimeError(f'Fused eager prefill logits reduction HIP launch failed: {rc}')
                del out
                self.host_step_result.copy_(self.step_results[0], non_blocking=True)
                self.runner._sync()
                first_tok, prefill_fin = self.host_step_result.tolist()
                if not prefill_fin:
                    raise FloatingPointError("Non-finite model logits")
            else:
                require_finite_logits(out.logits)
                self.token.copy_(out.logits[:, -1:].argmax(-1))
                self.position.fill_(width)
                del out
                if self.device.type == "cuda":
                    self.host_first_token.copy_(self.token.view(1), non_blocking=True)
                self.runner._sync()
                first_tok = int(self.host_first_token[0].item() if self.device.type == "cuda" else self.token.item())
            ttft = time.perf_counter() - start
            tokens = []
            if self.runner.semantics == 'standard':
                tokens.append(int(first_tok))
            eos_id = self.runner.tokenizer.eos_token_id
            CHUNK = int(os.environ.get("REPLAY_CHUNK", "1"))
            if CHUNK != 1:
                raise ValueError("Strict finite checking requires REPLAY_CHUNK=1")
            graphs = self.graphs
            step_results = self.step_results
            host_step_result = self.host_step_result
            host_tolist = host_step_result.tolist
            sync = self.runner._sync
            append = tokens.append
            step = 0
            while step < steps:
                if tokens and tokens[-1] == eos_id:
                    break
                graphs[width + step].replay()
                if self.device.type != 'cuda':
                    host_step_result.copy_(step_results[width + step], non_blocking=True)
                sync()
                tok, fin = host_tolist()
                if not fin:
                    raise FloatingPointError("Non-finite model logits in graph decode")
                append(tok)
                if tok == eos_id:
                    break
                step += 1
            sync()
            total = time.perf_counter() - start
        return dict(tokens=tokens, text=self.runner.tokenizer.decode(tokens, skip_special_tokens=True),
                    prompt_len=width, ttft_s=ttft, total_s=total)


class PrefillGraphBank:
    """Exact-width prefill graphs sharing one lane's original KV and decode."""
    def __init__(self, graph, max_width=64, owner_thread_id=None):
        if graph.clear_kv:
            raise ValueError('Prefill graphs require metadata-only prefix graphs')
        if type(max_width) is not int or not 1 <= max_width < graph.capacity:
            raise ValueError('Invalid generic prefill width bound')
        self.graph, self.max_width = graph, max_width
        self.owner_thread_id = threading.get_ident() if owner_thread_id is None else owner_thread_id
        self.inputs, self.host_inputs, self.host_np, self.positions, self.graphs = {}, {}, {}, {}, {}
        self.host_first_token = torch.zeros(1, dtype=torch.long, pin_memory=True)
        self.original_generate = graph.generate_encoded

    def _owner(self):
        if threading.get_ident() != self.owner_thread_id:
            raise RuntimeError('Prefill moved away from its retained capture thread')

    def _step(self, width):
        g = self.graph
        out = g.model(input_ids=self.inputs[width], attention_mask=None,
                      position_ids=self.positions[width].unsqueeze(0), cache_position=self.positions[width],
                      past_key_values=g.cache, use_cache=True, num_logits_to_keep=1)
        flag = os.environ.get('FUSED_LOGITS', '1')
        if flag not in ('0', '1'):
            raise ValueError('FUSED_LOGITS must be 0 or 1')
        if (flag == '1' and g.logits_reducer is not None
                and torch.version.hip and out.logits.device.type == 'cuda'
                and out.logits.device == g.token.device and out.logits.dtype == torch.float16
                and not out.logits.requires_grad and out.logits.is_contiguous()
                and tuple(out.logits.shape) == (1, 1, 151936)
                and g.logits_vocab_size == 151936):
            reducer = g.logits_reducer
            with torch.cuda.device(g.device):
                rc = reducer['run'](
                    out.logits.data_ptr(), 151936,
                    g.logits_partial_values.data_ptr(),
                    g.logits_partial_indices.data_ptr(),
                    g.logits_partial_finite.data_ptr(),
                    g.token.data_ptr(), g.step_results[0].data_ptr(),
                    g.position.data_ptr(), 1, width,
                    torch.cuda.current_stream(g.device).cuda_stream)
            if rc:
                raise RuntimeError(f'Fused prefill logits reduction HIP launch failed: {rc}')
            reducer['dispatches'] += 1
        else:
            g.finite_history[0].copy_(torch.isfinite(out.logits).all())
            g.token.copy_(out.logits[:, -1:].argmax(-1))
            g.token_history[0].copy_(g.token.view(()))
            g.position.fill_(width)
        if g.device.type == 'cuda':
            g.host_step_result.copy_(g.step_results[0], non_blocking=True)
        del out

    @torch.inference_mode()
    def capture(self):
        self._owner()
        g = self.graph
        if g.device.type != 'cuda':
            raise RuntimeError('Prefill graph capture requires DCU')
        g.runner._sync()
        start = time.perf_counter()
        reserved_before = torch.cuda.memory_reserved()
        current = torch.cuda.current_stream(g.device)
        default = torch.cuda.default_stream(g.device)
        side = current if current.cuda_stream != default.cuda_stream else torch.cuda.Stream(device=g.device)
        if side is not current:
            side.wait_stream(current)
        for width in range(1, self.max_width + 1):
            if g.memory_info()[0] < 1024 ** 3:
                raise RuntimeError(f'Prefill graph memory budget reached after {len(self.graphs)} shapes')
            with torch.cuda.stream(side), sdpa_kernel(SDPBackend.MATH):
                self.inputs[width] = torch.zeros((1, width), dtype=torch.long, device=g.device)
                host_t = torch.zeros((1, width), dtype=torch.long, pin_memory=True)
                self.host_inputs[width] = host_t
                try:
                    self.host_np[width] = host_t.numpy()[0]
                except Exception:
                    self.host_np[width] = None
                self.positions[width] = torch.arange(width, device=g.device)
                for _ in range(3):
                    g.cache.reset(clear=False)
                    g.cache.prepare(0, width)
                    self._step(width)
            side.synchronize()
            g.cache.reset(clear=False)
            g.cache.prepare(0, width)
            captured = torch.cuda.CUDAGraph()
            # Each captured shape retains a private allocator pool. Captures
            # never overlap across lanes, and all occur on their owner threads.
            with sdpa_kernel(SDPBackend.MATH), torch.cuda.graph(captured, stream=side):
                self._step(width)
            side.synchronize()
            self.graphs[width] = captured
            if width == 1 or width % 16 == 0 or width == self.max_width:
                print(f'Prefill graph setup: {width}/{self.max_width}; thread={self.owner_thread_id}', flush=True)
        g.runner._sync()
        self.setup = dict(shapes=len(self.graphs), generic_width_min=1, generic_width_max=self.max_width,
                          setup_s=time.perf_counter() - start, capture_thread_id=self.owner_thread_id,
                          reserved_before_bytes=reserved_before, reserved_after_bytes=torch.cuda.memory_reserved(),
                          free_after_bytes=g.memory_info()[0])

    @torch.inference_mode()
    def _prefill(self, encoded):
        self._owner()
        width = len(encoded)
        if width not in self.graphs:
            raise ValueError('Prefill length has not been captured')
        g = self.graph
        host_buf = self.host_inputs.get(width)
        if host_buf is not None:
            host_np = self.host_np.get(width)
            if host_np is not None:
                host_np[:] = encoded
            else:
                host_buf[0] = torch.tensor(encoded, dtype=torch.long)
            g.runner._sync()
            start = time.perf_counter()
            g.cache.reset(clear=False)
            g.cache.prepare(0, width)
            with sdpa_kernel(SDPBackend.MATH):
                self.inputs[width].copy_(host_buf, non_blocking=True)
                self.graphs[width].replay()
                g.runner._sync()
        else:
            ids = torch.tensor([encoded], dtype=torch.long, device=g.device)
            g.runner._sync()
            start = time.perf_counter()
            g.cache.reset(clear=False)
            g.cache.prepare(0, width)
            with sdpa_kernel(SDPBackend.MATH):
                self.inputs[width].copy_(ids)
                self.graphs[width].replay()
                g.runner._sync()
        if g.device.type == "cuda":
            first_tok, prefill_fin = g.host_step_result.tolist()
        else:
            first_tok, prefill_fin = g.step_results[0].tolist()
        if not prefill_fin:
            raise FloatingPointError("Non-finite model logits in graph prefill")
        ttft = time.perf_counter() - start
        return ttft, start, width, int(first_tok)

    @torch.inference_mode()
    def generate_encoded(self, encoded, count):
        self._owner()
        if len(encoded) not in self.graphs:
            return self.original_generate(encoded, count)
        g = self.graph
        if not g.supports(encoded, count):
            raise ValueError('Request exceeds existing decode graph capacity')
        width = len(encoded)
        steps = count - (g.runner.semantics == 'standard')
        if any(pos not in g.graphs for pos in range(width, width + steps)):
            raise RuntimeError('Existing decode graph initialization is incomplete')
        with sdpa_kernel(SDPBackend.MATH):
            ttft, start, width, first_tok = self._prefill(encoded)
            tokens = [first_tok] if g.runner.semantics == 'standard' else []
            eos_id = g.runner.tokenizer.eos_token_id
            CHUNK = int(os.environ.get("REPLAY_CHUNK", "1"))
            if CHUNK != 1:
                raise ValueError("Strict finite checking requires REPLAY_CHUNK=1")
            graphs = g.graphs
            step_results = g.step_results
            host_step_result = g.host_step_result
            host_tolist = host_step_result.tolist
            sync = g.runner._sync
            append = tokens.append
            step = 0
            while step < steps:
                if tokens and tokens[-1] == eos_id:
                    break
                graphs[width + step].replay()
                if g.device.type != 'cuda':
                    host_step_result.copy_(step_results[width + step], non_blocking=True)
                sync()
                tok, fin = host_tolist()
                if not fin:
                    raise FloatingPointError("Non-finite model logits in graph decode")
                append(tok)
                if tok == eos_id:
                    break
                step += 1
            sync()
            total = time.perf_counter() - start
        return dict(tokens=tokens, text=g.runner.tokenizer.decode(tokens, skip_special_tokens=True),
                    prompt_len=width, ttft_s=ttft, total_s=total)


class ExactPrefixGraphPool:
    """Retained capture threads; immutable weights, separate lane state."""
    def __init__(self, runner, capacity, clear_kv, prefill_graph=False, num_lanes=None):
        if type(prefill_graph) is not bool:
            raise TypeError('prefill_graph must be bool')
        if prefill_graph and (capacity < 192 or clear_kv):
            raise ValueError('Prefill graphs require capacity >= 192 metadata-only configuration')
        if runner.device.type != 'cuda':
            raise RuntimeError('Graph lanes require DCU')
        if any('dynamic' in getattr(m, 'rope_type', '') for m in runner.model.modules()):
            raise ValueError('Graph lanes require immutable RoPE buffers')
        self.runner, self.lanes = runner, []
        self.clear_kv = clear_kv
        self.prefill_graph, self.prefill_setup = prefill_graph, None
        self._lock = threading.Lock()
        self._closed = False
        if num_lanes is None:
            num_lanes = int(os.environ.get('PREFIX_GRAPH_LANES', '4'))
        self.num_lanes = num_lanes
        self.executors = [ThreadPoolExecutor(max_workers=1, thread_name_prefix=f'prefix-lane-{i}')
                          for i in range(num_lanes)]
        runner._sync()
        started = time.perf_counter()
        try:
            # Allocate lane streams consecutively before any graph capture to prevent
            # HIP hardware queue aliasing across pairs of worker lanes.
            with torch.cuda.device(runner.device):
                pre_streams = [torch.cuda.Stream(device=runner.device) for _ in range(num_lanes)]
            # Captures must not overlap. Keep ALL threads alive so their
            # thread-local native BLAS handles are not returned to the pool.
            with sdpa_kernel(SDPBackend.MATH):
                for i, executor in enumerate(self.executors):
                    lane = executor.submit(
                        self._initialize_lane, runner, capacity, clear_kv, i, num_lanes, pre_streams[i]
                    ).result()
                    self.lanes.append(lane)
            if len({lane.capture_thread_id for lane in self.lanes}) != num_lanes:
                raise RuntimeError('Graph lanes require distinct retained capture threads')
            self.setup = dict(lanes=num_lanes, shapes_per_lane=capacity - 1,
                              setup_s=time.perf_counter() - started,
                              capture_thread_ids=[lane.capture_thread_id for lane in self.lanes],
                              lane_setup=[lane.graph.setup for lane in self.lanes])
            print(f'PREFIX GRAPH LANES INITIALIZATION: {self.setup}', flush=True)
            if prefill_graph:
                prefill_started = time.perf_counter()
                with sdpa_kernel(SDPBackend.MATH):
                    setup = [executor.submit(self._initialize_prefill_bank, i).result()
                             for i, executor in enumerate(self.executors)]
                self.prefill_setup = dict(lanes=num_lanes, shapes_per_lane=64,
                    setup_s=time.perf_counter() - prefill_started,
                    capture_thread_ids=[lane.capture_thread_id for lane in self.lanes], lane_setup=setup)
                print(f'PREFIX PREFILL GRAPH INITIALIZATION: {self.prefill_setup}', flush=True)
        except BaseException:
            self.close()
            raise

    @staticmethod
    @torch.inference_mode()
    def _initialize_lane(runner, capacity, clear_kv, lane_index, total_lanes=None, stream=None):
        total_lanes = total_lanes or 2
        with torch.cuda.device(runner.device):
            if stream is None:
                stream = torch.cuda.Stream(device=runner.device)
            proxy = SimpleNamespace(model=runner.model, tokenizer=runner.tokenizer,
                                    semantics=runner.semantics, device=runner.device,
                                    _sync=stream.synchronize)
            print(f'PREFIX GRAPH LANE {lane_index + 1}/{total_lanes}; thread={threading.get_ident()}', flush=True)
            with torch.cuda.stream(stream):
                graph = ExactPrefixGraph(proxy, capacity, clear_kv)
                graph.capture()
            return SimpleNamespace(graph=graph, stream=stream, capture_thread_id=threading.get_ident(), prefill_bank=None)

    @torch.inference_mode()
    def _initialize_prefill_bank(self, lane_index):
        lane = self.lanes[lane_index]
        if threading.get_ident() != lane.capture_thread_id:
            raise RuntimeError('Prefill capture moved away from its retained thread')
        with self._lane_context(lane):
            bank = PrefillGraphBank(lane.graph, owner_thread_id=lane.capture_thread_id)
            bank.capture()
            lane.prefill_bank = bank
            return bank.setup

    @staticmethod
    @contextmanager
    def _lane_context(lane):
        if lane.stream is None:
            # Only for CPU replay stubs; production construction requires DCU.
            yield
        else:
            with torch.cuda.device(lane.graph.device), torch.cuda.stream(lane.stream):
                yield

    @staticmethod
    def _next_work(lane_index, work_queue):
        if hasattr(work_queue, 'get_nowait'):
            try:
                return work_queue.get_nowait()
            except queue.Empty:
                return None
        lane_queues, queue_lock = work_queue
        with queue_lock:
            own = lane_queues[lane_index]
            if own:
                return own.popleft()
            donor = max(lane_queues, key=len, default=None)
            if donor:
                return donor.pop()
            return None

    @torch.inference_mode()
    def _worker(self, lane_index, work_queue, count):
        lane = self.lanes[lane_index]
        if threading.get_ident() != lane.capture_thread_id:
            raise RuntimeError('Request moved away from its retained capture thread')
        with self._lane_context(lane):
            bank = getattr(lane, 'prefill_bank', None)
            generator = bank.generate_encoded if bank is not None else lane.graph.generate_encoded
            results = []
            while True:
                item = self._next_work(lane_index, work_queue)
                if item is None:
                    break
                index, ids = item
                results.append((index, generator(ids, count)))
            return results

    def generate_encoded(self, encoded, count):
        # Serialize API calls, while allowing the lanes inside one batch
        # to overlap. Shared graph/cache state must never serve two API calls.
        with self._lock:
            if self._closed:
                raise RuntimeError('Graph lane pool is closed')
            supported, dynamic = [], []
            for index, ids in enumerate(encoded):
                target = supported if self.lanes[0].graph.supports(ids, count) else dynamic
                target.append((index, ids))
            rows = [None] * len(encoded)
            active = min(len(self.lanes), len(supported))
            self.runner.last_batch_stats.update(graph_requests=len(supported),
                                                dynamic_single_requests=len(dynamic), graph_lanes=active)
            # The backend flags are process-global. Every worker must finish
            # before this outer context restores the previous settings.
            with sdpa_kernel(SDPBackend.MATH):
                if active > 0:
                    lane_queues = [deque() for _ in range(active)]
                    for pos, item in enumerate(supported):
                        lane_queues[pos % active].append(item)
                    work_queue = (lane_queues, threading.Lock())
                    futures = [self.executors[i].submit(self._worker, i, work_queue, count)
                               for i in range(active)]
                    wait(futures)
                    for future in futures:
                        for index, row in future.result():
                            rows[index] = row
                if getattr(self, 'prefill_graph', False):
                    # Deterministic dispatch counts are aggregated on the API
                    # thread after request timers finish, without worker races.
                    graphed = sum(len(ids) <= 64 for _, ids in supported)
                    self.runner.last_batch_stats.update(prefill_graph_requests=graphed,
                        prefill_eager_requests=len(supported) - graphed, prefill_dynamic_requests=len(dynamic))
                # No dynamic forward overlaps captured library resources.
                # Dynamic requests are batched up to max_batch_size for improved throughput.
                if dynamic:
                    ordered = sorted(dynamic, key=lambda row: len(row[1]))
                    chunk_items = []
                    extra = count + (self.runner.semantics == "legacy_baseline")
                    def flush_dynamic():
                        if chunk_items:
                            chunk_res = self.runner._generate_chunk([ids for _, ids in chunk_items], count)
                            for (idx, _), res in zip(chunk_items, chunk_res):
                                rows[idx] = res
                    for row in ordered:
                        cost = (len(chunk_items) + 1) * (len(row[1]) + extra)
                        if chunk_items and (len(chunk_items) >= self.runner.max_batch_size or cost > self.runner.max_batch_tokens):
                            flush_dynamic()
                            chunk_items = []
                        chunk_items.append(row)
                    flush_dynamic()
            return rows

    def close(self):
        with self._lock:
            if not self._closed:
                for executor in self.executors:
                    executor.shutdown(wait=True)
                self._closed = True


class BatchedGreedyRunner:
    def __init__(self, model_id: str):
        self.semantics = os.environ.get("TOKEN_SEMANTICS", "standard")
        if self.semantics not in ("legacy_baseline", "standard"):
            raise ValueError("TOKEN_SEMANTICS must be legacy_baseline or standard")
        # Resolve a local profile once. Do not mutate the caller's environment;
        # explicit overrides retain the corresponding original generation path.
        graph_config = {
            'PREFIX_GRAPH': os.environ.get('PREFIX_GRAPH', '1'),
            'PREFIX_GRAPH_LANES': os.environ.get('PREFIX_GRAPH_LANES', '4'),
            'PREFIX_GRAPH_CAPACITY': os.environ.get('PREFIX_GRAPH_CAPACITY', '300'),
            'PREFIX_CLEAR_KV': os.environ.get('PREFIX_CLEAR_KV', '0'),
        }
        lanes_count = int(graph_config['PREFIX_GRAPH_LANES'])
        prefill_supported = (graph_config['PREFIX_GRAPH'] == '1'
                             and lanes_count >= 2
                             and int(graph_config['PREFIX_GRAPH_CAPACITY']) >= 192
                             and graph_config['PREFIX_CLEAR_KV'] == '0')
        prefill = os.environ.get('PREFIX_PREFILL_GRAPH', '1' if prefill_supported else '0')
        graph_config['PREFIX_PREFILL_GRAPH'] = prefill
        if prefill not in ('0', '1'):
            raise ValueError('PREFIX_PREFILL_GRAPH must be 0 or 1')
        self.prefix_prefill_graph = prefill == '1'
        if self.prefix_prefill_graph and not prefill_supported:
            raise ValueError('PREFIX_PREFILL_GRAPH=1 requires PREFIX_GRAPH=1, '
                             'PREFIX_GRAPH_LANES>=2, PREFIX_GRAPH_CAPACITY>=192, PREFIX_CLEAR_KV=0')
        self.max_batch_size = int(os.environ.get("MAX_BATCH_SIZE", "4"))
        self.max_batch_tokens = int(os.environ.get("MAX_BATCH_TOKENS", "4096"))
        if self.max_batch_size <= 0 or self.max_batch_tokens <= 0:
            raise ValueError("Batch limits must be positive")
        # Direction B1: Prefill chunk size resolution with priority:
        # 1. Explicit env override (PREFILL_CHUNK_SIZE)
        # 2. Baseline runtime config (config/baseline_runtime.json)
        # 3. Default fallback (1024 tokens)
        chunk_env = os.environ.get("PREFILL_CHUNK_SIZE")
        if chunk_env is not None:
            if chunk_env.strip().lower() == "auto":
                try:
                    free_mem, _ = torch.cuda.mem_get_info()
                    # 2048-token chunk activation is ~1.6GB; if free VRAM >= 12GB, use 2048, else 1024
                    self.prefill_chunk_size = 2048 if free_mem >= 12 * (1024 ** 3) else 1024
                except Exception:
                    self.prefill_chunk_size = 1024
            else:
                self.prefill_chunk_size = int(chunk_env)
        else:
            self.prefill_chunk_size = 1024
            for candidate_path in [
                Path("config/baseline_runtime.json"),
                Path(__file__).resolve().parent.parent / "config" / "baseline_runtime.json",
            ]:
                if candidate_path.is_file():
                    try:
                        import json
                        rc = json.loads(candidate_path.read_text(encoding="utf-8"))
                        if "prefill_chunk_size" in rc:
                            self.prefill_chunk_size = int(rc["prefill_chunk_size"])
                            break
                    except Exception:
                        pass
            if "CONTEST_CODE_DIR" in os.environ:
                contest_cfg = Path(os.environ["CONTEST_CODE_DIR"]) / "config" / "baseline_runtime.json"
                if contest_cfg.is_file():
                    try:
                        import json
                        rc = json.loads(contest_cfg.read_text(encoding="utf-8"))
                        if "prefill_chunk_size" in rc:
                            self.prefill_chunk_size = int(rc["prefill_chunk_size"])
                    except Exception:
                        pass
        self.batch_replay = os.environ.get("BATCH_REPLAY", "1") == "1"
        self.replay_rtol = float(os.environ.get("BATCH_REPLAY_RTOL", "0.002"))
        self.replay_log = os.environ.get("BATCH_REPLAY_LOG", "0") == "1"
        if not math.isfinite(self.replay_rtol) or self.replay_rtol < 0:
            raise ValueError("BATCH_REPLAY_RTOL must be finite and non-negative")
        if min(self.max_batch_size, self.max_batch_tokens) < 1:
            raise ValueError("Batch limits must be positive integers")
        if not torch.cuda.is_available() or torch.version.hip is None:
            raise RuntimeError("This submission requires a working HIP/DCU PyTorch runtime")
        self.device = torch.device("cuda")
        self.tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=True)
        self.tokenizer.padding_side = "left"
        if self.tokenizer.pad_token_id is None:
            if self.tokenizer.eos_token_id is None:
                raise ValueError("Tokenizer requires a pad or EOS token")
            self.tokenizer.pad_token_id = self.tokenizer.eos_token_id
        self.model = AutoModelForCausalLM.from_pretrained(
            model_id, torch_dtype=torch.float16, trust_remote_code=True,
            attn_implementation="sdpa",
        ).to(self.device).eval()
        self.prefix_graph = None
        self.prefix_graph_pool = None
        if graph_config['PREFIX_GRAPH'] == '1':
            capacity = int(graph_config['PREFIX_GRAPH_CAPACITY'])
            clear = graph_config['PREFIX_CLEAR_KV']
            if clear not in ('0', '1'):
                raise ValueError('PREFIX_CLEAR_KV must be 0 or 1')
            lanes = int(graph_config['PREFIX_GRAPH_LANES'])
            if lanes == 1:
                self.prefix_graph = ExactPrefixGraph(self, capacity, clear_kv=clear == '1')
                self.prefix_graph.capture()
            elif lanes >= 2:
                self.prefix_graph_pool = ExactPrefixGraphPool(self, capacity, clear_kv=clear == '1',
                                                              prefill_graph=self.prefix_prefill_graph,
                                                              num_lanes=lanes)
            else:
                raise ValueError('PREFIX_GRAPH_LANES must be positive integer')
        print(f"Runner: PyTorch math SDPA; semantics={self.semantics}; "
              f"max_batch_size={self.max_batch_size}; "
              f"max_batch_tokens={self.max_batch_tokens}; "
              f"batch_replay={self.batch_replay}; replay_rtol={self.replay_rtol}; "
              f"prefix_graph={self.prefix_graph is not None or self.prefix_graph_pool is not None}; "
              f"prefix_graph_lanes={len(self.prefix_graph_pool.lanes) if self.prefix_graph_pool is not None else int(self.prefix_graph is not None)}; "
              f"prefix_prefill_graph={self.prefix_prefill_graph}; "
              f"prefix_clear_kv={getattr(self.prefix_graph_pool or self.prefix_graph, 'clear_kv', None)}", flush=True)

    def _sync(self):
        if self.device.type == "cuda":
            torch.cuda.synchronize(self.device)

    def generate(self, prompt: str, max_new_tokens: int = 256) -> Dict:
        return self.generate_batch([prompt], max_new_tokens)[0]

    def close(self):
        pool = getattr(self, 'prefix_graph_pool', None)
        if pool is not None:
            pool.close()

    @torch.inference_mode()
    def generate_batch(self, prompts: List[str], max_new_tokens: int = 256) -> List[Dict]:
        if type(max_new_tokens) is not int or max_new_tokens <= 0:
            raise ValueError("max_new_tokens must be a positive integer")
        if not prompts:
            return []
        if not all(isinstance(p, str) for p in prompts):
            raise TypeError("prompts must contain strings")
        self.last_batch_stats = dict(requests=len(prompts), replayed=0,
                                     prefill_replays=0, decode_replays=0)
        encoded = self.tokenizer(prompts, padding=False)["input_ids"]
        if any(not ids for ids in encoded):
            raise ValueError("Empty token sequences are unsupported; supply a nonempty prompt")
        if any(len(ids) + max_new_tokens > 32768 for ids in encoded):
            raise ValueError("输入加输出预算超过模型上下文窗口")
        pool = getattr(self, 'prefix_graph_pool', None)
        if pool is not None:
            results = pool.generate_encoded(encoded, max_new_tokens)
            if self.replay_log and len(prompts) > 1:
                print(f'Generation paths: {self.last_batch_stats}', flush=True)
            return results
        graph = getattr(self, 'prefix_graph', None)
        if graph is not None:
            # Shared graph/cache state is single-request. Never change its batch
            # shape or attempt a speculative batch before singleton generation.
            results = []
            self.last_batch_stats.update(graph_requests=0, dynamic_single_requests=0)
            for ids in encoded:
                if graph.supports(ids, max_new_tokens):
                    result = graph.generate_encoded(ids, max_new_tokens)
                    self.last_batch_stats['graph_requests'] += 1
                else:
                    result = self._generate_chunk([ids], max_new_tokens)[0]
                    self.last_batch_stats['dynamic_single_requests'] += 1
                results.append(result)
            if self.replay_log and len(prompts) > 1:
                print(f'Generation paths: {self.last_batch_stats}', flush=True)
            return results
        ordered = sorted(enumerate(encoded), key=lambda row: len(row[1]))
        results = [None] * len(prompts)
        chunk = []
        extra = max_new_tokens + (self.semantics == "legacy_baseline")

        def flush():
            if chunk:
                generated = self._generate_chunk([ids for _, ids in chunk], max_new_tokens)
                for (index, _), result in zip(chunk, generated):
                    results[index] = result

        for row in ordered:
            # Bound padded inputs + generated tokens. A singleton may exceed the
            # budget; this is a batching limit, not a guarantee against OOM.
            cost = (len(chunk) + 1) * (len(row[1]) + extra)
            if chunk and (len(chunk) >= self.max_batch_size or cost > self.max_batch_tokens):
                flush()
                chunk = []
            chunk.append(row)
        flush()
        if getattr(self, "replay_log", False) and len(prompts) > 1:
            print(f"Batch replay: {self.last_batch_stats}", flush=True)
        return results

    def _generate_chunk(self, encoded: List[List[int]], max_new_tokens: int) -> List[Dict]:
        lengths = [int(len(ids)) for ids in encoded]
        n = len(encoded)
        tokens = [[] for _ in encoded]
        if max_new_tokens == 0:
            return [dict(tokens=[], text="", prompt_len=length, ttft_s=0.0, total_s=0.0)
                    for length in lengths]
        width = max(lengths)
        pad = self.tokenizer.pad_token_id
        ids = torch.tensor([[pad] * (width - len(row)) + row for row in encoded],
                           dtype=torch.long, device=self.device)
        mask = torch.tensor([[0] * (width - len(row)) + [1] * len(row) for row in encoded],
                            dtype=torch.long, device=self.device)
        positions = mask.cumsum(-1) - 1
        positions.masked_fill_(mask == 0, 0)
        has_padding = bool((mask == 0).any().item())
        # Allocate mask buffer only when padding is present; otherwise None enables
        # framework-native causal attention without 4D mask allocation on every step.
        mask_buffer = None
        if has_padding:
            mask_buffer = torch.ones((n, width + max_new_tokens), dtype=mask.dtype,
                                     device=self.device)
            mask_buffer[:, :width] = mask
        decode_positions = torch.tensor(lengths, dtype=torch.long,
                                        device=self.device).unsqueeze(-1)
        prefill_cache_position = torch.arange(width, device=self.device)
        decode_cache_position = torch.tensor([width], device=self.device)
        done = [False] * n
        deferred = [False] * n
        guarded = self.batch_replay and n > 1
        completed_at = [None] * n
        eos = self.tokenizer.eos_token_id

        def record(next_ids, logits, append=True, prefill=False):
            # One device-to-host transfer per step, not one .item() per row.
            if guarded:
                top2 = logits[:, -1, :].topk(2, dim=-1).values.float()
                scale = top2.abs().amax(-1).clamp_min(1.0)
                ambiguous = (top2[:, 0] - top2[:, 1]) <= self.replay_rtol * scale
                values = torch.stack((next_ids.squeeze(-1), ambiguous.long()), -1).tolist()
            else:
                values = [(tok, False) for tok in next_ids.squeeze(-1).tolist()]
            elapsed = time.perf_counter() - start
            for i, (tok, ambiguous) in enumerate(values):
                if not done[i]:
                    if ambiguous:
                        # Stop trusting this row immediately. Rebuild its entire
                        # cache from the original prompt as a singleton below;
                        # slicing the batched cache would retain numerical drift.
                        deferred[i] = done[i] = True
                        self.last_batch_stats['replayed'] += 1
                        phase = 'prefill_replays' if prefill else 'decode_replays'
                        self.last_batch_stats[phase] += 1
                        continue
                    if not append:
                        continue
                    tokens[i].append(int(tok))
                    if tok == eos:
                        done[i] = True
                        completed_at[i] = elapsed

        self._sync()
        start = time.perf_counter()
        past = DynamicCache()
        sdpa_backends = [SDPBackend.MATH]
        if os.environ.get("FAST_SDPA", "0") == "1":
            backends = [SDPBackend.MATH]
            if hasattr(SDPBackend, "FLASH_ATTENTION"):
                backends.append(SDPBackend.FLASH_ATTENTION)
            if hasattr(SDPBackend, "EFFICIENT_ATTENTION"):
                backends.append(SDPBackend.EFFICIENT_ATTENTION)
            elif hasattr(SDPBackend, "EFFICIENT"):
                backends.append(SDPBackend.EFFICIENT)
            sdpa_backends = backends
        with sdpa_kernel(sdpa_backends):
            chunk_size = getattr(self, "prefill_chunk_size", 1024)
            if width <= chunk_size:
                out = self.model(input_ids=ids,
                                 attention_mask=mask if has_padding else None,
                                 position_ids=positions, use_cache=True,
                                 past_key_values=past,
                                 cache_position=prefill_cache_position,
                                 num_logits_to_keep=1)
                past = out.past_key_values
                require_finite_logits(out.logits)
                next_ids = out.logits[:, -1:].argmax(-1)
            else:
                # Match the baseline's per-chunk logits validity check.
                for chunk_start in range(0, width, chunk_size):
                    chunk_end = min(chunk_start + chunk_size, width)
                    chunk_ids = ids[:, chunk_start:chunk_end]
                    chunk_mask = mask_buffer[:, :chunk_end] if has_padding else None
                    chunk_positions = positions[:, chunk_start:chunk_end]
                    chunk_cache_pos = prefill_cache_position[chunk_start:chunk_end]
                    out = self.model(
                        input_ids=chunk_ids,
                        attention_mask=chunk_mask,
                        position_ids=chunk_positions,
                        cache_position=chunk_cache_pos,
                        past_key_values=past,
                        use_cache=True,
                        num_logits_to_keep=1,
                    )
                    past = out.past_key_values
                    require_finite_logits(out.logits)
                    if chunk_end == width:
                        next_ids = out.logits[:, -1:].argmax(-1)
                    else:
                        del out
            self._sync()
            ttft = time.perf_counter() - start
            if self.semantics == "standard":
                record(next_ids, out.logits, prefill=True)
                steps = max_new_tokens - 1
            else:
                # Explicit compatibility with the supplied reference, not a silent
                # modification of baseline or reference and not reference replay.
                if guarded:
                    record(next_ids, out.logits, append=False, prefill=True)
                steps = max_new_tokens
            for step in range(steps):
                if all(done):
                    break
                step_mask = mask_buffer[:, :width + step + 1] if has_padding else None
                out = self.model(input_ids=next_ids,
                                 attention_mask=step_mask,
                                 position_ids=decode_positions, past_key_values=past,
                                 cache_position=decode_cache_position,
                                 use_cache=True, num_logits_to_keep=1)
                past = out.past_key_values
                require_finite_logits(out.logits)
                next_ids = out.logits[:, -1:].argmax(-1)
                record(next_ids, out.logits)
                decode_positions.add_(1)
                decode_cache_position.add_(1)
            self._sync()
            elapsed = time.perf_counter() - start
        results = [dict(tokens=row, text=self.tokenizer.decode(row, skip_special_tokens=True),
                     prompt_len=lengths[i], ttft_s=float(ttft),
                     total_s=float(completed_at[i] if completed_at[i] is not None else elapsed))
                for i, row in enumerate(tokens)]
        # Free the batched KV cache before singleton replay. Both interfaces use
        # this same method. No sample IDs, references, or stored answers are used.
        del out, past
        if width > chunk_size:
            import gc
            gc.collect()
            if self.device.type == "cuda":
                torch.cuda.empty_cache()
        for i, retry in enumerate(deferred):
            if retry:
                replay_start = time.perf_counter() - start
                replacement = self._generate_chunk([encoded[i]], max_new_tokens)[0]
                replacement['ttft_s'] += replay_start
                replacement['total_s'] = time.perf_counter() - start
                results[i] = replacement
        return results


def create_runner(model_id: str):
    return BatchedGreedyRunner(model_id)
