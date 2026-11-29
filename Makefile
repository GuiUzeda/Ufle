.PHONY: help pcb verify gerbers case 3d release

PYTHON      ?= python3
FREECADCMD  ?= /usr/bin/freecadcmd
BLENDER     ?= /usr/bin/blender
KICAD_CLI   ?= kicad-cli
DIST_DIR    ?= dist

help:
	@echo "Ufle v1.0 Hardware & CAD Targets:"
	@echo "  make pcb      - Regenerate KiCad 10 libs/schematics/PCBs and autoroute both halves"
	@echo "  make verify   - Run strict KiCad 10 ERC + DRC (--severity-all) on both halves"
	@echo "  make gerbers  - Export JLCPCB-ready Gerber + Excellon drill ZIPs to $(DIST_DIR)/"
	@echo "  make case     - Regenerate all case plates, Ghost-Hex keycaps & control caps STLs"
	@echo "  make 3d       - Rebuild custom STEP models, PCB STEP/GLB, and full 3D assembly GLB"
	@echo "  make release  - Build all GitHub Release ZIPs in $(DIST_DIR)/ (Gerbers, STLs, 3D, slices)"

pcb:
	$(PYTHON) generate/generate_pcb.py --force --route --passes 30

verify:
	@for s in left right; do \
		echo "=== Checking ufle_$$s ==="; \
		$(KICAD_CLI) sch erc --severity-all --exit-code-violations -o /tmp/ufle_$${s}_erc.rpt pcb/ufle_$$s/ufle_$$s.kicad_sch; \
		$(KICAD_CLI) pcb drc --severity-all --all-track-errors --exit-code-violations -o /tmp/ufle_$${s}_drc.rpt pcb/ufle_$$s/ufle_$$s.kicad_pcb; \
	done
	@echo "PASS: 0 ERC and 0 DRC violations on both halves!"

gerbers:
	@mkdir -p $(DIST_DIR)
	@for s in left right; do \
		out="pcb/ufle_$$s/gerbers"; \
		rm -rf "$$out" && mkdir -p "$$out"; \
		$(KICAD_CLI) pcb export gerbers -o "$$out/" \
			-l "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts" \
			"pcb/ufle_$$s/ufle_$$s.kicad_pcb"; \
		$(KICAD_CLI) pcb export drill -o "$$out/" --format excellon --excellon-units mm \
			--excellon-separate-th --excellon-oval-format route \
			"pcb/ufle_$$s/ufle_$$s.kicad_pcb"; \
		rm -f "$(DIST_DIR)/ufle_$${s}_gerbers.zip"; \
		(cd "$$out" && zip -qr "$(CURDIR)/$(DIST_DIR)/ufle_$${s}_gerbers.zip" .); \
	done
	@ls -lh $(DIST_DIR)/ufle_*_gerbers.zip

case:
	$(PYTHON) generate/generate_plate.py
	$(PYTHON) generate/generate_top_plate.py
	$(PYTHON) generate/generate_keycap.py
	$(PYTHON) generate/generate_control_caps.py

3d:
	$(FREECADCMD) generate/build_3d_models.py
	$(PYTHON) generate/build_3d_models.py --attach-only
	@mkdir -p pcb/3d
	@for s in left right; do \
		$(KICAD_CLI) pcb export step --subst-models --force -o "pcb/3d/ufle_$${s}_pcb.step" "pcb/ufle_$$s/ufle_$$s.kicad_pcb"; \
		$(KICAD_CLI) pcb export glb  --subst-models --force -o "pcb/3d/ufle_$${s}_pcb.glb"  "pcb/ufle_$$s/ufle_$$s.kicad_pcb"; \
	done
	$(BLENDER) --background --python generate/generate_3d_assembly.py -- --no-render

release: verify gerbers
	@mkdir -p $(DIST_DIR)
	@rm -f $(DIST_DIR)/ufle_case_stls.zip $(DIST_DIR)/ufle_3d_models.zip $(DIST_DIR)/ufle_prusa_slices.zip
	@zip -qr $(DIST_DIR)/ufle_case_stls.zip case/
	@if [ -d pcb/3d ]; then zip -qr $(DIST_DIR)/ufle_3d_models.zip pcb/3d/; fi
	@if [ -d slices ]; then zip -qr $(DIST_DIR)/ufle_prusa_slices.zip slices/; fi
	@ls -lh $(DIST_DIR)/
