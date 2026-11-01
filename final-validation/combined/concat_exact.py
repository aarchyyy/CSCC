"""Bounded Qwen2 gate/up concatenation, isolated from the frozen submission.

Each original row-contiguous gate/up pair is copied once to [gate; up] before
capture. Supported singleton inference replaces only those two projections;
the original activation, FP16 multiply and down projection remain separate.
Changing BLAS's output dimension can change rounding, so full token validation
is required even though the copied weights are checked byte for byte.

Install and select only while all model users are idle. The controller retains
packed storage after restoring forwards: destroy every captured graph before
releasing the controller. No counters are updated during threaded inference.
"""
from __future__ import annotations

import time
from typing import Any

import torch
import torch.nn.functional as F


INPUT_FEATURES = 1536
INTERMEDIATE_FEATURES = 8960
EXPECTED_LAYERS = 28


class ConcatExact:
    """Reversible forward wrappers, with one 1.436 GiB packed weight workset."""

    def __init__(self, model: torch.nn.Module):
        self.entries: list[dict[str, Any]] = []
        self.enabled = True
        self.closed = False
        self.preparation: dict[str, Any] = {}
        layers = getattr(getattr(model, "model", model), "layers", None)
        if layers is None or len(layers) != EXPECTED_LAYERS:
            raise ValueError("Expected 28 Qwen2 decoder layers")
        devices = set()
        # Validate every layer before copying weights or replacing any forward.
        for index, layer in enumerate(layers):
            mlp = getattr(layer, "mlp", None)
            if mlp is None or type(mlp).__name__ != "Qwen2MLP":
                raise TypeError(f"Layer {index}: expected Qwen2MLP")
            if not callable(getattr(mlp, "act_fn", None)):
                raise TypeError(f"Layer {index}: missing original activation")
            linears = {}
            for kind, shape in (
                ("gate_proj", (INTERMEDIATE_FEATURES, INPUT_FEATURES)),
                ("up_proj", (INTERMEDIATE_FEATURES, INPUT_FEATURES)),
                ("down_proj", (INPUT_FEATURES, INTERMEDIATE_FEATURES)),
            ):
                linear = getattr(mlp, kind, None)
                if type(linear) is not torch.nn.Linear:
                    raise TypeError(f"Layer {index} {kind}: expected torch.nn.Linear")
                weight = linear.weight
                if (tuple(weight.shape) != shape
                        or linear.in_features != shape[1]
                        or linear.out_features != shape[0]
                        or weight.dtype != torch.float16
                        or weight.device.type != "cuda"
                        or not weight.is_contiguous()
                        or weight.storage_offset() != 0
                        or linear.bias is not None):
                    raise ValueError(f"Layer {index} {kind}: unsupported metadata")
                if kind != "down_proj" and getattr(linear.forward, "__func__", None) is not torch.nn.Linear.forward:
                    raise ValueError(f"Layer {index} {kind}: custom projection forward")
                devices.add(weight.device)
                linears[kind] = {
                    "module": linear, "weight": weight, "version": weight._version,
                    "data_ptr": weight.data_ptr(), "shape": shape,
                    "forward": linear.forward,
                }
            self.entries.append({
                "layer_index": index, "layer": layer, "mlp": mlp,
                "original_forward": mlp.forward, "act_fn": mlp.act_fn,
                "linears": linears,
            })
        if len(devices) != 1:
            raise ValueError("All Qwen2 MLP weights must share one CUDA/HIP device")
        self.device = next(iter(devices))
        torch.cuda.synchronize(self.device)
        before = torch.cuda.memory_allocated(self.device)
        started = time.perf_counter()
        try:
            with torch.no_grad():
                for entry in self.entries:
                    gate = entry["linears"]["gate_proj"]["weight"]
                    up = entry["linears"]["up_proj"]["weight"]
                    packed = torch.cat((gate, up), dim=0)
                    if (packed.shape != (2 * INTERMEDIATE_FEATURES, INPUT_FEATURES)
                            or packed.stride() != (INPUT_FEATURES, 1)
                            or packed.dtype != torch.float16
                            or packed.device != self.device):
                        raise ValueError("Concatenation changed original row layout")
                    for offset, original in ((0, gate), (INTERMEDIATE_FEATURES, up)):
                        split = packed.narrow(0, offset, INTERMEDIATE_FEATURES)
                        # Compare raw FP16 bits, including signed zero and NaN payload.
                        if not torch.equal(original.view(torch.int16), split.view(torch.int16)):
                            raise ValueError(f"Layer {entry['layer_index']}: weight byte mismatch")
                    entry["packed"] = packed
            torch.cuda.synchronize(self.device)
            after = torch.cuda.memory_allocated(self.device)
            self.preparation = {
                "layers": EXPECTED_LAYERS,
                "projections": 2 * EXPECTED_LAYERS,
                "packed_shape_per_layer": [2 * INTERMEDIATE_FEATURES, INPUT_FEATURES],
                "packed_stride_per_layer": [INPUT_FEATURES, 1],
                "packed_tensor_bytes": sum(e["packed"].numel() * e["packed"].element_size()
                                           for e in self.entries),
                "device": str(self.device), "dtype": "torch.float16",
                "weight_bits_checked": True,
                "original_parameters_retained": True,
                "allocated_before_bytes": before, "allocated_after_bytes": after,
                "allocated_extra_bytes": after - before,
                "prepare_s": time.perf_counter() - started,
                "scope": "Only singleton FP16 inference; multirow/training/autocast use saved forward",
            }
            for entry in self.entries:
                entry["wrapper"] = self._make_forward(entry)
                entry["mlp"].forward = entry["wrapper"]
        except BaseException:
            self.close_restore()
            raise

    def _supports(self, entry: dict[str, Any], x: Any) -> bool:
        mlp = entry["mlp"]
        if (not isinstance(x, torch.Tensor)
                or mlp.training or torch.is_grad_enabled() or x.requires_grad
                or torch.is_autocast_enabled()
                or x.device != self.device or x.dtype != torch.float16
                or x.ndim < 1 or x.shape[-1] != INPUT_FEATURES
                or x.numel() != INPUT_FEATURES or not x.is_contiguous()
                or entry["layer"].mlp is not mlp
                or mlp.act_fn is not entry["act_fn"]):
            return False
        module_state = torch.nn.modules.module
        if (module_state._global_forward_pre_hooks or module_state._global_forward_hooks
                or module_state._global_backward_hooks):
            return False
        for kind, original in entry["linears"].items():
            linear, weight = original["module"], original["weight"]
            if (getattr(mlp, kind) is not linear or linear.training
                    or linear.weight is not weight or linear.bias is not None
                    or weight._version != original["version"]
                    or weight.data_ptr() != original["data_ptr"]
                    or weight.device != self.device or weight.dtype != torch.float16
                    or tuple(weight.shape) != original["shape"]
                    or not weight.is_contiguous()
                    or linear.forward != original["forward"]):
                return False
            # Gate/up calls are bypassed; hooks must retain their original behavior.
            if kind != "down_proj" and (linear._forward_pre_hooks or linear._forward_hooks
                                        or linear._backward_hooks):
                return False
        return True

    def _make_forward(self, entry: dict[str, Any]):
        def forward(x):
            if self.enabled and not self.closed and self._supports(entry, x):
                projected = F.linear(x, entry["packed"], None)
                gate = projected.narrow(-1, 0, INTERMEDIATE_FEATURES)
                up = projected.narrow(-1, INTERMEDIATE_FEATURES, INTERMEDIATE_FEATURES)
                return entry["mlp"].down_proj(entry["act_fn"](gate) * up)
            return entry["original_forward"](x)
        return forward

    def select(self, mode: str) -> None:
        if self.closed:
            raise RuntimeError("Concat controller was restored and closed")
        if mode not in ("native", "concat"):
            raise ValueError(f"Invalid concat mode {mode!r}")
        self.enabled = mode == "concat"

    def close_restore(self) -> None:
        """Restore forwards without freeing storage referenced by captured graphs."""
        for entry in self.entries:
            if "wrapper" in entry:
                entry["mlp"].forward = entry["original_forward"]
        self.enabled = False
        self.closed = True


def install(model: torch.nn.Module) -> ConcatExact:
    return ConcatExact(model)
