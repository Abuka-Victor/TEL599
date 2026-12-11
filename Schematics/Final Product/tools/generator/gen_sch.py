import sys, os, uuid, math, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find, find1, Sym
import design as D
OUT = sys.argv[1]
SYSLIB = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols/"
LOCAL = {D.LIB: os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib", "FYP_Board.kicad_sym")}
VER = 20260306
NS = uuid.UUID("6b1f7a52-3c1e-4d55-9a0b-5c7e2f9d1a11")
def U(*k): return str(uuid.uuid5(NS, "/".join(map(str, k))))
G = 2.54
def snap(v): return round(round(v / G) * G, 4)
def r4(v): return round(v + 0.0, 4)

_libcache = {}
def libfile(lib):
    if lib not in _libcache:
        path = LOCAL.get(lib, SYSLIB + lib + ".kicad_sym")
        _libcache[lib] = {s[1]: s for s in find(parse(open(path).read())[0], 'symbol')}
    return _libcache[lib]

def embedded(lib_id):
    lib, name = lib_id.split(":")
    syms = libfile(lib)
    s = syms[name]
    ext = find1(s, 'extends')
    out = [Sym('symbol'), lib_id]
    if ext:
        base = syms[ext[1]]
        child_props = {p[1]: p for p in find(s, 'property')}
        for it in base[2:]:
            if isinstance(it, list) and it[0] == 'property' and it[1] in child_props:
                out.append(child_props.pop(it[1]))
            elif isinstance(it, list) and it[0] == 'symbol':
                sub = list(it); sub[1] = sub[1].replace(ext[1], name, 1); out.append(sub)
            elif isinstance(it, list) and it[0] == 'embedded_fonts':
                continue
            else:
                out.append(it)
        for p in child_props.values():
            out.append(p)
        out.append([Sym('embedded_fonts'), Sym('no')])
    else:
        out += s[2:]
    return out, (syms[ext[1]] if ext else s)

def lib_pins(lib_id):
    _, base = embedded(lib_id)
    pins = []
    def walk(x):
        for i in x:
            if isinstance(i, list) and i and i[0] == 'pin':
                at = find1(i, 'at'); nu = find1(i, 'number')
                pins.append((nu[1], float(at[1]), float(at[2]), float(at[3])))
            elif isinstance(i, list): walk(i)
    walk(base)
    return pins

def lib_props(lib_id):
    e, _ = embedded(lib_id)
    return {p[1]: p for p in find(e, 'property')}

def xf(px, py, rot):
    # lib (y up) offset -> schematic (y down) offset, with symbol rotation rot (CCW visual)
    sx, sy = px, -py
    r = math.radians(rot)
    c, s = round(math.cos(r)), round(math.sin(r))
    return (sx * c + sy * s, -sx * s + sy * c)

def outward(ang, rot):
    bx, by = xf(math.cos(math.radians(ang)), math.sin(math.radians(ang)), rot)
    return (-round(bx), -round(by))

def eff(size=1.27, justify=None, hide=False):
    e = [Sym('effects'), [Sym('font'), [Sym('size'), size, size]]]
    if justify: e.append([Sym('justify')] + [Sym(j) for j in justify.split()])
    if hide: e.append([Sym('hide'), Sym('yes')])
    return e

ROOT_UUID = U("root")
pwr_count = [0]

def sheet_items(si):
    sheet_uuid = U("sheet", si)
    path = f"/{ROOT_UUID}/{sheet_uuid}"
    items = []
    used = set()
    segs = []   # (a, b, net, owner)
    placed = []
    def inst(ref):
        return [Sym('instances'), [Sym('project'), D.PROJECT, [Sym('path'), path, [Sym('reference'), ref], [Sym('unit'), 1]]]]
    def wire(a, b):
        items.append([Sym('wire'), [Sym('pts'), [Sym('xy'), r4(a[0]), r4(a[1])], [Sym('xy'), r4(b[0]), r4(b[1])]],
                      [Sym('stroke'), [Sym('width'), 0], [Sym('type'), Sym('default')]], [Sym('uuid'), U(path, 'w', a, b)]])
    def power(net, at, d):
        used.add("power:" + net)
        pwr_count[0] += 1
        ref = f"#PWR{pwr_count[0]:04d}"
        if net == "GND":
            rot = {(0, 1): 0, (0, -1): 180, (1, 0): 90, (-1, 0): 270}[d]
        else:
            rot = {(0, -1): 0, (0, 1): 180, (1, 0): 270, (-1, 0): 90}[d]
        vx, vy = xf(0, -5.08 if net == "GND" else 5.08, rot)
        items.append([Sym('symbol'), [Sym('lib_id'), "power:" + net], [Sym('at'), r4(at[0]), r4(at[1]), rot],
                      [Sym('unit'), 1], [Sym('exclude_from_sim'), Sym('no')], [Sym('in_bom'), Sym('yes')],
                      [Sym('on_board'), Sym('yes')], [Sym('dnp'), Sym('no')], [Sym('uuid'), U(path, 'pwr', ref)],
                      [Sym('property'), "Reference", ref, [Sym('at'), r4(at[0]), r4(at[1]), 0], eff(hide=True)],
                      [Sym('property'), "Value", net, [Sym('at'), r4(at[0] + vx), r4(at[1] + vy), 0], eff()],
                      [Sym('property'), "Footprint", "", [Sym('at'), r4(at[0]), r4(at[1]), 0], eff(hide=True)],
                      [Sym('property'), "Datasheet", "", [Sym('at'), r4(at[0]), r4(at[1]), 0], eff(hide=True)],
                      [Sym('pin'), "1", [Sym('uuid'), U(path, 'pwrpin', ref)]], inst(ref)])
    def label(net, at, d):
        ang = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}[d]
        just = {0: "left bottom", 180: "right bottom", 90: "left bottom", 270: "right bottom"}[ang]
        if net in D.GLOBAL:
            gj = {0: "left", 180: "right", 90: "left", 270: "right"}[ang]
            items.append([Sym('global_label'), net, [Sym('shape'), Sym('bidirectional')],
                          [Sym('at'), r4(at[0]), r4(at[1]), ang], [Sym('fields_autoplaced'), Sym('yes')],
                          eff(justify=gj), [Sym('uuid'), U(path, 'gl', net, at)],
                          [Sym('property'), "Intersheetrefs", "${INTERSHEET_REFS}",
                           [Sym('at'), r4(at[0]), r4(at[1]), 0], eff(justify=gj, hide=True)]])
        else:
            items.append([Sym('label'), net, [Sym('at'), r4(at[0]), r4(at[1]), ang], eff(justify=just),
                          [Sym('uuid'), U(path, 'lb', net, at)]])
    for p in [p for p in D.parts if p['sheet'] == si]:
        lib_id = p['lib_id']; used.add(lib_id)
        X, Y = snap(p['at'][0]), snap(p['at'][1]); rot = p['rot']
        props = lib_props(lib_id)
        sym = [Sym('symbol'), [Sym('lib_id'), lib_id], [Sym('at'), X, Y, rot], [Sym('unit'), 1],
               [Sym('exclude_from_sim'), Sym('no')], [Sym('in_bom'), Sym('no') if p['ref'][0] in 'WH' else Sym('yes')],
               [Sym('on_board'), Sym('yes')],
               [Sym('dnp'), Sym('yes') if p['dnp'] else Sym('no')], [Sym('fields_autoplaced'), Sym('yes')],
               [Sym('uuid'), U(path, 'sym', p['ref'])]]
        def ppos(key, default):
            pr = props.get(key)
            if pr is None: return default
            at = find1(pr, 'at'); dx, dy = xf(float(at[1]), float(at[2]), rot)
            return (r4(X + dx), r4(Y + dy))
        rp = ppos("Reference", (X, Y - 5)); vp = ppos("Value", (X, Y + 5))
        if p['lib_id'] in ("Device:R_Small", "Device:C_Small", "Device:LED_Small", "Device:Polyfuse"):
            if rot in (90, 270):
                rp, vp = (X, r4(Y - 2.54)), (X, r4(Y + 3.81))
            else:
                rp, vp = (r4(X + 2.54), r4(Y - 1.27)), (r4(X + 2.54), r4(Y + 1.27))
            jl = "left" if rot not in (90, 270) else None
        else:
            jl = None
        fields = [("Reference", p['ref'], rp, False, jl), ("Value", p['value'], vp, False, jl),
                  ("Footprint", p['fp'], (X, Y), True, None),
                  ("Datasheet", (props.get("Datasheet") or [0, 0, ""])[2], (X, Y), True, None),
                  ("Description", p['desc'] or (props.get("Description") or [0, 0, ""])[2], (X, Y), True, None),
                  ("MPN", p['mpn'], (X, Y), True, None), ("LCSC", p['lcsc'], (X, Y), True, None)]
        for k, v, pos, hide, j in fields:
            sym.append([Sym('property'), k, v, [Sym('at'), pos[0], pos[1], 0], eff(justify=j, hide=hide)])
        pins = lib_pins(lib_id)
        for num, *_ in pins:
            sym.append([Sym('pin'), num, [Sym('uuid'), U(path, 'pin', p['ref'], num)]])
        sym.append(inst(p['ref']))
        items.append(sym)
        # connections, grouped by location
        groups = {}
        for num, px, py, ang in pins:
            dx, dy = xf(px, py, rot)
            key = (r4(X + dx), r4(Y + dy))
            groups.setdefault(key, []).append((num, ang))
        for (ex, ey), lst in groups.items():
            nets = set()
            for num, ang in lst:
                if num not in p['nets']:
                    raise SystemExit(f"{p['ref']} pin {num} has no net assignment")
                nets.add(p['nets'][num])
            if len(nets) != 1:
                raise SystemExit(f"{p['ref']} stacked pins {lst} disagree: {nets}")
            net = nets.pop()
            d = outward(lst[0][1], rot)
            if net is None:
                items.append([Sym('no_connect'), [Sym('at'), ex, ey], [Sym('uuid'), U(path, 'nc', p['ref'], ex, ey)]])
                continue
            end = (r4(ex + d[0] * G), r4(ey + d[1] * G))
            wire((ex, ey), end)
            segs.append(((ex, ey), end, net, p['ref']))
            if net in D.POWER: power(net, end, d)
            else: label(net, end, d)
    # PWR_FLAGs on the power sheet
    if si == 0:
        for i, net in enumerate(["+5V", "GND", "VBUS"]):
            x, y = snap(250 + 0 * i), snap(150 + 12 * i)
            used.add("power:PWR_FLAG")
            ref = f"#FLG{i+1:02d}"
            items.append([Sym('symbol'), [Sym('lib_id'), "power:PWR_FLAG"], [Sym('at'), x, y, 0], [Sym('unit'), 1],
                          [Sym('exclude_from_sim'), Sym('no')], [Sym('in_bom'), Sym('yes')], [Sym('on_board'), Sym('yes')],
                          [Sym('dnp'), Sym('no')], [Sym('uuid'), U(path, 'flag', i)],
                          [Sym('property'), "Reference", ref, [Sym('at'), x, y, 0], eff(hide=True)],
                          [Sym('property'), "Value", "PWR_FLAG", [Sym('at'), x, r4(y - 3.81), 0], eff()],
                          [Sym('property'), "Footprint", "", [Sym('at'), x, y, 0], eff(hide=True)],
                          [Sym('property'), "Datasheet", "", [Sym('at'), x, y, 0], eff(hide=True)],
                          [Sym('pin'), "1", [Sym('uuid'), U(path, 'flagpin', i)]], inst(ref)])
            end = (x, r4(y + G))
            wire((x, y), end)
            if net in D.POWER: power(net, end, (0, 1))
            else: label(net, end, (0, 1))
    def onseg(pt, a, b):
        (x, y), (x1, y1), (x2, y2) = pt, a, b
        if abs((x2-x1)*(y-y1) - (y2-y1)*(x-x1)) > 1e-6: return False
        return min(x1,x2)-1e-6 <= x <= max(x1,x2)+1e-6 and min(y1,y2)-1e-6 <= y <= max(y1,y2)+1e-6
    for i, (a, b, n, o) in enumerate(segs):
        for j, (c, d2, m, o2) in enumerate(segs):
            if i != j and n != m and (onseg(c, a, b) or onseg(d2, a, b)):
                print(f"CONFLICT sheet {si}: {o}:{n} {a}-{b} touches {o2}:{m} {c}-{d2}")
    # stub end vs other symbol pin bodies is checked by ERC; also check label text boxes roughly
    for (x, y, t, sz) in D.NOTES.get(si, []):
        items.append([Sym('text'), t, [Sym('exclude_from_sim'), Sym('no')], [Sym('at'), x, y, 0],
                      eff(size=sz, justify="left top"), [Sym('uuid'), U(path, 'note', x, y)]])
    libsyms = [embedded(l)[0] for l in sorted(used)]
    return sheet_uuid, libsyms, items

