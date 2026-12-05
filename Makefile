# chessbit -- central build / verify / simulate entry point.
#
# Quick start:
#   make            # list targets
#   make test       # firmware unit tests (CPython)
#   make sim        # end-to-end pipeline simulation (no hardware)
#   make all        # regenerate boards + DRC + ERC + netcheck + tests + sim
#
# KiCad paths default to the macOS app bundle; override on any other OS, e.g.
#   make drc KICAD_CLI=kicad-cli KICAD_PY=python3

PY        ?= python3
KICAD_APP ?= /Applications/KiCad/KiCad.app/Contents
KICAD_CLI ?= $(KICAD_APP)/MacOS/kicad-cli
KICAD_PY  ?= $(KICAD_APP)/Frameworks/Python.framework/Versions/Current/bin/python3

GEN        := hardware/generator
NODE_DIR   := hardware/kicad/sensor-node
STRIP_DIR  := hardware/kicad/sensor-strip
NODE_PCB   := $(NODE_DIR)/sensor-node.kicad_pcb
STRIP_PCB  := $(STRIP_DIR)/sensor-strip.kicad_pcb
NODE_SCH   := $(NODE_DIR)/sensor-node.kicad_sch
NODE2_DIR  := hardware/kicad/sensor-node-v2
NODE2_PCB  := $(NODE2_DIR)/sensor-node-v2.kicad_pcb
NODE2_SCH  := $(NODE2_DIR)/sensor-node-v2.kicad_sch
STRIP_SCH  := $(STRIP_DIR)/sensor-strip.kicad_sch
BUILD      := build

# Board-size variants exercised by `make drc-all`.
STRIP_PITCHES := 40 45 50 55 57
NODE_SIZES    := 24 26 30

# kicad-cli prints a harmless "create wxApp" assert to stderr in headless
# mode; filter it so real errors stay visible.
CLI = $(KICAD_CLI)
FILTER = 2>&1 | grep -v stdpbase || true

.DEFAULT_GOAL := help

# ----------------------------------------------------------------------------
.PHONY: help
help:
	@echo "chessbit -- make targets:"
	@echo "  make test        Firmware unit tests (47 tests, CPython)"
	@echo "  make bench       Bench menu for assembled hardware (ESP32 jig)"
	@echo "  make test-nodes  Straight to the single-node test"
	@echo "  make test-chain  Straight to the chained-nodes test"
	@echo "  make map         Derive the square-mapping flags for config.py"
	@echo "  make wiggle      Hunt an intermittent joint by chain length"
	@echo "  make speed       SPI clock sweep: signal integrity or wiring?"
	@echo "  make board       Live 8x8 view of which squares are occupied"
	@echo "  make sweep       Guided walk: the board says where to put the piece"
	@echo "  make sim         Simulate the full pipeline (node, Ruy Lopez game)"
	@echo "  make sim-strip   Same simulation in strip topology"
	@echo "  make sim-promo   Simulate a promotion"
	@echo "  make sim-si      CLK/LOAD signal-integrity check (ngspice)"
	@echo "  make wokwi       Regenerate the Wokwi node+ESP32 diagram"
	@echo "  make pcb         Regenerate both canonical boards (node 24mm, strip 50mm)"
	@echo "  make freeze      Freeze a revision: FAMILY=node VERSION=2.0"
	@echo "  make drc         DRC the two canonical boards"
	@echo "  make drc-all     DRC every pitch/size variant into $(BUILD)/"
	@echo "  make erc         ERC both schematics"
	@echo "  make netcheck    Assert each schematic matches its PCB pad-by-pad"
	@echo "  make gerbers     Export + zip fabrication gerbers for both boards"
	@echo "  make renders     Render top-view PNGs of both boards"
	@echo "  make status      Artifact overview: what exists where (PNGs, zips, ...)"
	@echo "  make all         pcb + drc + erc + netcheck + test + sim + status"
	@echo "  make clean       Remove generated gerbers, zips, renders, reports"
	@echo ""
	@echo "  Override KiCad paths: make drc KICAD_CLI=kicad-cli KICAD_PY=python3"

# --- firmware ----------------------------------------------------------------
.PHONY: test
test:
	cd firmware && $(PY) -m unittest discover -s tests

# Bench tools for assembled hardware (needs the ESP32 jig on USB).
.PHONY: bench test-nodes test-chain map wiggle speed board scan diag sweep
bench:
	$(PY) tools/chessbit.py

test-nodes:
	$(PY) tools/chessbit.py node

test-chain:
	$(PY) tools/chessbit.py chain

map:
	$(PY) tools/chessbit.py mapping

wiggle:
	$(PY) tools/chessbit.py wiggle

speed:
	$(PY) tools/chessbit.py speed

board:
	$(PY) tools/chessbit.py board

scan:
	$(PY) tools/chessbit.py scan

diag:
	$(PY) tools/chessbit.py diag

sweep:
	$(PY) tools/chessbit.py sweep

.PHONY: sim
sim:
	$(PY) tools/simulate.py --game ruy

.PHONY: sim-strip
sim-strip:
	$(PY) tools/simulate.py --game ruy --mode strip

