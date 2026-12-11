import sys, os
OUT = sys.argv[1]
def pin(num, name, typ, x, y, ang, length=2.54, hide=False):
    return f'''			(pin {typ} line
				(at {x} {y} {ang})
				(length {length}){' (hide yes)' if hide else ''}
				(name "{name}" (effects (font (size 1.016 1.016))))
				(number "{num}" (effects (font (size 1.016 1.016))))
			)
'''
def prop(k, v, x, y, hide=False):
    return f'''		(property "{k}" "{v}"
			(at {x} {y} 0)
			(effects (font (size 1.27 1.27)){' (hide yes)' if hide else ''})
		)
'''
def sym(name, ref, value, fp, ds, desc, body, pins, refpos, valpos, kw=""):
    s = f'''	(symbol "{name}"
		(exclude_from_sim no)
		(in_bom yes)
		(on_board yes)
		(in_pos_files yes)
		(duplicate_pin_numbers_are_jumpers no)
'''
    s += prop("Reference", ref, *refpos) + prop("Value", value, *valpos)
    s += prop("Footprint", fp, 0, -15, True) + prop("Datasheet", ds, 0, -17, True)
    s += prop("Description", desc, 0, -19, True)
    if kw: s += prop("ki_keywords", kw, 0, 0, True)
    s += f'''		(symbol "{name}_0_1"
{body}		)
		(symbol "{name}_1_1"
{''.join(pins)}		)
		(embedded_fonts no)
	)
'''
    return s

def rect(x1, y1, x2, y2):
    return f'''			(rectangle (start {x1} {y1}) (end {x2} {y2})
				(stroke (width 0.254) (type default)) (fill (type background)))
'''
def text(t, x, y, sz=1.27):
    return f'''			(text "{t}" (at {x} {y} 0) (effects (font (size {sz} {sz}))))
'''
# HMC349ALP4CE
p = [pin(3, "RFC", "passive", -7.62, 2.54, 0),
     pin(2, "CTRL", "input", -7.62, -2.54, 0),
     pin(5, "~{EN}", "input", -7.62, -5.08, 0),
     pin(12, "RF2", "passive", 7.62, 2.54, 180),
     pin(9, "RF1", "passive", 7.62, -2.54, 180),
     pin(1, "VDD", "power_in", 0, 10.16, 270)]
for i, n in enumerate([10, 11, 17]):
    p.append(pin(n, "GND", "power_in", -2.54, -10.16, 90, hide=(i > 0)))
for i, n in enumerate([4, 6, 7, 8, 13, 14, 15, 16]):
    p.append(pin(n, "NIC", "passive", 2.54, -10.16, 90, hide=(i > 0)))
hmc = sym("HMC349ALP4CE", "U", "HMC349ALP4CE", "Package_DFN_QFN:QFN-16-1EP_4x4mm_P0.65mm_EP2.5x2.5mm_ThermalVias",
          "https://www.analog.com/media/en/technical-documentation/data-sheets/hmc349alp4ce.pdf",
          "Non-reflective GaAs SPDT RF switch, 100 MHz to 4 GHz, LFCSP-16 4x4 mm. CTRL high: RFC-RF1, CTRL low: RFC-RF2 (EN low)",
          rect(-5.08, 7.62, 5.08, -7.62) + text("SPDT", 0, 5.5), p, (0, 12.7), (0, -12.7), "RF switch SPDT HMC349")
# Wilkinson
p = [pin(2, "P1", "passive", -7.62, 2.54, 0), pin(3, "P2", "passive", -7.62, -2.54, 0),
     pin(1, "COM", "passive", 7.62, 0, 180)]
wil = sym("Wilkinson_2way", "W", "Wilkinson 915MHz", "FYP_Board:Wilkinson_2way_915MHz_JLC04161H", "",
          "Two-way Wilkinson combiner printed on the PCB (net-tie footprint). Two 70.7 ohm lambda/4 microstrip arms; the 100 ohm isolation resistor is a separate part across P1-P2.",
          rect(-5.08, 5.08, 5.08, -5.08) + text("Wilkinson", 0, 1.5, 1.0) + text("2x l/4 70.7R", 0, -1.5, 1.0),
          p, (0, 7.62), (0, -7.62), "RF combiner divider Wilkinson")
open(OUT, "w").write(f'''(kicad_symbol_lib
	(version 20251024)
	(generator "kicad_symbol_editor")
	(generator_version "10.0")
{hmc}{wil})
''')
print("wrote", OUT)
