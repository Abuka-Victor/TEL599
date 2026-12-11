"""Post-process: write stackup into the board, project rules/net classes and custom DRC rules."""
import json, sys, os, copy
out = sys.argv[1]; P = "FYP_Project_Board"
pcbf = os.path.join(out, P + ".kicad_pcb")
s = open(pcbf).read()
STACK = '''		(stackup
			(layer "F.SilkS" (type "Top Silk Screen") (color "White"))
			(layer "F.Paste" (type "Top Solder Paste"))
			(layer "F.Mask" (type "Top Solder Mask") (color "Green") (thickness 0.0102))
			(layer "F.Cu" (type "copper") (thickness 0.035))
			(layer "dielectric 1" (type "prepreg") (color "FR4 natural") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
			(layer "In1.Cu" (type "copper") (thickness 0.0152))
			(layer "dielectric 2" (type "core") (color "FR4 natural") (thickness 1.065) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
			(layer "In2.Cu" (type "copper") (thickness 0.0152))
			(layer "dielectric 3" (type "prepreg") (color "FR4 natural") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
			(layer "B.Cu" (type "copper") (thickness 0.035))
			(layer "B.Mask" (type "Bottom Solder Mask") (color "Green") (thickness 0.0102))
			(layer "B.Paste" (type "Bottom Solder Paste"))
			(layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))
			(copper_finish "ENIG")
			(dielectric_constraints yes)
			(impedance_controlled yes)
		)
'''
if "(stackup" not in s:
    s = s.replace("\t(setup\n", "\t(setup\n" + STACK, 1)
if "(aux_axis_origin" not in s:
    s = s.replace("\t\t(pcbplotparams", "\t\t(aux_axis_origin 30 128)\n\t\t(grid_origin 30 128)\n\t\t(pcbplotparams", 1)
open(pcbf, "w").write(s)

tpl = json.load(open("/Applications/KiCad/KiCad.app/Contents/SharedSupport/template/RaspberryPi-HAT/RaspberryPi-HAT.kicad_pro"))
pro = copy.deepcopy(tpl)
pro["meta"]["filename"] = P + ".kicad_pro"
ds = pro["board"]["design_settings"]
ds["rules"].update({"min_clearance": 0.15, "min_track_width": 0.127, "min_via_diameter": 0.45,
    "min_through_hole_diameter": 0.2, "min_via_annular_width": 0.13, "min_hole_to_hole": 0.25,
    "min_hole_clearance": 0.25, "min_copper_edge_clearance": 0.3, "min_silk_clearance": 0.0,
    "min_text_height": 0.8, "min_text_thickness": 0.12})
ds["track_widths"] = [0.0, 0.2, 0.3, 0.36, 0.4, 0.5]
ds["via_dimensions"] = [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.6, "drill": 0.3}]
ds["diff_pair_dimensions"] = [{"gap": 0.0, "via_gap": 0.0, "width": 0.0}]
base = pro["net_settings"]["classes"][0]
dflt = dict(base, name="Default", clearance=0.2, track_width=0.2, via_diameter=0.6, via_drill=0.3)
rf = dict(base, name="RF", clearance=0.2, track_width=0.36, via_diameter=0.6, via_drill=0.3, priority=0,
          pcb_color="rgba(255, 128, 0, 0.800)")
pwr = dict(base, name="Power", clearance=0.15, track_width=0.4, via_diameter=0.6, via_drill=0.3, priority=1)
pro["net_settings"]["classes"] = [dflt, rf, pwr]
pats = ["RF_*", "/RF_*", "*/RF_IN", "*/A_IN", "*/A_REF?", "*/A_DLY?", "*/B_REF?", "*/B_DLY?",
        "*/AB?", "*/OUT1", "*/RF_SUM", "*/RF_LORA", "*/RF_TEST", "*/W*_P?", "*/RF_CH?"]
pro["net_settings"]["netclass_patterns"] = [{"netclass": "RF", "pattern": p} for p in pats] + \
    [{"netclass": "Power", "pattern": p} for p in ("VBUS", "/VBUS", "*/VBUS", "*VBUS_F*", "+5V", "+3V3")]
pro["sheets"] = []; pro["boards"] = []
pro["libraries"] = {"pinned_footprint_libs": [], "pinned_symbol_libs": []}
pro["text_variables"] = {"PROJECT_TITLE": "ML-Optimized Beamforming for Drone Communications"}
json.dump(pro, open(os.path.join(out, P + ".kicad_pro"), "w"), indent=2)

open(os.path.join(out, P + ".kicad_dru"), "w").write('''(version 1)

# Keep ground pour away from 50-ohm RF lines (grounded-coplanar effects are small at 915 MHz,
# but a fixed gap keeps the impedance close to the microstrip value used in the design).
(rule "RF to pour"
	(constraint clearance (min 0.5mm))
	(condition "A.NetClass == 'RF' && B.Type == 'Zone'"))

(rule "RF track width"
	(constraint track_width (min 0.17mm) (opt 0.36mm))
	(condition "A.NetClass == 'RF'"))
''')
print("ok")
with open(os.path.join(out, P + ".kicad_dru"), "a") as f:
    f.write('''
# Edge-launch SMA connectors and the USB-C receptacle sit on the board edge by design.
(rule "Edge-mount connectors"
	(severity ignore)
	(constraint edge_clearance (min 0mm))
	(condition "A.memberOfFootprint('J*') || B.memberOfFootprint('J*')"))
''')
with open(os.path.join(out, P + ".kicad_dru"), "a") as f:
    f.write('''
# The ESP32-S3 module antenna and the USB-C receptacle deliberately overhang the board edge,
# so their own silkscreen outline crosses Edge.Cuts (fab clips it). Nothing else is waived.
(rule "Overhanging parts silk"
	(severity ignore)
	(constraint silk_clearance)
	(condition "A.memberOfFootprint('U2') || A.memberOfFootprint('J6') || B.memberOfFootprint('U2') || B.memberOfFootprint('J6')"))
''')
