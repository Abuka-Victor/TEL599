# Small grid A* router (2 layers: F.Cu=0, B.Cu=1) for low-speed signal nets.
import math, heapq
from array import array

class Grid:
    def __init__(self, x0, y0, w, h, g):
        self.x0, self.y0, self.g = x0, y0, g
        self.nx, self.ny = int(math.ceil(w / g)) + 1, int(math.ceil(h / g)) + 1
        n = self.nx * self.ny
        self.occ = [array('i', [-1]) * n, array('i', [-1]) * n]   # inflated foreign-copper owner
        self.fok = bytearray(b'\x01') * n        # F.Cu routing allowed
        self.vok = bytearray(b'\x01') * n        # via allowed (region)
    def idx(self, i, j): return j * self.nx + i
    def cell(self, x, y): return (int(round((x - self.x0) / self.g)), int(round((y - self.y0) / self.g)))
    def pos(self, i, j): return (self.x0 + i * self.g, self.y0 + j * self.g)
    def _mark(self, layer, net, i0, i1, j0, j1, test):
        o = self.occ[layer]; nx = self.nx
        for j in range(max(0, j0), min(self.ny - 1, j1) + 1):
            y = self.y0 + j * self.g
            for i in range(max(0, i0), min(self.nx - 1, i1) + 1):
                x = self.x0 + i * self.g
                if test(x, y):
                    k = j * nx + i; v = o[k]
                    if v == -1: o[k] = net
                    elif v != net: o[k] = -2
    def add_rect(self, layers, net, cx, cy, hw, hh, infl):
        g = self.g
        i0, j0 = self.cell(cx - hw - infl, cy - hh - infl); i1, j1 = self.cell(cx + hw + infl, cy + hh + infl)
        def t(x, y):
            dx = max(abs(x - cx) - hw, 0); dy = max(abs(y - cy) - hh, 0)
            return dx * dx + dy * dy <= infl * infl
        for L in layers: self._mark(L, net, i0 - 1, i1 + 1, j0 - 1, j1 + 1, t)
    def add_circle(self, layers, net, cx, cy, r, infl):
        R = r + infl
        i0, j0 = self.cell(cx - R, cy - R); i1, j1 = self.cell(cx + R, cy + R)
        t = lambda x, y: (x - cx) ** 2 + (y - cy) ** 2 <= R * R
        for L in layers: self._mark(L, net, i0 - 1, i1 + 1, j0 - 1, j1 + 1, t)
    def add_seg(self, layers, net, x1, y1, x2, y2, hw, infl):
        R = hw + infl
        i0, j0 = self.cell(min(x1, x2) - R, min(y1, y2) - R); i1, j1 = self.cell(max(x1, x2) + R, max(y1, y2) + R)
        dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
        def t(x, y):
            if L2 == 0: u = 0
            else: u = max(0, min(1, ((x - x1) * dx + (y - y1) * dy) / L2))
            px, py = x1 + u * dx - x, y1 + u * dy - y
            return px * px + py * py <= R * R
        for L in layers: self._mark(L, net, i0 - 1, i1 + 1, j0 - 1, j1 + 1, t)
    def free(self, layer, k, net):
        v = self.occ[layer][k]
        return v == -1 or v == net
    def via_ok(self, i, j, net, extra_cells=1):
        if not self.vok[self.idx(i, j)]: return False
        for L in (0, 1):
            for dj in range(-extra_cells, extra_cells + 1):
                for di in range(-extra_cells, extra_cells + 1):
                    ii, jj = i + di, j + dj
                    if not (0 <= ii < self.nx and 0 <= jj < self.ny): return False
                    if not self.free(L, jj * self.nx + ii, net): return False
        return True

DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]

def astar(G, net, sources, targets, via_cost=12.0, turn_cost=0.4, max_exp=3_000_000):
    """sources/targets: sets of (layer, i, j). Returns list of (layer,i,j)."""
    tl = list(targets)
    tcent = {}
    for (L, i, j) in tl: tcent[(i, j)] = 1
    tpts = list(tcent.keys())
    if len(tpts) > 40: tpts = tpts[::max(1, len(tpts) // 40)]
    def h(i, j):
        best = 1e18
        for (ti, tj) in tpts:
            dx, dy = abs(ti - i), abs(tj - j)
            v = max(dx, dy) + 0.4142 * min(dx, dy)
            if v < best: best = v
        return best * 1.02
    nx = G.nx
    openh = []; gsc = {}; came = {}
    for (L, i, j) in sources:
        s = (L, i, j, -1)
        gsc[s] = 0.0; came[s] = None
        heapq.heappush(openh, (h(i, j), 0.0, s))
    tset = set(targets)
    exp = 0
    while openh:
        f, gcur, s = heapq.heappop(openh)
        if gsc.get(s, 1e18) < gcur - 1e-9: continue
        L, i, j, d = s
        if (L, i, j) in tset:
            path = []; cur = s
            while cur is not None:
                path.append(cur[:3]); cur = came[cur]
            return path[::-1]
        exp += 1
        if exp > max_exp: return None
        for nd, (di, dj) in enumerate(DIRS):
            ii, jj = i + di, j + dj
            if not (0 <= ii < nx and 0 <= jj < G.ny): continue
            k = jj * nx + ii
            if not G.free(L, k, net): continue
            if L == 0 and not G.fok[k] and (0, ii, jj) not in tset: continue
            if di and dj:
                # avoid cutting corners between two blocked orthogonals
                if not G.free(L, j * nx + ii, net) and not G.free(L, jj * nx + i, net): continue
                c = 1.4142
            else: c = 1.0
            if d != -1 and d != nd: c += turn_cost
            ns = (L, ii, jj, nd); ng = gcur + c
            if ng < gsc.get(ns, 1e18):
                gsc[ns] = ng; came[ns] = s
                heapq.heappush(openh, (ng + h(ii, jj), ng, ns))
        # via
        if G.via_ok(i, j, net):
            ns = (1 - L, i, j, -1); ng = gcur + via_cost
            if ng < gsc.get(ns, 1e18):
                gsc[ns] = ng; came[ns] = s
                heapq.heappush(openh, (ng + h(i, j), ng, ns))
    return None

def simplify(path):
    """Split path into runs per layer; returns list of ('seg', L, (i,j), (i,j)) and ('via', (i,j))."""
    out = []
    if not path: return out
    run = [path[0]]
    def flush(run):
        pts = [(p[1], p[2]) for p in run]
        if len(pts) < 2: return
        res = [pts[0]]
        for k in range(1, len(pts) - 1):
            a, b, c = res[-1], pts[k], pts[k + 1]
            d1 = (b[0] - a[0], b[1] - a[1]); d2 = (c[0] - b[0], c[1] - b[1])
            if d1[0] * d2[1] - d1[1] * d2[0] == 0 and d1[0] * d2[0] + d1[1] * d2[1] > 0: continue
            res.append(b)
        res.append(pts[-1])
        for a, b in zip(res, res[1:]): out.append(('seg', run[0][0], a, b))
    for p in path[1:]:
        if p[0] != run[-1][0]:
            flush(run); out.append(('via', (p[1], p[2]))); run = [p]
        else: run.append(p)
    flush(run)
    return out
