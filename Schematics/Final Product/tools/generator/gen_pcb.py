import sys, os, math, re, time
GEN = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, GEN)
import pcbnew, faulthandler; faulthandler.enable()
from sexpr import parse, find, find1
import rfgeom as RG
import router as RT

PRJ = sys.argv[1]
NAME = "FYP_Project_Board"
SYSFP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/"
mm = pcbnew.FromMM
def V(x, y): return pcbnew.VECTOR2I(mm(x + BX), mm(y + BY))
BX, BY = 30.0, 30.0
W, H = 160.0, 98.0

# ---------------------------------------------------------------- netlist
nl = parse(open(os.path.join(PRJ, "netlist.net")).read())[0]
comps = {}
for c in find(find1(nl, 'components'), 'comp'):
    ref = find1(c, 'ref')[1]
    d = dict(ref=ref, value=find1(c, 'value')[1], fp=find1(c, 'footprint')[1],
             path=find1(find1(c, 'sheetpath'), 'tstamps')[1] + find1(c, 'tstamps')[1], props={})
    for p in find(c, 'property'):
        d['props'][find1(p, 'name')[1]] = (find1(p, 'value') or [0, ""])[1]
    fl = find1(c, 'fields')
    for f_ in (find(fl, 'field') if fl else []):
        d['props'].setdefault(find1(f_, 'name')[1], f_[2] if len(f_) > 2 and isinstance(f_[2], str) else "")
    de = find1(c, 'description')
    d['descr'] = de[1] if de else ""
    comps[ref] = d
padnet = {}
netnames = []
for n in find(find1(nl, 'nets'), 'net'):
    name = find1(n, 'name')[1]; netnames.append(name)
    for nd in find(n, 'node'):
        padnet[(find1(nd, 'ref')[1], find1(nd, 'pin')[1])] = name

board = pcbnew.BOARD()
board.SetCopperLayerCount(4)
nets = {}
for name in netnames:
    ni = pcbnew.NETINFO_ITEM(board, name); board.Add(ni); nets[name] = ni
def resolve(name):
    if name in nets: return name
    c = [n for n in nets if n.endswith("/" + name)]
    if len(c) != 1: raise KeyError(f"net {name}: {c}")
    return c[0]
def N(name): return nets[resolve(name)]
def NC(name): return N(name).GetNetCode()
def pnet(ref, pad): return padnet.get((ref, str(pad)))

# ---------------------------------------------------------------- placement
PL = {}
ORX = 15.0
def ORY(k): return 14.0 + (k - 1) * 22.5
D = 9.0; XB = 20.0
for k in range(1, 5):
    y = ORY(k)
    PL[f"J{k}"] = (2.54, y + 0.325, 180)
    PL[f"C{k}01"] = (ORX - 5.5, y + 0.325, 0)
    PL[f"U{k}1"] = (ORX, y, 0)
    PL[f"C{k}02"] = (ORX + 4.5, y - 0.975, 0)
    PL[f"C{k}03"] = (ORX + 3.7, y + 0.975, 0)
    PL[f"U{k}2"] = (ORX + D, y, 180)
    PL[f"C{k}04"] = (ORX + 14.0, y - 0.325, 0)
    PL[f"U{k}3"] = (ORX + XB, y, 0)
    PL[f"C{k}05"] = (ORX + XB + 4.5, y - 0.975, 0)
    PL[f"C{k}06"] = (ORX + XB + 3.7, y + 0.975, 0)
    PL[f"U{k}4"] = (ORX + XB + D, y, 180)
    PL[f"C{k}07"] = (ORX + XB + D + 4.0, y - 0.325, 0)
    # switch bypass caps (S1-type: above-left, S2-type: below-right)
    for i, (sx, typ) in enumerate([(0, 1), (D, 2), (XB, 1), (XB + D, 2)]):
        if typ == 1: PL[f"C{k}{11+i}"] = (ORX + sx - 2.75, y - 2.55, 90)
        else:        PL[f"C{k}{11+i}"] = (ORX + sx + 2.75, y + 2.55, 270)
    PL[f"U{k}5"] = (ORX + D, y - 6.0, 0)
    PL[f"U{k}6"] = (ORX + XB + D, y - 6.0, 0)
    PL[f"C{k}15"] = (ORX + D + 2.7, y - 6.0 - 1.0 - 1.05, 90)
    PL[f"C{k}16"] = (ORX + XB + D + 2.7, y - 6.0 - 1.0 - 1.05, 90)
    PL[f"C{k}17"] = (ORX + XB + 4.0, y - 6.0, 90)

