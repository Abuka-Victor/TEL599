# RF geometry shared by footprint and PCB generators (all mm)
import math
W50 = 0.36      # 50 ohm microstrip, L1 over L2, JLC04161H-7628 (h=0.2104, er=4.4)
W70 = 0.18      # 70.7 ohm
DL90 = 45.0     # extra length of the 90 deg delay path (lambda_g/4 = 45.9 mm, -2% for solder mask)
DL180 = 90.0    # extra length of the 180 deg delay path
L_ARM = 46.6    # Wilkinson lambda/4 arm at 70.7 ohm (47.5 mm, -2% for solder mask)
# Wilkinson
WK_G = 1.02     # port spacing (0402 resistor pad pitch)
WK_P = 1.2      # row pitch of arm serpentine
WK_Y0 = 1.5
WK_XA = 1.2
WK_N = 5

def plen(pts):
    return sum(math.hypot(b[0]-a[0], b[1]-a[1]) for a, b in zip(pts, pts[1:]))

def wilkinson_arm(sign=-1):
    """Upper arm (sign=-1) from P1 (0, -G/2) to COM (Xc, 0); lower arm mirrored."""
    g2 = WK_G / 2
    fixed = WK_XA + (WK_Y0 - g2) + (WK_N - 1) * WK_P + (WK_Y0 + (WK_N - 1) * WK_P)
    # remaining: (N-1)*(xb-xa) + (Xc - xa), Xc = xb + 1.2
    xb = (L_ARM - fixed + (WK_N - 1) * WK_XA + WK_XA - 1.2) / WK_N
    xc = xb + 1.2
    pts = [(0, g2), (WK_XA, g2), (WK_XA, WK_Y0)]
    y = WK_Y0
    for r in range(WK_N):
        last = (r == WK_N - 1)
        if r % 2 == 0:
            pts.append((xc if last else xb, y))
        else:
            pts.append((WK_XA, y))
        if not last:
            y += WK_P
            pts.append((pts[-1][0], y))
    pts.append((xc, 0))
    pts = [(x, sign * -1 * yy) if sign == 1 else (x, -yy) for x, yy in pts]
    return pts, xc

def delay_path(a, b, y_start, yt, p, nv, n_left, target, x_from, x_to):
    """Serpentine with vertical fingers.
    Path: (x_from,y_start)->(a,y_start)->(a,yt)->(xL,yt)->fingers->(xR,yt)->(b,yt)->(b,y_start)->(x_to,y_start).
    Returns points with finger depth solved so that the path length equals target."""
    xL = a - n_left * p
    xR = xL + (nv - 1) * p
    assert xL <= a and xR >= b and b - a >= p - 1e-9
    def build(h):
        pts = [(x_from, y_start), (a, y_start), (a, yt), (xL, yt)]
        yb = yt + h
        x = xL
        for i in range(nv):
            top = yt if (i == 0 or i == nv - 1) else yt + p
            if i % 2 == 0:   # going down
                if i != 0: pts.append((x, top))
                pts.append((x, yb))
            else:            # going up
                pts.append((x, top))
            if i < nv - 1:
                x += p
                pts.append((x, yb if i % 2 == 0 else top))
        pts += [(b, yt), (b, y_start), (x_to, y_start)]
        # remove duplicates
        out = [pts[0]]
        for q in pts[1:]:
            if abs(q[0]-out[-1][0]) > 1e-9 or abs(q[1]-out[-1][1]) > 1e-9: out.append(q)
        return out
    lo, hi = p + 0.05, 60.0
    for _ in range(80):
        m = (lo + hi) / 2
        if plen(build(m)) < target: lo = m
        else: hi = m
    pts = build(hi)
    return pts, hi

if __name__ == "__main__":
    up, xc = wilkinson_arm(-1)
    print("arm len", round(plen(up), 3), "Xc", round(xc, 3), up)