def title_block(title, n):
    return [Sym('title_block'), [Sym('title'), title], [Sym('date'), "2026-12-11"], [Sym('rev'), "1.0"],
            [Sym('company'), "University of Ibadan - Dept. of Electrical and Electronic Engineering"],
            [Sym('comment'), 1, "TEL 599 Final-Year Project: ML-Optimized Beamforming for Drone Communications"],
            [Sym('comment'), 2, "Victor Chimere Abuka (231398) - Supervisor: Dr Adetoyi"],
            [Sym('comment'), 3, "915 MHz 4-element switched-line beamforming ground station, single-board version"]]

def write(fname, tree):
    open(os.path.join(OUT, fname), "w").write(dump(tree) + "\n")

for si, (fname, name, paper) in enumerate(D.SHEETS):
    suid, libsyms, items = sheet_items(si)
    tree = [Sym('kicad_sch'), [Sym('version'), VER], [Sym('generator'), "eeschema"], [Sym('generator_version'), "10.0"],
            [Sym('uuid'), suid], [Sym('paper'), paper], title_block(name, si + 2),
            [Sym('lib_symbols')] + libsyms] + items + [[Sym('embedded_fonts'), Sym('no')]]
    write(fname, tree)

# Root sheet
items = []
for si, (fname, name, paper) in enumerate(D.SHEETS):
    col, row = si % 4, si // 4
    x, y = 25 + col * 95, 120 + row * 45
    w, h = 80, 30
    items.append([Sym('sheet'), [Sym('at'), x, y], [Sym('size'), w, h], [Sym('exclude_from_sim'), Sym('no')],
                  [Sym('in_bom'), Sym('yes')], [Sym('on_board'), Sym('yes')], [Sym('dnp'), Sym('no')],
                  [Sym('fields_autoplaced'), Sym('yes')],
                  [Sym('stroke'), [Sym('width'), 0.1524], [Sym('type'), Sym('solid')]],
                  [Sym('fill'), [Sym('color'), 0, 0, 0, 0.0]], [Sym('uuid'), U("sheet", si)],
                  [Sym('property'), "Sheetname", name, [Sym('at'), x, r4(y - 0.7116), 0], eff(justify="left bottom")],
                  [Sym('property'), "Sheetfile", fname, [Sym('at'), x, r4(y + h + 0.5884), 0], eff(justify="left top")],
                  [Sym('instances'), [Sym('project'), D.PROJECT, [Sym('path'), f"/{ROOT_UUID}", [Sym('page'), str(si + 2)]]]]])