O1y = ORY(1) - 0.325
OX = ORX + XB + D + 4.0 + 0.51          # row output x (Cout pad2)
XW1 = OX + 1.0 + (11.25 - RG.WK_G / 2) + 1.5
_, XC = RG.wilkinson_arm(-1)
YM12 = O1y + 11.25; YM34 = O1y + 22.5 * 2 + 11.25
XW3 = XW1 + XC + 1.0 + (22.5 - RG.WK_G / 2) + 1.5
YC = YM12 + 22.5
PL["W1"] = (XW1, YM12, 0); PL["R1"] = (XW1 - 0.9, YM12, 270)
PL["W2"] = (XW1, YM34, 0); PL["R2"] = (XW1 - 0.9, YM34, 270)
PL["W3"] = (XW3, YC, 0);   PL["R3"] = (XW3 - 0.9, YC, 270)
TJ = XW3 + XC + 2.1
PL["R4"] = (TJ + 1.0, YC, 0)
PL["R5"] = (TJ, YC + 1.4, 270)
PL["C1"] = (TJ + 3.5, YC + 0.9, 270)
ANTX = TJ + 6.0
PL["U3"] = (ANTX + 7.525, YC + 7.0, 180)
PL["J5"] = (TJ, H - 2.54, 270)
PL["C2"] = (ANTX - 3.1, YC + 8.0, 90)
PL["C3"] = (ANTX + 2.0, YC + 17.2, 0)
# digital
EX, EY = 144.0, 6.75
PL["U2"] = (EX, EY, 0)
PL["J6"] = (157.0, 80.0, 90)
PL["U4"] = (146.5, 75.5, 0)
PL["R9"] = (150.6, 85.0, 90)
PL["R10"] = (150.6, 74.6, 90)
PL["F1"] = (146.0, 89.5, 0)
PL["C10"] = (141.5, 89.5, 90)
PL["U1"] = (146.0, 65.5, 90)
PL["C7"] = (141.0, 70.0, 90)
PL["C8"] = (141.0, 61.0, 90)
PL["C9"] = (138.6, 61.0, 90)
PL["C5"] = (131.6, 5.4, 90)
PL["C6"] = (131.6, 8.2, 90)
PL["R6"] = (131.6, 1.6, 0)
PL["C4"] = (128.6, 3.4, 90)
PL["R7"] = (156.6, 16.0, 90)
PL["SW1"] = (147.5, 30.0, 0)
PL["SW2"] = (147.5, 38.0, 0)
PL["J7"] = (156.9, 27.0, 0)
PL["R8"] = (141.0, 24.0, 90)
PL["D2"] = (141.0, 27.0, 90)
PL["R11"] = (135.5, 57.5, 90)
PL["D1"] = (135.5, 60.8, 90)
PL["H1"] = (4.0, 4.0, 0); PL["H2"] = (4.0, 94.0, 0); PL["H3"] = (156.0, 94.0, 0); PL["H4"] = (156.0, 50.0, 0)

# ---------------------------------------------------------------- footprints
FPS = {}
for ref, c in comps.items():
    lib, name = c['fp'].split(":")
    path = os.path.join(PRJ, "lib", lib + ".pretty") if lib == "FYP_Board" else SYSFP + lib + ".pretty"
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None: raise SystemExit("cannot load " + c['fp'])
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetReference(ref); fp.SetValue(c['value'])
    fp.SetPath(pcbnew.KIID_PATH(c['path']))
    fp.SetSheetname(c['props'].get('Sheetname', '')); fp.SetSheetfile(c['props'].get('Sheetfile', ''))
    for k in ("MPN", "LCSC"):
        if True:
            fp.SetField(k, c['props'].get(k, ""))
            f = fp.GetField(k)
            if f: f.SetVisible(False); f.SetLayer(pcbnew.F_Fab)
    fp.GetField(pcbnew.FIELD_T_DATASHEET).SetText(c['props'].get('Datasheet', ''))
    fp.GetField(pcbnew.FIELD_T_DESCRIPTION).SetText(c['descr'])
    if 'dnp' in c['props']: fp.SetDNP(True)
    if ref not in PL: raise SystemExit("no placement for " + ref)
    x, y, r = PL[ref]
    board.Add(fp)
    fp.SetPosition(V(x, y)); fp.SetOrientationDegrees(r)
    for pad in fp.Pads():
        n = pnet(ref, pad.GetNumber())
        if n: pad.SetNet(N(n))
    # small refs; passives' refs go to fab layer in the dense RF area
    rt = fp.Reference()
    if ref[0] in "CR" and len(ref) >= 4 or ref[0] == 'W':
        rt.SetLayer(pcbnew.F_Fab)
    rt.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8))); rt.SetTextThickness(mm(0.12))
    FPS[ref] = fp

def padpos(ref, num):
    for p in FPS[ref].Pads():
        if p.GetNumber() == str(num):
            v = p.GetPosition(); return (pcbnew.ToMM(v.x) - BX, pcbnew.ToMM(v.y) - BY)
    raise KeyError((ref, num))

# ---------------------------------------------------------------- copper helpers
TRACKS = []   # (layer, net, x1,y1,x2,y2,w)
VIAS = []     # (net, x, y)
def T(net, pts, w, layer=pcbnew.F_Cu):
    for a, b in zip(pts, pts[1:]):
        if abs(a[0]-b[0]) < 1e-6 and abs(a[1]-b[1]) < 1e-6: continue
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(V(*a)); t.SetEnd(V(*b)); t.SetWidth(mm(w)); t.SetLayer(layer); t.SetNet(N(net))
        board.Add(t); TRACKS.append((layer, net, a[0], a[1], b[0], b[1], w))
def VIA(net, x, y, d=0.6, drill=0.3):
    for (n_, x_, y_) in VIAS:
        if n_ == net and abs(x_ - x) < 0.05 and abs(y_ - y) < 0.05: return None
    v = pcbnew.PCB_VIA(board)
    board.Add(v)
    v.SetPosition(V(x, y)); v.SetDrill(mm(drill)); v.SetWidth(mm(d))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(N(net))
    VIAS.append((net, x, y))
    return v

