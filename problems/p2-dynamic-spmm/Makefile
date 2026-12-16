# Hygon DCU Dynamic SpMM (ns_spmm) Standalone Makefile
HIPCC ?= $(shell command -v hipcc 2>/dev/null || echo /opt/dtk/bin/hipcc)
AUTO_ARCH := $(shell rocminfo 2>/dev/null | awk '/^[[:space:]]*Name:[[:space:]]*gfx/{print $$2; exit}')
ARCH ?= $(if $(AUTO_ARCH),$(AUTO_ARCH),gfx906)
CXXFLAGS ?= -O3 -DNDEBUG -std=c++17 --offload-arch=$(ARCH) -Isrc

TARGET = test_spmm
SRCS = src/test_spmm.hip src/solution_template.hip

all: $(TARGET)

$(TARGET): $(SRCS) src/ns_spmm.h
	$(HIPCC) $(CXXFLAGS) -o $@ $(SRCS)

clean:
	rm -f $(TARGET)

run: $(TARGET)
	./$(TARGET)

.PHONY: all clean run
