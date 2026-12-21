# KCI-20 portable build (GNU make). CMakeLists.txt is the cross-platform alternative.
# Copyright 2026 snider967. Licensed under the Apache License, Version 2.0.

CC      ?= cc
CFLAGS  ?= -O2
WARN    := -std=c11 -Wall -Wextra -Wpedantic -Wconversion -Wshadow -Wstrict-prototypes
CPPFLAGS += -Iinclude
BUILD   ?= build

LIB_SRC := src/core/kci_round.c src/core/kci_deck.c src/core/kci_stream.c src/core/kci_poly1305.c src/core/kci_aead.c src/core/kci_chunked.c src/core/kci_sha256.c src/simd/kci_avx2.c src/simd/kci_neon.c src/simd/kci_poly1305_avx2.c src/simd/kci_poly1305_neon.c src/simd/kci_sha256_hw.c src/util/kci_wipe.c
LIB_OBJ := $(LIB_SRC:%.c=$(BUILD)/%.o)
LIB     := $(BUILD)/libkci.a
TEST    := $(BUILD)/test_kci
CLI     := $(BUILD)/kci
CLI_SRC := cli/kci.c cli/platform.c

.PHONY: all test cli-test sanitize vectors analysis analysis-test clean

all: $(LIB) $(TEST) $(CLI)

$(BUILD)/%.o: %.c include/kci/kci.h src/core/kci_internal.h
	@mkdir -p $(dir $@)
	$(CC) $(CPPFLAGS) $(WARN) $(CFLAGS) -c $< -o $@

$(LIB): $(LIB_OBJ)
	$(AR) rcs $@ $^

$(TEST): tests/test_kci.c tests/kat_vectors.h $(LIB)
	$(CC) $(CPPFLAGS) $(WARN) $(CFLAGS) tests/test_kci.c $(LIB) -o $@

$(CLI): $(CLI_SRC) cli/platform.h $(LIB)
	$(CC) $(CPPFLAGS) $(WARN) $(CFLAGS) $(CLI_SRC) $(LIB) -o $@

test: $(TEST) $(CLI)
	$(TEST)
	sh tests/cli_test.sh $(CLI)

cli-test: $(CLI)
	sh tests/cli_test.sh $(CLI)

# AddressSanitizer + UndefinedBehaviorSanitizer build in its own directory
sanitize:
	$(MAKE) BUILD=build-san CFLAGS="-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all" test

# Security-analysis tools (spec section 12). Not part of `make test`.
# OpenMP is optional: without it the tools run single-threaded.
OMP ?= -fopenmp
ANWARN := -std=c11 -Wall -Wextra -Wpedantic   # no -Wconversion: these are statistics tools full of doubles
analysis: $(BUILD)/kci_diffbias $(BUILD)/kci_deckstats $(BUILD)/kci_rotsearch $(BUILD)/kci_compare $(BUILD)/kci_keystream

# Python analysis tests (statistics of the PNB costs, the frozen tables, the table modes of kci_compare and kci_rotsearch); stdlib
# only. The tests that run a binary are skipped unless `make analysis` built it.
analysis-test:
	python3 -I -m unittest discover -s tests/analysis

# keystream for external batteries (PractRand stdin); TESTU01=<prefix> also builds kci_testu01 against a local TestU01 install
TESTU01 ?=
$(BUILD)/kci_keystream: tools/analysis/kci_keystream.c tools/analysis/analysis_common.h $(LIB)
	$(CC) $(CPPFLAGS) $(ANWARN) $(CFLAGS) $(OMP) $< $(LIB) -lm -o $@
$(BUILD)/kci_testu01: tools/analysis/kci_keystream.c tools/analysis/analysis_common.h $(LIB)
	@test -n "$(TESTU01)" || { echo "set TESTU01=<TestU01 install prefix>"; exit 1; }
	$(CC) $(CPPFLAGS) $(ANWARN) $(CFLAGS) $(OMP) -DKCI_TESTU01 -I$(TESTU01)/include $< $(LIB) $(TESTU01)/lib/libtestu01.a $(TESTU01)/lib/libprobdist.a $(TESTU01)/lib/libmylib.a -lm -o $@

$(BUILD)/kci_diffbias: tools/analysis/kci_diffbias.c tools/analysis/analysis_common.h $(LIB)
	$(CC) $(CPPFLAGS) $(ANWARN) $(CFLAGS) $(OMP) $< $(LIB) -lm -o $@

$(BUILD)/kci_rotsearch: tools/analysis/kci_rotsearch.c tools/analysis/analysis_common.h $(LIB)
	$(CC) $(CPPFLAGS) $(ANWARN) $(CFLAGS) $(OMP) $< $(LIB) -lm -o $@

$(BUILD)/kci_compare: tools/analysis/kci_compare.c tools/analysis/analysis_common.h $(LIB)
	$(CC) $(CPPFLAGS) $(ANWARN) $(CFLAGS) $(OMP) $< $(LIB) -ldl -lm -o $@

$(BUILD)/kci_deckstats: tools/analysis/kci_deckstats.c $(LIB)
	$(CC) $(CPPFLAGS) $(ANWARN) $(CFLAGS) $< $(LIB) -lm -o $@

# Regenerate tests/kat_vectors.h from the Python reference sketch
vectors:
	python3 -I tools/gen_vectors.py

clean:
	rm -rf build build-san