# ---------------------------------------------------------------- RF rows
W50 = RG.W50
DLY = {}
for k in range(1, 5):
    y0 = ORY(k)
    def L(*pts): return [(ORX + x, y0 + y) for x, y in pts]
    # input
    T(pnet(f"J{k}", 1), [(2.54, y0 + 0.325), padpos(f"C{k}01", 1)], W50)
    T(pnet(f"C{k}01", 2), [padpos(f"C{k}01", 2), padpos(f"U{k}1", 3)], W50)
    # stage A ref
    T(pnet(f"U{k}1", 12), [padpos(f"U{k}1", 12), padpos(f"C{k}02", 1)], W50)
    T(pnet(f"C{k}02", 2), [padpos(f"C{k}02", 2), padpos(f"U{k}2", 9)], W50)
    T(pnet(f"U{k}1", 9), [padpos(f"U{k}1", 9), padpos(f"C{k}03", 1)], W50)
    ref_len = (padpos(f"C{k}02", 1)[0] - padpos(f"U{k}1", 12)[0]) + (padpos(f"U{k}2", 9)[0] - padpos(f"C{k}02", 2)[0])
    pre = padpos(f"C{k}03", 1)[0] - padpos(f"U{k}1", 9)[0]
    sA, eA = padpos(f"C{k}03", 2), padpos(f"U{k}2", 12)
    pts, hA = RG.delay_path(ORX + 4.3, ORX + 5.9, sA[1], y0 + 5.4, 1.6, 8, 3, ref_len + RG.DL90 - pre, sA[0], eA[0])
    T(pnet(f"C{k}03", 2), pts, W50); DLY[(k, 'A')] = (RG.plen(pts) + pre - ref_len, pts)
    # link
    a, b = padpos(f"U{k}2", 3), padpos(f"C{k}04", 1)
    T(pnet(f"U{k}2", 3), [a, b], W50)
    c, d = padpos(f"C{k}04", 2), padpos(f"U{k}3", 3)
    T(pnet(f"C{k}04", 2), [c, (ORX + 15.5, c[1]), (ORX + 15.5 + (d[1] - c[1]), d[1]), d], W50)
    # stage B
    T(pnet(f"U{k}3", 12), [padpos(f"U{k}3", 12), padpos(f"C{k}05", 1)], W50)
    T(pnet(f"C{k}05", 2), [padpos(f"C{k}05", 2), padpos(f"U{k}4", 9)], W50)
    T(pnet(f"U{k}3", 9), [padpos(f"U{k}3", 9), padpos(f"C{k}06", 1)], W50)
    sB, eB = padpos(f"C{k}06", 2), padpos(f"U{k}4", 12)
    pts, hB = RG.delay_path(ORX + XB + 4.3, ORX + XB + 5.9, sB[1], y0 + 5.4, 1.6, 10, 4, ref_len + RG.DL180 - pre, sB[0], eB[0])
    T(pnet(f"C{k}06", 2), pts, W50); DLY[(k, 'B')] = (RG.plen(pts) + pre - ref_len, pts)
    # output
    T(pnet(f"U{k}4", 3), [padpos(f"U{k}4", 3), padpos(f"C{k}07", 1)], W50)

# ---------------------------------------------------------------- combiner
def feed(p_from, p_to, sign):
    # from row/COM output (x0,y0) to Wilkinson port: 1 mm straight, 45 deg diagonal, 1.5 mm straight
    x0, y0 = p_from; x1, y1 = p_to
    dy = abs(y1 - y0)
    return [(x0, y0), (x0 + 1.0, y0), (x0 + 1.0 + dy, y1), (x1, y1)]
for k in (1, 2, 3, 4):
    o = padpos(f"C{k}07", 2)
    w = "W1" if k <= 2 else "W2"
    port = padpos(w, 2 if k in (1, 3) else 3)
    T(pnet(f"C{k}07", 2), feed(o, port, 1), W50)
for w, port in (("W1", 2), ("W2", 3)):
    T(pnet(w, 1), feed(padpos(w, 1), padpos("W3", port), 1), W50)
com = padpos("W3", 1)
T("RF_SUM", [com, padpos("R4", 1)], W50)
T("RF_SUM", [(TJ, YC), padpos("R5", 1)], W50)
T("RF_LORA", [padpos("R4", 2), padpos("U3", 9)], W50)
T("RF_LORA", [(padpos("C1", 1)[0], YC), padpos("C1", 1)], W50)
T("RF_TEST", [padpos("R5", 2), (TJ, H - 2.54)], W50)

# ---------------------------------------------------------------- switch escapes
def escapes(ref, typ):
    sx, sy, _ = PL[ref]
    s = 1 if typ == 1 else -1
    gnd = "GND"
    # GND/NIC pins bridged into the exposed pad
    for pnum in (4, 5, 6, 7, 8, 10, 11, 13, 14, 15, 16):
        px, py = padpos(ref, pnum)
        ix = px + (1 if px < sx - 1.5 else -1 if px > sx + 1.5 else 0) * 0.75
        iy = py + (1 if py < sy - 1.5 else -1 if py > sy + 1.5 else 0) * 0.75
        T(gnd, [(px, py), (ix, iy)], 0.25)
    vx = sx - s * 2.75
    vdd = padpos(ref, 1)
    T("+5V", [vdd, (vx, vdd[1]), (vx, sy - s * 1.45)], 0.3)
    VIA("+5V", vx, sy - s * 1.45)
    capref = None
    for c in FPS:
        if c.startswith("C") and abs(PL[c][0] - vx) < 1e-6 and abs(PL[c][1] - (sy - s * 2.55)) < 1e-6: capref = c
    p1 = padpos(capref, 1); p2 = padpos(capref, 2)
    T("+5V", [(vx, sy - s * 1.45), p1], 0.3)
    T("GND", [p2, (vx, sy - s * 3.85)], 0.3); VIA("GND", vx, sy - s * 3.85)
    ctl = padpos(ref, 2)
    cx = sx - s * 3.6
    T(pnet(ref, 2), [ctl, (cx, ctl[1]), (cx, sy - s * 1.0)], 0.2)
    return VIA(pnet(ref, 2), cx, sy - s * 1.0)
CTRLVIA = {}
for k in range(1, 5):
    for i, typ in ((1, 1), (2, 2), (3, 1), (4, 2)):
        escapes(f"U{k}{i}", typ)
        sx, sy, _ = PL[f"U{k}{i}"]; s = 1 if typ == 1 else -1
        CTRLVIA[f"U{k}{i}"] = (sx - s * 3.6, sy - s * 1.0)