root_text = (
 "ML-OPTIMIZED BEAMFORMING GROUND STATION - SINGLE-BOARD (FAB-READY) VERSION\n\n"
 "Signal chain:  ANT1..ANT4 (printed dipoles, SMA)  ->  2-bit switched-line phase shifter per element\n"
 "(4x HMC349ALP4CE, 90 deg + 180 deg microstrip delay lines)  ->  3x on-PCB Wilkinson 4:1 combiner\n"
 "->  RFM95W (SX1276) LoRa receiver at 915 MHz  ->  ESP32-S3 (INT8 beam-selection network, TFLM).\n\n"
 "This board integrates on one 4-layer PCB what the prototype built from HMC349 modules, RG316 delay\n"
 "cables, a packaged SMA combiner and an ESP32-S3-DevKitC-1, removing most connectors and cable loss\n"
 "(report Section 3.6.4 and Recommendation 3). The GPIO assignment is unchanged, so the prototype\n"
 "firmware runs as-is (enable USB CDC On Boot for the native USB port).\n\n"
 "Board: 4 layers, 1.6 mm, JLC04161H-7628 stackup. L1 RF + components, L2 solid GND,\n"
 "L3 +5V / +3V3 planes, L4 control routing + GND. 50 ohm = 0.36 mm, 70.7 ohm = 0.18 mm on L1.\n"
 "After assembly re-measure all 16 channel states on a VNA (J5 RF_TEST) and rebuild the codebook.")
items.append([Sym('text'), root_text, [Sym('exclude_from_sim'), Sym('no')], [Sym('at'), 25, 30, 0],
              eff(size=2.2, justify="left top"), [Sym('uuid'), U("roottext")]])
tree = [Sym('kicad_sch'), [Sym('version'), VER], [Sym('generator'), "eeschema"], [Sym('generator_version'), "10.0"],
        [Sym('uuid'), ROOT_UUID], [Sym('paper'), "A3"], title_block("ML-Optimized Beamforming Ground Station (915 MHz)", 1),
        [Sym('lib_symbols')]] + items + [[Sym('sheet_instances'), [Sym('path'), "/", [Sym('page'), "1"]]],
        [Sym('embedded_fonts'), Sym('no')]]
write(D.PROJECT + ".kicad_sch", tree)
print("schematic written")
