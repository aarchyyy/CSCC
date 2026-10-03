# ============================================================================
# 第二题 ns_spmm 算子 —— 构建与复现脚本
#
# 目标平台：海光 DCU（DTK / ROCm，hipcc）
#
# 常用目标：
#   make              构建全部二进制
#   make test         构建并跑正确性（内置用例 + 数据集/*.bin + dynamic/*.bin）
#   make bench        构建并跑性能基准（相对官方朴素基线的加速比与 GFLOP/s）
#   make probe        构建并跑硬件探针（设备参数 + 三类访存带宽上界）
#   make ab           跑编译开关的 A/B 响应面（bench/ab_variants.sh）
#   make check        一键：probe -> test -> bench（等价于 交付包/bench/run_all.sh）
#   make clean
#
# 可用变量覆盖：
#   HIPCC=hipcc  ARCH=gfx906  ITERS=200  BUILD=/path/to/build  IMPL=/path/to/impl.hip
#
# 在 x86 主机上做纯正确性调试（无需 DCU，走 仿真/ 的 HIP mock）：
#   make test HIPCC=g++ HIFLAGS="-std=c++17 -O2 -x c++" \
#        IARGS="-I../仿真/include -I../测试代码"
#   -x c++ 是必需的：g++ 不认 .hip 后缀，会把它当链接器脚本。hipcc 认，故默认不带。
#   仿真下性能数值无意义，只能验正确性。
#
# 【本文件的 recipe 一律用 ASCII】
#   注释可以用中文，但命令行文本不用 —— 不只是风格问题：
#   在非 UTF-8 代码页的终端里，中文被误解码时字节会吃掉引号，
#   导致 shell 报 "unexpected EOF while looking for matching"。
#   目标机是 Linux/UTF-8 本来没事，但那样这份脚本就无法在本地验证了。
# ============================================================================

HIPCC    ?= hipcc
ARCH     ?=
ITERS    ?= 100

# 本 Makefile 位于 交付包/，因此 PKG=交付包/，ROOT=problem-2/
PKG      := $(patsubst %/,%,$(dir $(abspath $(lastword $(MAKEFILE_LIST)))))
ROOT     := $(abspath $(PKG)/..)
TEST_DIR ?= $(ROOT)/测试代码
DATA_DIR ?= $(ROOT)/数据集
BUILD    ?= $(PKG)/build
IMPL     ?= $(PKG)/submission/solution_template.hip

HIFLAGS  ?= -O3 -std=c++17
IARGS    ?= -I$(TEST_DIR)
ARCH_ARG := $(if $(ARCH),--offload-arch=$(ARCH),)

BIN_TEST := $(BUILD)/test_spmm
BIN_CTR  := $(BUILD)/test_contract
BIN_PROBE:= $(BUILD)/probe_device

# 只在解析期用来判断"数据集是否为空"
DATA_BIN := $(wildcard $(DATA_DIR)/*.bin)
DYN_BIN  := $(wildcard $(DATA_DIR)/dynamic/*.bin)

.PHONY: all test bench probe ab check clean ensure-data help

all: $(BIN_TEST) $(BIN_CTR) $(BIN_PROBE)

$(BUILD):
	@mkdir -p $(BUILD)

$(BIN_TEST): $(IMPL) $(TEST_DIR)/test_spmm.hip | $(BUILD)
	$(HIPCC) $(ARCH_ARG) $(HIFLAGS) $(IARGS) $^ -o $@

$(BIN_CTR): $(IMPL) $(PKG)/test/test_contract.hip | $(BUILD)
	$(HIPCC) $(ARCH_ARG) $(HIFLAGS) $(IARGS) $^ -o $@

# 探针也带上 $(IARGS)：真机上只是多一个无用的 -I（HIP 头在默认搜索路径里），
# 但本地走 mock 时必须靠它找到 仿真/include/hip/hip_runtime.h。
$(BIN_PROBE): $(PKG)/bench/probe_device.hip | $(BUILD)
	$(HIPCC) $(ARCH_ARG) $(HIFLAGS) $(IARGS) $^ -o $@

# ---------------------------------------------------------------------------
# 数据集按 seed=0 确定性生成，不入库（体积大且可重建）。
# 首次在远程运行时必须就地补上，否则正确性会静默退化成只有内置 4 个用例：
# "跑通了"不等于"测到了"。
#
# 用"当前 .bin 列表为空"判断，而不是哨兵文件 —— 哨兵会过期
# （数据被删了哨兵还在，于是不再重建），而列表不会。
# ---------------------------------------------------------------------------
ensure-data:
	@if [ -z "$(DATA_BIN)$(DYN_BIN)" ]; then \
	    echo "[data] dataset empty -> regenerate with --seed 0"; \
	    mkdir -p "$(DATA_DIR)"; \
	    ok=0; \
	    for c in python3 python; do \
	        command -v $$c >/dev/null 2>&1 || continue; \
	        if $$c "$(DATA_DIR)/generate_dataset.py" --outdir "$(DATA_DIR)" --seed 0; then ok=1; break; fi; \
	    done; \
	    [ $$ok -eq 1 ] || echo "[data][WARN] regenerate failed (numpy missing?) - builtin cases only"; \
	fi

# ---------------------------------------------------------------------------
# 数据集清单用 shell 通配而非 make 的 $(wildcard)：$(wildcard) 在解析期就定型了，
# ensure-data 刚生成的文件它看不见，于是这一轮白生成。
#
# 抽取用 ASCII 锚点而非中文标签：
#   · 正确性行是 "  正确性: PASS  (max_abs_err=..)"  -> 锚 max_abs_err=
#   · 性能行是   "  性能: .. 加速比=..x 吞吐=.. GFLOP/s" -> 锚 GFLOP/s
# 两个锚点在各自的输出里都唯一，且与终端代码页无关 ——
# 中文标签在非 UTF-8 终端会被误解码，连 grep 都匹配不上。
# ---------------------------------------------------------------------------
define run_cases
	for f in "$(DATA_DIR)"/*.bin "$(DATA_DIR)"/dynamic/*.bin; do \
	    [ -e "$$f" ] || continue; \
	    printf '  %-34s ' "$$(basename $$f .bin)"; \
	    $(1) "$$f" | grep -aF '$(2)' | head -1 | sed 's/^ *//'; \
	done
endef

# 依赖里必须带上 $(BIN_CTR)：否则契约测试根本没被构建，
# 下面那句 -x 守卫会安静地跳过它 —— "跑通了"却少测了一整类失效模式。
test: $(BIN_TEST) $(BIN_CTR) ensure-data
	@echo "================ correctness ================"
	$(BIN_TEST) --correctness-only
	@$(call run_cases,$(BIN_TEST) --correctness-only,max_abs_err=)
	@echo "================ interface contract ================"
	$(BIN_CTR)
	@echo "LOCAL CORRECTNESS DONE"

bench: $(BIN_TEST) ensure-data
	@echo "================ benchmark (ITERS=$(ITERS)) ================"
	$(BIN_TEST) --bench --iters $(ITERS)
	@$(call run_cases,$(BIN_TEST) --bench --iters $(ITERS),GFLOP/s)

probe: $(BIN_PROBE)
	@echo "================ 硬件探针 ================"
	$(BIN_PROBE)

ab: ensure-data
	@ITERS=$(ITERS) bash "$(PKG)/bench/ab_variants.sh"

check:
	@ITERS=$(ITERS) bash "$(PKG)/bench/run_all.sh"

clean:
	rm -rf $(BUILD)

help:
	@sed -n '2,26p' $(lastword $(MAKEFILE_LIST))