# inverters: explicit fanout
for k in range(1, 5):
    for u, c in ((f"U{k}5", f"C{k}15"), (f"U{k}6", f"C{k}16")):
        x, y, _ = PL[u]
        p2 = padpos(u, 2); T(pnet(u, 2), [p2, (x - 2.45, p2[1])], 0.2); VIA(pnet(u, 2), x - 2.45, p2[1])
        p3 = padpos(u, 3); T("GND", [p3, (x - 2.3, p3[1] + 0.75)], 0.3); VIA("GND", x - 2.3, p3[1] + 0.75)
        p4 = padpos(u, 4); T(pnet(u, 4), [p4, (x + 2.45, p4[1])], 0.2); VIA(pnet(u, 4), x + 2.45, p4[1])
        p5 = padpos(u, 5); c1 = padpos(c, 1); c2 = padpos(c, 2)
        T("+5V", [p5, (c1[0], p5[1]), c1], 0.3)
        T("+5V", [(c1[0], p5[1]), (x + 3.3, p5[1])], 0.3); VIA("+5V", x + 3.3, p5[1])
        T("GND", [c2, (c2[0], c2[1] - 0.8)], 0.3); VIA("GND", c2[0], c2[1] - 0.8)

# ---------------------------------------------------------------- router grid + obstacles
G = RT.Grid(0, 0, W, H, 0.25)
INFL = 0.31
EDGE = 0.6
for j in range(G.ny):
    for i in range(G.nx):
        x, y = G.pos(i, j)
        k = G.idx(i, j)
        if x < EDGE or y < EDGE or x > W - EDGE or y > H - EDGE:
            G.occ[0][k] = -2; G.occ[1][k] = -2; G.vok[k] = 0
        if not (x >= 108):
            G.fok[k] = 0

def netcode(n): return NC(n) if n else -3
def add_pad_obstacle(pad):
    bb = pad.GetBoundingBox()
    cx, cy = pcbnew.ToMM(bb.GetCenter().x) - BX, pcbnew.ToMM(bb.GetCenter().y) - BY
    hw, hh = pcbnew.ToMM(bb.GetWidth()) / 2, pcbnew.ToMM(bb.GetHeight()) / 2
    n = pad.GetNetCode() if pad.GetNetCode() > 0 else -3
    layers = []
    ls = pad.GetLayerSet()
    if ls.Contains(pcbnew.F_Cu): layers.append(0)
    if ls.Contains(pcbnew.B_Cu): layers.append(1)
    if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
        layers = [0, 1]; n = -3
    if not layers: return
    if pad.GetShape(pcbnew.F_Cu) == pcbnew.PAD_SHAPE_CIRCLE:
        G.add_circle(layers, n, cx, cy, hw, INFL)
    else:
        G.add_rect(layers, n, cx, cy, hw, hh, INFL)
for fp in FPS.values():
    for pad in fp.Pads(): add_pad_obstacle(pad)
    for gi in fp.GraphicalItems():
        if gi.GetLayer() == pcbnew.F_Cu and gi.GetClass() == "PCB_SHAPE":
            a, b = gi.GetStart(), gi.GetEnd()
            G.add_seg([0], -2, pcbnew.ToMM(a.x) - BX, pcbnew.ToMM(a.y) - BY, pcbnew.ToMM(b.x) - BX, pcbnew.ToMM(b.y) - BY,
                      pcbnew.ToMM(gi.GetWidth()) / 2, INFL + 0.3)
for (layer, n, x1, y1, x2, y2, w) in TRACKS:
    extra = 0.3 if w >= RG.W50 - 1e-6 else 0.0      # keep digital copper away from RF lines
    G.add_seg([0 if layer == pcbnew.F_Cu else 1], NC(n), x1, y1, x2, y2, w / 2, INFL + extra)
for (n, x, y) in VIAS:
    G.add_circle([0, 1], NC(n), x, y, 0.3, INFL)

def zone_region_ok(net, x, y):
    if net == "+5V":  return x < 107.4 or y > 66.6
    if net == "+3V3": return x >= 108.6 and y <= 65.4
    return True

def seg_clear(net, layer, a, b):
    n = NC(net)
    L = math.hypot(b[0]-a[0], b[1]-a[1]); steps = max(1, int(L / 0.05))
    for t in range(steps + 1):
        x = a[0] + (b[0]-a[0]) * t / steps; y = a[1] + (b[1]-a[1]) * t / steps
        i, j = G.cell(x, y)
        if not (0 <= i < G.nx and 0 <= j < G.ny): return False
        if not G.free(layer, G.idx(i, j), n): return False
    return True

def add_via_obs(net, x, y):
    G.add_circle([0, 1], NC(net), x, y, 0.3, INFL)
def add_track_obs(net, layer, a, b, w):
    G.add_seg([layer], NC(net), a[0], a[1], b[0], b[1], w / 2, INFL)