.PHONY: sim-promo
sim-promo:
	$(PY) tools/simulate.py --game promo

# --- hardware simulation -----------------------------------------------------
.PHONY: sim-si
sim-si:
	$(PY) hardware/sim/signal_integrity.py

.PHONY: wokwi
wokwi:
	$(PY) hardware/wokwi/generate_wokwi.py

# --- board generation --------------------------------------------------------
.PHONY: pcb pcb-node pcb-node-v2 pcb-strip
pcb: pcb-node pcb-node-v2 pcb-strip

pcb-node:
	$(KICAD_PY) $(GEN)/generate_node_pcb.py --out $(abspath $(NODE_PCB)) $(FILTER)

pcb-node-v2:
	$(KICAD_PY) $(GEN)/generate_node_v2_pcb.py --out $(abspath $(NODE2_PCB)) $(FILTER)
	$(KICAD_PY) $(GEN)/generate_node_v2_sch.py --out $(abspath $(NODE2_SCH)) $(FILTER)

pcb-strip:
	$(KICAD_PY) $(GEN)/generate_strip_pcb.py --pitch 50 --out $(abspath $(STRIP_PCB)) $(FILTER)

# --- design rule check -------------------------------------------------------
.PHONY: drc
drc: pcb
	@mkdir -p $(BUILD)
	@echo "== DRC: node v2 =="
	@$(CLI) pcb drc --severity-error --exit-code-violations -o $(BUILD)/node-v2-drc.rpt $(NODE2_PCB) >/dev/null 2>&1 \
	  && echo "  node v2: clean" || (echo "  node v2: VIOLATIONS (see $(BUILD)/node-v2-drc.rpt)" && exit 1)
	@echo "== DRC: node =="
	@$(CLI) pcb drc --severity-error --exit-code-violations -o $(BUILD)/node-drc.rpt $(NODE_PCB) >/dev/null 2>&1 \
	  && echo "  node: clean" || (echo "  node: VIOLATIONS (see $(BUILD)/node-drc.rpt)" && exit 1)
	@echo "== DRC: strip =="
	@$(CLI) pcb drc --severity-error --exit-code-violations -o $(BUILD)/strip-drc.rpt $(STRIP_PCB) >/dev/null 2>&1 \
	  && echo "  strip: clean" || (echo "  strip: VIOLATIONS (see $(BUILD)/strip-drc.rpt)" && exit 1)

.PHONY: drc-all
drc-all:
	@mkdir -p $(BUILD)
	@for p in $(STRIP_PITCHES); do \
	  $(KICAD_PY) $(GEN)/generate_strip_pcb.py --pitch $$p --out $(abspath $(BUILD))/strip-$$p.kicad_pcb >/dev/null 2>&1; \
	  $(CLI) pcb drc --severity-error --exit-code-violations -o $(BUILD)/strip-$$p-drc.rpt $(BUILD)/strip-$$p.kicad_pcb >/dev/null 2>&1 \
	    && echo "  strip pitch $$p mm: clean" || (echo "  strip pitch $$p mm: VIOLATIONS" && exit 1); \
	done
	@for s in $(NODE_SIZES); do \
	  $(KICAD_PY) $(GEN)/generate_node_pcb.py --size $$s --out $(abspath $(BUILD))/node-$$s.kicad_pcb >/dev/null 2>&1; \
	  $(CLI) pcb drc --severity-error --exit-code-violations -o $(BUILD)/node-$$s-drc.rpt $(BUILD)/node-$$s.kicad_pcb >/dev/null 2>&1 \
	    && echo "  node $$s mm: clean" || (echo "  node $$s mm: VIOLATIONS" && exit 1); \
	done

# --- electrical rule check ---------------------------------------------------
.PHONY: erc
erc:
	@mkdir -p $(BUILD)
	@echo "== ERC: node v2 =="
	@$(CLI) sch erc --severity-error --exit-code-violations -o $(BUILD)/node-v2-erc.rpt $(NODE2_SCH) >/dev/null 2>&1 \
	  && echo "  node v2: clean" || (echo "  node v2: VIOLATIONS (see $(BUILD)/node-v2-erc.rpt)" && exit 1)
	@echo "== ERC: node =="
	@$(CLI) sch erc --severity-error --exit-code-violations -o $(BUILD)/node-erc.rpt $(NODE_SCH) >/dev/null 2>&1 \
	  && echo "  node: clean" || (echo "  node: VIOLATIONS (see $(BUILD)/node-erc.rpt)" && exit 1)
	@echo "== ERC: strip =="
	@$(CLI) sch erc --severity-error --exit-code-violations -o $(BUILD)/strip-erc.rpt $(STRIP_SCH) >/dev/null 2>&1 \
	  && echo "  strip: clean" || (echo "  strip: VIOLATIONS (see $(BUILD)/strip-erc.rpt)" && exit 1)

