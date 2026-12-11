import sys, uuid, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rfgeom as G
OUT = sys.argv[1]
NS = uuid.UUID("0c5b0e7e-1a3b-4b8e-9d6a-1f2e3d4c5b6a")
k = [0]
def U():
    k[0] += 1; return str(uuid.uuid5(NS, str(k[0])))
up, xc = G.wilkinson_arm(-1)
lo = [(x, -y) for x, y in up]
def outline(pts, h):
    """Mitred outline polygon of a Manhattan polyline of half-width h."""
    segs = list(zip(pts, pts[1:]))
    def nrm(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]; L = (dx * dx + dy * dy) ** 0.5
        return (-dy / L, dx / L)
    ns = [nrm(a, b) for a, b in segs]
    def side(sg):
        out = [(pts[0][0] + sg * h * ns[0][0], pts[0][1] + sg * h * ns[0][1])]
        for i in range(1, len(pts) - 1):
            n1, n2 = ns[i - 1], ns[i]
            if abs(n1[0] - n2[0]) < 1e-9 and abs(n1[1] - n2[1]) < 1e-9:
                continue
            out.append((pts[i][0] + sg * h * (n1[0] + n2[0]), pts[i][1] + sg * h * (n1[1] + n2[1])))
        out.append((pts[-1][0] + sg * h * ns[-1][0], pts[-1][1] + sg * h * ns[-1][1]))
        return out
    return side(1) + side(-1)[::-1]
lines = []
for pts in (up, lo):
    poly = outline(pts, G.W70 / 2)
    xy = " ".join(f"(xy {x:.4f} {y:.4f})" for x, y in poly)
    lines.append(f'''	(fp_poly
		(pts {xy})
		(stroke (width 0) (type solid))
		(fill yes)
		(layer "F.Cu")
		(uuid "{U()}")
	)''')
ymax = max(abs(y) for x, y in up) + 0.5
fab = f'''	(fp_rect (start -0.6 {-ymax:.3f}) (end {xc+0.6:.3f} {ymax:.3f})
		(stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab") (uuid "{U()}"))
	(fp_text user "70.7R l/4 x2" (at {xc/2:.3f} 0 0) (layer "F.Fab") (uuid "{U()}")
		(effects (font (size 0.6 0.6) (thickness 0.1))))'''
def pad(num, x, y, s):
    return f'''	(pad "{num}" smd rect
		(at {x:.4f} {y:.4f})
		(size {s} {s})
		(layers "F.Cu")
		(uuid "{U()}")
	)'''
g2 = G.WK_G / 2
txt = f'''(footprint "Wilkinson_2way_915MHz_JLC04161H"
	(version 20260206)
	(generator "pcbnew")
	(generator_version "10.0")
	(layer "F.Cu")
	(descr "Printed two-way Wilkinson divider/combiner for 915 MHz on JLC04161H-7628 4-layer stackup (L1 microstrip over L2 GND, h=0.2104 mm, er=4.4). Arms: {G.W70} mm (70.7 ohm), {G.L_ARM} mm (lambda/4 incl. solder-mask correction). Pads: 1=COM, 2=P1, 3=P2. Fit a 100 ohm 0402 resistor across P1-P2.")
	(tags "wilkinson combiner divider RF 915MHz microstrip")
	(property "Reference" "W**"
		(at {xc/2:.3f} {-ymax-0.8:.3f} 0)
		(layer "F.SilkS")
		(uuid "{U()}")
		(effects (font (size 0.8 0.8) (thickness 0.12)))
	)
	(property "Value" "Wilkinson_2way_915MHz"
		(at {xc/2:.3f} {ymax+0.8:.3f} 0)
		(layer "F.Fab")
		(uuid "{U()}")
		(effects (font (size 0.8 0.8) (thickness 0.12)))
	)
	(property "Datasheet" ""
		(at 0 0 0) (layer "F.Fab") (hide yes) (uuid "{U()}")
		(effects (font (size 1 1) (thickness 0.15)))
	)
	(property "Description" "Printed Wilkinson combiner, 915 MHz"
		(at 0 0 0) (layer "F.Fab") (hide yes) (uuid "{U()}")
		(effects (font (size 1 1) (thickness 0.15)))
	)
	(attr smd exclude_from_pos_files exclude_from_bom allow_missing_courtyard)
	(net_tie_pad_groups "1, 2, 3")
	(duplicate_pad_numbers_are_jumpers no)
{chr(10).join(lines)}
{fab}
{pad(1, xc, 0, G.W50)}
{pad(2, 0, -g2, 0.3)}
{pad(3, 0, g2, 0.3)}
	(embedded_fonts no)
)
'''
os.makedirs(OUT, exist_ok=True)
open(os.path.join(OUT, "Wilkinson_2way_915MHz_JLC04161H.kicad_mod"), "w").write(txt)
print("footprint written, Xc =", round(xc, 3), "half-height", round(ymax, 3))