def fanout(ref, pad, net, w=0.3):
    pc = pad.GetPosition(); px, py = pcbnew.ToMM(pc.x) - BX, pcbnew.ToMM(pc.y) - BY
    bb = pad.GetBoundingBox()
    hw, hh = pcbnew.ToMM(bb.GetWidth()) / 2, pcbnew.ToMM(bb.GetHeight()) / 2
    best = None
    n = NC(net)
    for r10 in range(int((max(hw, hh) * 0 + 0.55) * 10), 26):
        r = r10 / 10.0
        for a in range(0, 360, 15):
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            # place via beyond the pad edge along this direction
            tx = hw if abs(ca) > 1e-9 else 1e9; ty = hh if abs(sa) > 1e-9 else 1e9
            edge = min(tx / abs(ca) if abs(ca) > 1e-9 else 1e9, ty / abs(sa) if abs(sa) > 1e-9 else 1e9)
            d = edge + r
            vx, vy = px + ca * d, py + sa * d
            if not zone_region_ok(net, vx, vy): continue
            i, j = G.cell(vx, vy)
            if not (0 < i < G.nx - 1 and 0 < j < G.ny - 1): continue
            if not G.via_ok(i, j, n, extra_cells=2): continue
            vx, vy = G.pos(i, j)
            if not seg_clear(net, 0, (px, py), (vx, vy)): continue
            best = (vx, vy); break
        if best: break
    if not best:
        print("  !! no fanout for", ref, pad.GetNumber(), net); return False
    T(net, [(px, py), best], min(w, 2 * min(hw, hh)))
    VIA(net, *best)
    add_via_obs(net, *best); add_track_obs(net, 0, (px, py), best, w)
    return True

# explicit power links
l2 = [p for p in FPS["U1"].Pads() if p.GetNumber() == "2"]
pa, pb = [(pcbnew.ToMM(p.GetPosition().x) - BX, pcbnew.ToMM(p.GetPosition().y) - BY) for p in l2]
T("+3V3", [pa, pb], 0.5); add_track_obs("+3V3", 0, pa, pb, 0.5)

# USB-C breakout: D+ pair joined under the receptacle body, D- pair joined on the board side
def jpad(num):
    for p in FPS["J6"].Pads():
        if p.GetNumber() == num:
            v = p.GetPosition(); return (pcbnew.ToMM(v.x) - BX, pcbnew.ToMM(v.y) - BY)
b6, a6, a7, b7 = jpad("B6"), jpad("A6"), jpad("A7"), jpad("B7")
xr = b6[0] + 1.35; xl = b6[0] - 1.35
for net, pts in (("USB_DP", [(b6[0] + 0.35, b6[1]), (xr, b6[1]), (xr, a6[1]), (a6[0] + 0.35, a6[1])]),
                 ("USB_DN", [(a7[0] - 0.35, a7[1]), (xl, a7[1]), (xl, b7[1]), (b7[0] - 0.35, b7[1])])):
    T(net, pts, 0.2)
    for a, b in zip(pts, pts[1:]): add_track_obs(net, 0, a, b, 0.2)
# ESD flow-through bars (pins 1-6 = I/O1, 3-4 = I/O2)
for net, (pa, pb) in (("USB_DP", (1, 6)), ("USB_DN", (3, 4))):
    a, b = padpos("U4", pa), padpos("U4", pb)
    T(net, [a, b], 0.2); add_track_obs(net, 0, a, b, 0.2)

SKIP = set()
for k in range(1, 5):
    for i in (1, 2, 3, 4, 5, 6): SKIP.add(f"U{k}{i}")
    for i in (11, 12, 13, 14, 15, 16): SKIP.add(f"C{k}{i}")
PLANE = {"GND", "+5V", "+3V3"}
nf = 0
for ref, fp in sorted(FPS.items()):
    if ref in SKIP or ref.startswith("H") or ref.startswith("W"): continue
    done = set()
    for pad in fp.Pads():
        n = pad.GetNetname()
        if n not in PLANE: continue
        if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH: continue
        if not pad.GetLayerSet().Contains(pcbnew.F_Cu): continue
        if ref.startswith("J") and ref[1] in "12345" and len(ref) == 2: continue   # SMA ground: pours + stitching
        if ref == "U2" and pad.GetNumber() == "41": continue
        if ref == "U1" and pad.GetNumber() == "2" and pcbnew.ToMM(pad.GetPosition().y) - BY > 66: continue
        key = (pad.GetNumber(), round(pcbnew.ToMM(pad.GetPosition().x), 2), round(pcbnew.ToMM(pad.GetPosition().y), 2))
        if key in done: continue
        done.add(key)
        if fanout(ref, pad, n): nf += 1
print("fanouts:", nf)

# ---------------------------------------------------------------- signal routing
def pad_terms(ref, num, inst=None):
    sets = []
    seen = set()
    for pad in FPS[ref].Pads():
        if pad.GetNumber() != str(num): continue
        key = (pad.GetPosition().x, pad.GetPosition().y)
        if key in seen: continue
        seen.add(key)
        out = set()
        bb = pad.GetBoundingBox()
        x0, y0 = pcbnew.ToMM(bb.GetLeft()) - BX + 0.1, pcbnew.ToMM(bb.GetTop()) - BY + 0.1
        x1, y1 = pcbnew.ToMM(bb.GetRight()) - BX - 0.1, pcbnew.ToMM(bb.GetBottom()) - BY - 0.1
        i0, j0 = G.cell(x0, y0); i1, j1 = G.cell(x1, y1)
        layers = [0] if not pad.GetLayerSet().Contains(pcbnew.B_Cu) else [0, 1]
        for L in layers:
            for j in range(j0, j1 + 1):
                for i in range(i0, i1 + 1):
                    x, y = G.pos(i, j)
                    if x0 - 1e-6 <= x <= x1 + 1e-6 and y0 - 1e-6 <= y <= y1 + 1e-6: out.add((L, i, j))
        if not out: raise SystemExit(f"no terminal cells for {ref}.{num}")
        sets.append(out)
    return sets[0] if inst is None and len(sets) == 1 else sets
def via_terms(x, y):
    i, j = G.cell(x, y)
    return {(L, i, j) for L in (0, 1)}