# --- schematic <-> PCB netlist equivalence -----------------------------------
.PHONY: netcheck
netcheck:
	@mkdir -p $(BUILD)
	@echo "== netcheck: node v2 =="
	@$(CLI) sch export netlist -o $(BUILD)/node-v2.net $(NODE2_SCH) >/dev/null 2>&1
	@$(KICAD_PY) tools/check_netlist.py $(BUILD)/node-v2.net $(NODE2_PCB) 2>/dev/null
	@echo "== netcheck: node =="
	@$(CLI) sch export netlist -o $(BUILD)/node.net $(NODE_SCH) >/dev/null 2>&1
	@$(KICAD_PY) tools/check_netlist.py $(BUILD)/node.net $(NODE_PCB) 2>/dev/null
	@echo "== netcheck: strip =="
	@$(CLI) sch export netlist -o $(BUILD)/strip.net $(STRIP_SCH) >/dev/null 2>&1
	@$(KICAD_PY) tools/check_netlist.py $(BUILD)/strip.net $(STRIP_PCB) 2>/dev/null

# --- fabrication outputs -----------------------------------------------------
.PHONY: gerbers
gerbers: pcb
	@$(MAKE) --no-print-directory _gerber DIR=$(NODE_DIR) PCB=$(NODE_PCB) ZIPNAME=sensor-node-24mm-gerbers.zip
	@$(MAKE) --no-print-directory _gerber DIR=$(STRIP_DIR) PCB=$(STRIP_PCB) ZIPNAME=sensor-strip-pitch50-gerbers.zip

.PHONY: _gerber
_gerber:
	@rm -rf $(DIR)/gerbers && mkdir -p $(DIR)/gerbers
	@$(CLI) pcb export gerbers -o $(DIR)/gerbers/ --no-x2 \
	  --layers F.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,F.Paste,Edge.Cuts $(PCB) >/dev/null 2>&1
	@$(CLI) pcb export drill -o $(DIR)/gerbers/ --format excellon \
	  --generate-map --map-format gerberx2 $(PCB) >/dev/null 2>&1
	@cd $(DIR)/gerbers && zip -q "$(CURDIR)/$(DIR)/$(ZIPNAME)" *
	@echo "  wrote $(DIR)/$(ZIPNAME)"

# --- release freeze ---------------------------------------------------------
# Freeze a board revision into an immutable release directory at the moment
# it is sent to a fab.  This repo has no git history, so a frozen release is
# the only link between a physical PCB and its source.  See hardware/VERSIONS.md.
#   make freeze FAMILY=node VERSION=2.0
.PHONY: freeze
freeze:
	@test -n "$(FAMILY)" || (echo "usage: make freeze FAMILY=<node|strip> VERSION=<MAJOR.MINOR>" && exit 1)
	@test -n "$(VERSION)" || (echo "usage: make freeze FAMILY=<node|strip> VERSION=<MAJOR.MINOR>" && exit 1)
	@KICAD_CLI="$(KICAD_CLI)" $(PY) hardware/freeze_release.py \
	  --family $(FAMILY) --version $(VERSION) \
	  --generator-cmd "$(KICAD_PY) $(GEN)/generate_$(FAMILY)_pcb.py $(FREEZE_GEN_ARGS)" \
	  $(FREEZE_ARGS)

# --- renders -----------------------------------------------------------------
.PHONY: renders
renders: pcb
	@$(CLI) pcb render -o $(NODE_DIR)/render-top.png --side top -w 1200 -h 1200 \
	  --quality basic --zoom 1.1 $(NODE_PCB) >/dev/null 2>&1 && echo "  wrote $(NODE_DIR)/render-top.png"
	@$(CLI) pcb render -o $(NODE_DIR)/render-bottom.png --side bottom -w 1200 -h 1200 \
	  --quality basic --zoom 1.1 $(NODE_PCB) >/dev/null 2>&1 && echo "  wrote $(NODE_DIR)/render-bottom.png"
	@$(CLI) pcb render -o $(STRIP_DIR)/render-top.png --side top -w 4000 -h 320 \
	  --quality basic --zoom 6.5 $(STRIP_PCB) >/dev/null 2>&1 && echo "  wrote $(STRIP_DIR)/render-top.png"
	@$(CLI) pcb render -o $(STRIP_DIR)/render-bottom.png --side bottom -w 4000 -h 320 \
	  --quality basic --zoom 6.5 $(STRIP_PCB) >/dev/null 2>&1 && echo "  wrote $(STRIP_DIR)/render-bottom.png"

# --- status ------------------------------------------------------------------
.PHONY: status
status:
	@$(PY) tools/status.py

# --- aggregate ---------------------------------------------------------------
.PHONY: all
all: pcb drc erc netcheck test sim
	@echo ""
	@echo "chessbit: all checks passed."
	@echo ""
	@$(PY) tools/status.py

# --- cleanup -----------------------------------------------------------------
.PHONY: clean
clean:
	rm -rf $(BUILD)
	rm -rf $(NODE_DIR)/gerbers $(STRIP_DIR)/gerbers
	rm -f  $(NODE_DIR)/*.zip $(STRIP_DIR)/*.zip
	rm -f  $(NODE_DIR)/drc.json $(STRIP_DIR)/drc.json
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +
	@echo "cleaned generated artifacts (kept .kicad_pcb/.kicad_sch and renders)"
