# 海光 DCU SpMM 独立构建 Makefile
HIPCC ?= /opt/dtk/bin/hipcc
ARCH ?= gfx906
CXXFLAGS ?= -O3 -std=c++17 --offload-arch=$(ARCH) -I../1_源代码

TARGET = test_spmm
SRCS = ../1_源代码/test_spmm.hip ../1_源代码/solution_template.hip

all: $(TARGET)

$(TARGET): $(SRCS)
	$(HIPCC) $(CXXFLAGS) -o $@ $(SRCS)

clean:
	rm -f $(TARGET)

run: $(TARGET)
	./$(TARGET)

.PHONY: all clean run