ROUTES = []
def route(net, terms, w=0.2):
    n = NC(net)
    tree = set(terms[0])
    rest = list(terms[1:])
    for t in rest:
        if t & tree: continue
        path = RT.astar(G, n, tree, t)
        if path is None:
            print("  !! route failed:", net); return False
        for item in RT.simplify(path):
            if item[0] == 'seg':
                _, L, a, b = item
                pa, pb = G.pos(*a), G.pos(*b)
                T(net, [pa, pb], w, pcbnew.F_Cu if L == 0 else pcbnew.B_Cu)
                add_track_obs(net, L, pa, pb, w)
            else:
                x, y = G.pos(*item[1]); VIA(net, x, y); add_via_obs(net, x, y)
        for (L, i, j) in path:
            tree.add((L, i, j))
        tree |= t
    return True

jobs = []
for k in range(1, 5):
    ch = f"/Phase Shifter Channel {k}/"
    jobs.append((pnet(f"U{k}5", 4), [via_terms(PL[f"U{k}5"][0] + 2.45, padpos(f"U{k}5", 4)[1]), via_terms(*CTRLVIA[f"U{k}2"])]))
    jobs.append((pnet(f"U{k}6", 4), [via_terms(PL[f"U{k}6"][0] + 2.45, padpos(f"U{k}6", 4)[1]), via_terms(*CTRLVIA[f"U{k}4"])]))
ESP_PH = {"PH1_A": 4, "PH1_B": 5, "PH2_A": 6, "PH2_B": 7, "PH3_A": 8, "PH3_B": 9, "PH4_A": 10, "PH4_B": 11}
for k in range(1, 5):
    jobs.append((f"PH{k}_A", [pad_terms("U2", ESP_PH[f"PH{k}_A"]), via_terms(*CTRLVIA[f"U{k}1"]),
                              via_terms(PL[f"U{k}5"][0] - 2.45, padpos(f"U{k}5", 2)[1])]))
    jobs.append((f"PH{k}_B", [pad_terms("U2", ESP_PH[f"PH{k}_B"]), via_terms(*CTRLVIA[f"U{k}3"]),
                              via_terms(PL[f"U{k}6"][0] - 2.45, padpos(f"U{k}6", 2)[1])]))
def simple(net, *pins):
    ts = []
    for r, p in pins:
        v = pad_terms(r, p, inst=True)
        ts += v
    jobs.append((net, ts))
simple("USB_DP", ("J6", "B6"), ("U4", 6), ("U2", 14))
simple("USB_DN", ("J6", "B7"), ("U4", 4), ("U2", 13))
simple("CC1", ("J6", "A5"), ("R9", 1))
simple("CC2", ("J6", "B5"), ("R10", 1))
simple("VBUS", ("U4", 5), ("J6", "A4"), ("J6", "A9"), ("F1", 1))
simple("LORA_SCK", ("U2", 20), ("U3", 4))
simple("LORA_MISO", ("U2", 21), ("U3", 2))
simple("LORA_MOSI", ("U2", 19), ("U3", 3))
simple("LORA_NSS", ("U2", 18), ("U3", 5))
simple("LORA_RST", ("U2", 17), ("U3", 6))
simple("LORA_DIO0", ("U2", 12), ("U3", 14))
simple("LORA_DIO1", ("U2", 22), ("U3", 15))
simple("EN", ("U2", 3), ("R6", 2), ("C4", 1), ("SW1", 1))
simple("BOOT", ("U2", 27), ("R7", 2), ("SW2", 1))
simple("UART_TX", ("U2", 37), ("J7", 2))
simple("UART_RX", ("U2", 36), ("J7", 3))
simple("LED_STAT", ("U2", 23), ("R8", 1))
simple("LED_STAT_A", ("R8", 2), ("D2", 2))
simple("LED_PWR", ("R11", 2), ("D1", 2))
t0 = time.time()
fails = []
for net, terms in jobs:
    t1 = time.time()
    w = 0.25 if net == "VBUS" else 0.2
    ok = route(net, terms, w)
    print(f"  routed {net:40s} {'ok' if ok else 'FAIL'} {time.time()-t1:5.1f}s", flush=True)
    if not ok: fails.append(net)
# second pad of duplicated switch / VBUS pins
for ref, num in (("SW1", 1), ("SW2", 1), ("J6", "A9"), ("J6", "B9")):
    pass
print("routing time", round(time.time() - t0, 1), "fails", fails)

# ---------------------------------------------------------------- outline, keepouts, zones
def edge_line(a, b):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(V(*a)); s.SetEnd(V(*b)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1)); board.Add(s)
R0 = 2.0
pts = [(R0, 0), (W - R0, 0), None, (W, R0), (W, H - R0), None, (W - R0, H), (R0, H), None, (0, H - R0), (0, R0), None]
edge_line((R0, 0), (W - R0, 0)); edge_line((W, R0), (W, H - R0)); edge_line((W - R0, H), (R0, H)); edge_line((0, H - R0), (0, R0))
for (cx, cy, sa) in ((R0, R0, 180), (W - R0, R0, 270), (W - R0, H - R0, 0), (R0, H - R0, 90)):
    a = pcbnew.PCB_SHAPE(board); a.SetShape(pcbnew.SHAPE_T_ARC); a.SetLayer(pcbnew.Edge_Cuts); a.SetWidth(mm(0.1))
    a.SetCenter(V(cx, cy))
    a.SetStart(V(cx + R0 * math.cos(math.radians(sa)), cy + R0 * math.sin(math.radians(sa))))
    a.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T), True)
    board.Add(a)

def poly_zone(layer, net, poly, name="", rule=False, prio=0):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    if rule:
        z.SetIsRuleArea(True)
        for f in ("SetDoNotAllowZoneFills", "SetDoNotAllowCopperPour"):
            if hasattr(z, f): getattr(z, f)(True); break
        z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
    else:
        z.SetNet(N(net))
        z.SetLocalClearance(mm(0.25))
        z.SetMinThickness(mm(0.2))
        z.SetThermalReliefGap(mm(0.3)); z.SetThermalReliefSpokeWidth(mm(0.35))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetAssignedPriority(prio)
    if name: z.SetZoneName(name)
    ol = z.Outline(); ol.NewOutline()
    for (x, y) in poly: ol.Append(mm(x + BX), mm(y + BY))
    board.Add(z)
    return z
