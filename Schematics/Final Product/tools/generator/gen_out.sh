#!/bin/bash
# Generate all fabrication / documentation outputs for the project in $1
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
P=FYP_Project_Board
cd "$1"
rm -rf fab docs
mkdir -p fab/gerbers fab/assembly docs/3d
q() { "$@" 2>&1 | grep -v Fontconfig | grep -vi "^$" | grep -vE "^(Plotted|Created|Loading|Plotting|Done)" || true; }
# ---- checks
q $K sch erc --severity-all -o docs/ERC_report.rpt $P.kicad_sch
q $K pcb drc --refill-zones --save-board --schematic-parity --severity-all -o docs/DRC_report.rpt $P.kicad_pcb
# ---- gerbers + drill
q $K pcb export gerbers --layers "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts" \
  --subtract-soldermask --use-drill-file-origin -o fab/gerbers/ $P.kicad_pcb
q $K pcb export drill --format excellon --drill-origin plot --excellon-units mm --excellon-separate-th \
  --generate-map --map-format pdf -o fab/gerbers/ $P.kicad_pcb
q $K pcb export ipcd356 -o fab/gerbers/$P.d356 $P.kicad_pcb
(cd fab/gerbers && zip -q -r ../${P}_gerbers_drill.zip .)
# ---- BOM / CPL
q $K sch export bom --fields "Value,Reference,Footprint,LCSC,MPN,\${QUANTITY}" --labels "Comment,Designator,Footprint,LCSC Part #,MPN,Qty" \
  --group-by "Value,Footprint,LCSC,MPN" --exclude-dnp --ref-range-delimiter "" -o fab/assembly/${P}_BOM_JLCPCB.csv $P.kicad_sch
q $K sch export bom --fields "Reference,Value,Footprint,MPN,LCSC,\${QUANTITY},\${DNP},Description" --labels "Refs,Value,Footprint,MPN,LCSC,Qty,DNP,Description" \
  --group-by "Value,Footprint,MPN,DNP" -o fab/assembly/${P}_BOM_full.csv $P.kicad_sch
q $K pcb export pos --format csv --units mm --side both --exclude-dnp --use-drill-file-origin -o fab/assembly/${P}_pos_raw.csv $P.kicad_pcb
python3 "$HERE/cpl.py" fab/assembly/${P}_pos_raw.csv fab/assembly/${P}_CPL_JLCPCB.csv
# ---- documentation
q $K sch export pdf -o docs/${P}_schematic.pdf $P.kicad_sch
q $K pcb export pdf --mode-multipage --include-border-title \
  --layers "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Silkscreen,B.Silkscreen,F.Fab,B.Fab" --common-layers "Edge.Cuts" -o docs/${P}_pcb_layers.pdf $P.kicad_pcb
q $K pcb export pdf --mode-single --include-border-title --layers "F.Fab,F.Silkscreen" --common-layers "Edge.Cuts" -o fab/assembly/${P}_assembly_top.pdf $P.kicad_pcb
q $K pcb export step --subst-models --force -o docs/3d/${P}.step $P.kicad_pcb
q $K pcb render --side top --width 2400 --height 1500 --quality high -o docs/3d/${P}_top.png $P.kicad_pcb
q $K pcb render --side bottom --width 2400 --height 1500 --quality high -o docs/3d/${P}_bottom.png $P.kicad_pcb
q $K pcb render --side top --rotate "-45,0,30" --zoom 1.2 --width 2400 --height 1500 --quality high -o docs/3d/${P}_iso.png $P.kicad_pcb
echo outputs done