full = [(0, 0), (W, 0), (W, H), (0, H)]
KEEP = []
def keepout_rect(layer, x0, y0, x1, y1, name):
    KEEP.append((layer, x0, y0, x1, y1))
    poly_zone(layer, None, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], name, rule=True)
for (k, st), (_, pts_) in DLY.items():
    xs = [p[0] for p in pts_]; ys = [p[1] for p in pts_]
    keepout_rect(pcbnew.F_Cu, min(xs) - 0.9, ORY(k) + 4.4, max(xs) + 0.9, max(ys) + 1.0, f"RF meander {k}{st}")
for w in ("W1", "W2", "W3"):
    x, y, _ = PL[w]
    keepout_rect(pcbnew.F_Cu, x + 0.6, y - 7.2, x + XC + 0.9, y + 7.2, f"RF {w}")
for j in ("J1", "J2", "J3", "J4"):
    x, y, _ = PL[j]
    keepout_rect(pcbnew.In1_Cu, -0.5, y - 1.3, 5.6, y + 1.3, f"SMA launch {j}")
keepout_rect(pcbnew.In1_Cu, TJ - 1.3, H - 5.6, TJ + 1.3, H + 0.5, "SMA launch J5")
poly_zone(pcbnew.F_Cu, "GND", full, "GND_TOP")
poly_zone(pcbnew.In1_Cu, "GND", full, "GND_L2")
poly_zone(pcbnew.B_Cu, "GND", full, "GND_BOT")
poly_zone(pcbnew.In2_Cu, "+5V", [(0, 0), (108, 0), (108, 66), (W, 66), (W, H), (0, H)], "+5V_L3")
poly_zone(pcbnew.In2_Cu, "+3V3", [(108, 0), (W, 0), (W, 66), (108, 66)], "+3V3_L3")

# ---------------------------------------------------------------- GND stitching
def in_keep(x, y, layer=pcbnew.F_Cu, m=0.4):
    for (L, x0, y0, x1, y1) in KEEP:
        if L == layer and x0 - m <= x <= x1 + m and y0 - m <= y <= y1 + m: return True
    return False
ng = NC("GND")
HOLES = []
for f in board.GetFootprints():
    for pd in f.Pads():
        if pd.HasHole():
            hs = pd.GetDrillSize(); c = pd.GetPosition()
            HOLES.append((pcbnew.ToMM(c.x) - BX, pcbnew.ToMM(c.y) - BY, pcbnew.ToMM(max(hs.x, hs.y)) / 2))
def hole_ok(x, y, r=0.15, gap=0.35):
    for (hx, hy, hr) in HOLES:
        if math.hypot(hx - x, hy - y) < hr + r + gap: return False
    for (n_, vx_, vy_) in VIAS:
        if math.hypot(vx_ - x, vy_ - y) < 0.3 + gap: return False
    return True
def try_gnd_via(x, y, extra=2):
    i, j = G.cell(x, y)
    if not (2 < i < G.nx - 3 and 2 < j < G.ny - 3): return False
    if in_keep(x, y): return False
    if x < 1.2 or y < 1.2 or x > W - 1.2 or y > H - 1.2: return False
    if not G.via_ok(i, j, ng, extra_cells=extra): return False
    vx, vy = G.pos(i, j)
    if not hole_ok(vx, vy): return False
    VIA("GND", vx, vy); add_via_obs("GND", vx, vy)
    G.add_circle([0, 1], -2, vx, vy, 0.3, 0.45)   # keep stitching vias spaced
    return True
nst = 0
# fences along RF lines
for (layer, n, x1, y1, x2, y2, w) in list(TRACKS):
    if w < RG.W50 - 1e-6 or layer != pcbnew.F_Cu: continue
    L = math.hypot(x2 - x1, y2 - y1)
    if L < 0.5: continue
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    nxv, nyv = -uy, ux
    steps = int(L / 1.6) + 1
    for s_ in range(steps + 1):
        t = min(L, s_ * 1.6)
        for side in (1, -1):
            off = 1.05
            x, y = x1 + ux * t + nxv * off * side, y1 + uy * t + nyv * off * side
            if try_gnd_via(x, y, extra=1): nst += 1
# around SMA ground pads
for j in ("J1", "J2", "J3", "J4", "J5"):
    for pad in FPS[j].Pads():
        if pad.GetNumber() == "2":
            c = pad.GetPosition(); cx, cy = pcbnew.ToMM(c.x) - BX, pcbnew.ToMM(c.y) - BY
            for dx in (-0.6, 0.6, 1.8, -1.8):
                for dy in (-1.5, 0, 1.5):
                    if try_gnd_via(cx + dx, cy + dy, extra=1): nst += 1
# grid
for yy in range(0, int(H * 10) + 1, 35):
    for xx in range(0, int(W * 10) + 1, 35):
        if try_gnd_via(xx / 10.0, yy / 10.0, extra=2): nst += 1
print("stitching vias:", nst)

# ---------------------------------------------------------------- silkscreen
def silk(text, x, y, size=1.0, rot=0, layer=pcbnew.F_SilkS, bold=False):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text); t.SetPosition(V(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(size * (0.2 if bold else 0.15)))
    t.SetTextAngleDegrees(rot)
    if layer == pcbnew.B_SilkS: t.SetMirrored(True)
    board.Add(t)
    return t
for k in range(1, 5):
    silk(f"ANT{k}", 7.6, ORY(k) - 4.2, 1.0, bold=True)
silk("RF TEST", TJ + 5.2, H - 6.0, 0.9)
silk("3V3 TX RX GND", 156.9 - 3.4, 35.0, 0.8, rot=90)
silk("PWR", 135.5, 63.4, 0.8); silk("STAT", 141.0, 29.6, 0.8)
silk("ML-OPTIMIZED BEAMFORMING GROUND STATION  915 MHz  v1.0", 58.0, H - 3.0, 1.2, bold=True)
silk("TEL 599  V.C. Abuka (231398)  Univ. of Ibadan 2026", 58.0, H - 1.4, 0.8)
silk("CH1..CH4 = ANT1..ANT4  |  GPIO high on A/B adds 90/180 deg", 34.0, 2.0, 0.8)
silk("Beamforming GS v1.0 - JLC04161H-7628 4L 1.6mm ENIG", 80, 49, 1.5, layer=pcbnew.B_SilkS)

# ---------------------------------------------------------------- reference designator placement
def bb_mm(b, m=0.0):
    return (pcbnew.ToMM(b.GetX()) - BX - m, pcbnew.ToMM(b.GetY()) - BY - m,
            pcbnew.ToMM(b.GetRight()) - BX + m, pcbnew.ToMM(b.GetBottom()) - BY + m)
def ov(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])
OBST = []
CYD = {}
for f in board.GetFootprints():
    for pd in f.Pads():
        if pd.IsOnLayer(pcbnew.F_Cu) or pd.HasHole(): OBST.append(bb_mm(pd.GetBoundingBox(), 0.2))
    cy = f.GetCourtyard(pcbnew.F_CrtYd)
    if cy.OutlineCount(): CYD[f.GetReference()] = bb_mm(cy.BBox())
    else: CYD[f.GetReference()] = bb_mm(f.GetBoundingBox(False))
for d in board.GetDrawings():
    if isinstance(d, pcbnew.PCB_TEXT) and d.GetLayer() == pcbnew.F_SilkS:
        OBST.append(bb_mm(d.GetBoundingBox(), 0.2))
SILKG = []
for f in board.GetFootprints():
    for g in f.GraphicalItems():
        if g.GetLayer() == pcbnew.F_SilkS and not isinstance(g, pcbnew.PCB_TEXT):
            SILKG.append(bb_mm(g.GetBoundingBox(), 0.15))
for h_ in ("H1", "H2", "H3", "H4"):
    OBST.append(CYD[h_])
def place_text(t, box, avoid_cyd_of=None):
    x0, y0, x1, y1 = box; cx, cy_ = (x0 + x1) / 2, (y0 + y1) / 2
    t.SetPosition(V(cx, cy_)); tb = bb_mm(t.GetBoundingBox()); tw, th = tb[2] - tb[0], tb[3] - tb[1]
    cands = [(cx, y0 - th / 2 - 0.25), (cx, y1 + th / 2 + 0.25), (x0 - tw / 2 - 0.25, cy_), (x1 + tw / 2 + 0.25, cy_),
             (x0 + tw / 2, y0 - th / 2 - 0.25), (x1 - tw / 2, y0 - th / 2 - 0.25),
             (x0 + tw / 2, y1 + th / 2 + 0.25), (x1 - tw / 2, y1 + th / 2 + 0.25),
             (cx, y0 - th / 2 - 1.1), (cx, y1 + th / 2 + 1.1), (x0 - tw / 2 - 1.1, cy_), (x1 + tw / 2 + 1.1, cy_)]
    for (tx, ty) in cands:
        r = (tx - tw / 2 - 0.1, ty - th / 2 - 0.1, tx + tw / 2 + 0.1, ty + th / 2 + 0.1)
        if r[0] < 0.6 or r[1] < 0.6 or r[2] > W - 0.6 or r[3] > H - 0.6: continue
        if any(ov(r, o) for o in OBST) or any(ov(r, o) for o in SILKG): continue
        if any(ov(r, c) for k2, c in CYD.items() if k2 != avoid_cyd_of): continue
        t.SetPosition(V(tx, ty)); OBST.append(r); return True
    return False
def fpbox(ref):
    b = CYD[ref]
    for g in FPS[ref].GraphicalItems():
        if g.GetLayer() == pcbnew.F_SilkS and not isinstance(g, pcbnew.PCB_TEXT):
            gb = bb_mm(g.GetBoundingBox())
            b = (min(b[0], gb[0]), min(b[1], gb[1]), max(b[2], gb[2]), max(b[3], gb[3]))
    return b
for text, ref in (("RST", "SW1"), ("BOOT", "SW2"), ("USB-C 5V", "J6"), ("R4: LoRa RX / R5: RF TEST", "U3")):
    t = silk(text, 0, 0, 0.8)
    if not place_text(t, fpbox(ref), ref): print("  !! label not placed:", text)
nfab = 0
for ref in sorted(FPS):
    fp = FPS[ref]; rt = fp.Reference()
    if ref.startswith("H"): rt.SetLayer(pcbnew.F_Fab)
    if rt.GetLayer() != pcbnew.F_SilkS: continue
    rt.SetTextAngleDegrees(0)
    if not place_text(rt, fpbox(ref), ref):
        x0, y0, x1, y1 = CYD[ref]
        rt.SetLayer(pcbnew.F_Fab); rt.SetPosition(V((x0 + x1) / 2, (y0 + y1) / 2)); nfab += 1
print("refs moved to fab:", nfab)

# ---------------------------------------------------------------- fill and save
out = os.path.join(PRJ, NAME + ".kicad_pcb")
pcbnew.SaveBoard(out, board)
for (k, st), (dl, _) in sorted(DLY.items()):
    print(f"delay {k}{st}: extra length {dl:.3f} mm")
print("saved", out)
