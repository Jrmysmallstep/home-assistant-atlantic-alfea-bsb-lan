"""Construit le décor « maison à étage » à partir des images de la carte photo.

RDC = circuit 1, étage = circuit 2, deux planchers chauffants, sans radiateur.
Usage : python3 tools/generer_maison_etage.py  (Pillow, numpy, opencv)
"""
from pathlib import Path

import cv2
import numpy as np

WWW = Path(__file__).resolve().parents[1] / "custom_components/atlantic_alfea_controller/www"
SRC, DST = WWW / "pac_synoptique", WWW / "pac_synoptique_etage"
W, H = 2048, 1152
S = 700            # décalage du rez-de-chaussée
CUT = 297          # hauteur de mur retirée à l'étage
HH = S + H - 40 - CUT          # 1515 : les deux niveaux ont la même hauteur
K = 0.6            # échelle du module intérieur
EXT = 830          # largeur du décor extérieur (les murs de gauche sont retirés)
SETS = ["jour", "nuit"] + [f"{t}_{m}" for t in ("jour", "nuit") for m in ("brouillard", "neige", "pluie")]

# Dessus du carrelage, découpe du plancher chauffant exclue (pixels image d'origine).
FLOOR = [(1067, 799), (1973, 799), (1973, 851), (2048, 859), (2048, 955), (1969, 908), (1943, 903),
         (1885, 888), (1850, 875), (1813, 867), (1811, 853), (1437, 855), (1437, 869), (1383, 872),
         (1383, 879), (1405, 893), (1405, 915), (1351, 915), (1363, 941), (1391, 951), (1391, 1017),
         (750, 1017), (850, 848), (880, 840), (1067, 840)]


def tiles():
    rng = np.random.default_rng(3)
    t = np.full((900, 1900, 3), 0, np.float32)
    for y in range(0, 900, 190):
        for x in range(0, 1900, 190):
            t[y:y + 190, x:x + 190] = 138 + rng.uniform(-7, 7)
    noise = cv2.GaussianBlur(rng.normal(0, 26, t.shape[:2]).astype(np.float32), (0, 0), 2)
    t += noise[..., None]
    t[::190] = t[1::190] = t[2::190] = 82
    t[:, ::190] = t[:, 1::190] = t[:, 2::190] = 82
    return np.clip(t * np.array([0.96, 0.99, 1.02], np.float32), 0, 255).astype(np.uint8)


def chevrons():
    rng = np.random.default_rng(11)
    t = np.zeros((900, 1900, 3), np.uint8)
    col, plank = 120, 48
    for i in range(0, 1900 // col + 1):
        x0, x1 = i * col, (i + 1) * col
        rise = col if i % 2 == 0 else -col
        for y in range(-col * 2, 900 + col * 2, plank):
            a, b = (y, y - rise) if rise > 0 else (y + rise, y)
            pts = np.array([(x0, a), (x1, b), (x1, b + plank), (x0, a + plank)], np.int32)
            k = rng.uniform(0.82, 1.14)
            colour = tuple(int(c * k) for c in (66, 102, 148))  # BGR, chêne
            cv2.fillConvexPoly(t, pts, colour, cv2.LINE_AA)
            for _ in range(3):
                o = int(rng.integers(6, plank - 6))
                cv2.line(t, (x0, a + o), (x1, b + o), tuple(int(c * .86) for c in colour), 1, cv2.LINE_AA)
            cv2.polylines(t, [pts], True, (30, 55, 90), 2, cv2.LINE_AA)
        cv2.line(t, (x0, 0), (x0, 900), (28, 50, 84), 3)
    return t


def lay(img, texture, gain, floor=FLOOR):
    """Pose une texture en perspective sur le sol en gardant l'éclairage d'origine."""
    mask = np.zeros(img.shape[:2], np.uint8)
    cv2.fillPoly(mask, [np.array(floor, np.int32)], 255, cv2.LINE_AA)
    src = np.float32([(0, 0), (1900, 0), (1900, 900), (0, 900)])
    dst = np.float32([(710, 799), (2158, 799), (2500, 1017), (600, 1017)])
    warped = cv2.warpPerspective(texture, cv2.getPerspectiveTransform(src, dst), (W, H), flags=cv2.INTER_AREA)
    lum = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    mean = float(lum[mask > 200].mean())
    light = cv2.medianBlur(np.where(mask > 200, lum, int(mean)).astype(np.uint8), 41)
    light = cv2.GaussianBlur(light, (0, 0), 12).astype(np.float32) / mean
    new = np.clip(warped.astype(np.float32) * light[..., None] * gain, 0, 255)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    pipes = cv2.dilate(((hsv[..., 1] > 170) & (hsv[..., 2] > 60)).astype(np.uint8), np.ones((3, 3), np.uint8))
    pipes[:] = 0                                     # plus de piquage au sol à préserver
    a = (mask.astype(np.float32) / 255 * (1 - pipes))[..., None]
    return (img * (1 - a) + new * a).astype(np.uint8)


def clean_room(img):
    """La même pièce sans module, radiateur ni tuyaux."""
    out = img.copy()
    x0, x1, y0, y1 = 872, 1972, 250, 776
    wall = out[y0:y1, x0:x1].astype(np.float32)
    hsv = cv2.cvtColor(out[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    keep = np.ones(wall.shape[:2], bool)
    for a, b, c, d in ((872, 1066, 262, 776), (1590, 1870, 590, 750), (1295, 1460, 640, 776)):
        keep[max(c - y0, 0):d - y0, a - x0:b - x0] = False
    blocked = cv2.dilate((hsv[..., 1] > 130).astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
    keep &= ~blocked
    ys, xs = np.nonzero(keep)
    ys, xs = ys[::37], xs[::37]

    def basis(x, y):
        x, y = x / (x1 - x0), y / (y1 - y0)
        return np.stack([x ** i * y ** j for i in range(6) for j in range(6 - i)], -1).astype(np.float32)

    gy, gx = np.mgrid[0:y1 - y0, 0:x1 - x0]
    grid = basis(gx, gy)
    rng = np.random.default_rng(5)
    grain = cv2.GaussianBlur(rng.normal(0, .6, gx.shape).astype(np.float32), (0, 0), .8)
    fill = np.empty_like(wall)
    for ch in range(3):
        coef = np.linalg.lstsq(basis(xs, ys), wall[ys, xs, ch], rcond=None)[0]
        fill[..., ch] = grid @ coef + grain
    out[y0:y1, x0:x1] = np.clip(fill, 0, 255).astype(np.uint8)
    edge = out[y0:y1, 1100:1140].astype(np.float32).mean(axis=1, keepdims=True)
    ramp = np.clip((1140 - np.arange(x0, 1140)) / 40, 0, 1)[None, :, None]
    shade = np.clip(.97 + (np.arange(x0, 1140) - x0) / 6000, .97, 1)[None, :, None]
    part = out[y0:y1, x0:1140].astype(np.float32)
    out[y0:y1, x0:1140] = np.clip(part * (1 - ramp) + edge * shade * ramp, 0, 255).astype(np.uint8)
    strip = img[776:799, 1500:1900]
    for x in range(x0, x1, 400):
        w = min(400, x1 - x)
        out[776:799, x:x + w] = strip[:, :w]
    out[799:850, 872:1068] = out[799:850, 1070:1266]                 # sol sous le module
    out[330:790, 842:884] = cv2.resize(out[250:330, 842:884], (42, 460))
    stub = np.zeros(out.shape[:2], np.uint8)
    stub[785:830, 840:884] = 255
    return cv2.inpaint(out, stub, 7, cv2.INPAINT_TELEA)


def pipe(img, pts, colour, scale=1.0):
    pts = np.array(pts, np.int32)
    for width, k, off in ((int(9 * scale), .45, 0), (max(2, int(6 * scale)), 1.0, 0), (1, 1.7, -1)):
        c = tuple(int(min(255, v * k)) for v in colour)
        cv2.polylines(img, [pts + (off, off)], False, c, width, cv2.LINE_AA)


def valve(img, cx, cy):
    """Vanne 3 voies en laiton avec son moteur, dessinée en 4x puis réduite."""
    k = 4
    w, h = 130 * k, 140 * k
    rgb = np.zeros((h, w, 3), np.float32)
    a = np.zeros((h, w), np.float32)

    def cyl(x0, y0, x1, y1, colour, vertical=False):
        x0, y0, x1, y1 = (v * k for v in (x0, y0, x1, y1))
        n = (x1 - x0) if vertical else (y1 - y0)
        t = np.linspace(-1, 1, n)
        shade = .38 + .72 * np.sqrt(np.clip(1 - t ** 2, 0, 1)) + .55 * np.exp(-((t + .35) / .16) ** 2)
        line = shade[:, None] * np.array(colour, np.float32)
        rgb[y0:y1, x0:x1] = line[None] if vertical else line[:, None]
        a[y0:y1, x0:x1] = 1

    brass, nut = (62, 150, 196), (48, 122, 165)
    cyl(10, 82, 120, 104, brass)                      # corps
    cyl(54, 93, 76, 134, brass, True)                 # sortie ballon
    for x in (10, 32, 86, 108):
        cyl(x, 77, x + 12, 109, nut)                  # écrous
    cyl(49, 116, 81, 128, nut, True)
    cyl(48, 78, 82, 108, brass)                       # boisseau
    cyl(56, 58, 74, 80, (150, 150, 155), True)        # axe
    cyl(36, 14, 94, 62, (58, 60, 66), True)           # moteur
    cyl(36, 14, 94, 26, (40, 40, 175), True)          # capot rouge
    rgb = cv2.resize(np.clip(rgb, 0, 255), (100, 108), interpolation=cv2.INTER_AREA)
    a = cv2.resize(a, (100, 108), interpolation=cv2.INTER_AREA)[..., None]
    y, x = cy - 72, cx - 50
    roi = img[y:y + 108, x:x + 100].astype(np.float32)
    shadow = cv2.GaussianBlur(np.roll(np.roll(a[..., 0], 6, 0), 6, 1), (0, 0), 4)[..., None]
    roi *= 1 - .5 * shadow
    img[y:y + 108, x:x + 100] = np.clip(roi * (1 - a) + rgb * a * (roi.mean() / 140 + .35).clip(.55, 1.05), 0, 255)


RED, BLUE = (36, 46, 170), (150, 92, 30)          # BGR
PURPLE, CYAN = (170, 62, 122), (205, 170, 30)
# Tracés en pixels d'un niveau (hauteur 815) : les lignes courent au ras des plinthes (y=479).
RDC_RED = [(992, 447), (1425, 447), (1425, 613), (1458, 613)]
RDC_BLUE = [(992, 469), (1401, 469), (1401, 624), (1458, 624)]
UP_RED = [(938, S + 212), (938, 447), (1425, 447), (1425, 613), (1458, 613)]
UP_BLUE = [(962, S + 212), (962, 469), (1401, 469), (1401, 624), (1458, 624)]
GAZ = [(540, 525), (850, 525), (850, 350), (882, 350)]       # liaisons frigorifiques (RDC)
LIQUIDE = [(882, 505), (866, 505), (866, 558), (540, 558)]

# Isolant du plancher chauffant (dessus) et repère en perspective du serpentin.
MAT = [(1447, 897), (1786, 893), (1802, 902), (1825, 902), (1877, 922), (1907, 935), (1932, 955),
       (1962, 952), (2048, 995), (2048, 1035), (1435, 1035), (1394, 945), (1405, 945), (1405, 920), (1447, 918)]
PLANE_W, PLANE_H = 1000, 400
PLANE = cv2.getPerspectiveTransform(
    np.float32([(0, 0), (PLANE_W, 0), (PLANE_W, PLANE_H), (0, PLANE_H)]),
    np.float32([(1462, 910), (1805, 910), (1990, 1022), (1462, 1022)]))


def to_image(points):
    return cv2.perspectiveTransform(np.float32(points)[None], PLANE)[0]


def rounded(points, radius=38, steps=6):
    points = [q for i, q in enumerate(points) if i == 0 or tuple(q) != tuple(points[i - 1])]
    out = [np.float32(points[0])]
    for prev, cur, nxt in zip(points, points[1:], points[2:]):
        cur = np.float32(cur)
        a, b = np.float32(prev) - cur, np.float32(nxt) - cur
        r = min(radius, np.linalg.norm(a) / 2, np.linalg.norm(b) / 2)
        p0, p1 = cur + a / np.linalg.norm(a) * r, cur + b / np.linalg.norm(b) * r
        for t in np.linspace(0, 1, steps):
            out.append((1 - t) ** 2 * p0 + 2 * (1 - t) * t * cur + t ** 2 * p1)
    out.append(np.float32(points[-1]))
    return out


def spiral(d=55, rings=2):
    """Un seul serpentin en escargot : départ et retour parallèles, reliés au centre."""
    p, red, blue = 2 * d, [(-20, 0)], [(-20, d)]
    for k in range(rings):
        for path, o, inset in ((red, 0, k * p), (blue, d, k * p)):
            lo = inset + o
            path += [(PLANE_W - lo, lo), (PLANE_W - lo, PLANE_H - lo), (lo, PLANE_H - lo)]
            path.append((lo, lo + p))
    red, blue = red[:-1], blue[:-1]
    red.append((blue[-1][0] - d, red[-1][1]))
    red.append((red[-1][0], blue[-1][1]))
    red.append(blue[-1])
    return to_image(rounded(red)), to_image(rounded(blue))


def single_coil(img):
    """Remplace les deux serpentins par un seul sur tout l'isolant."""
    mask = np.zeros(img.shape[:2], np.uint8)
    cv2.fillPoly(mask, [np.array(MAT, np.int32)], 255, cv2.LINE_AA)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    blue = (mask > 0) & (hsv[..., 0] > 95) & (hsv[..., 0] < 125) & (hsv[..., 1] > 80)
    rows = np.zeros((H, 3), np.float32)
    for y in range(890, 1040):
        pixels = img[y][blue[y]]
        rows[y] = np.median(pixels, axis=0) if len(pixels) else rows[y - 1]
    rows[890:1040] = cv2.GaussianBlur(rows[890:1040][:, None], (1, 31), 0)[:, 0]
    rng = np.random.default_rng(2)
    mat = rows[:, None, :] + cv2.GaussianBlur(rng.normal(0, 14, (H, W)).astype(np.float32), (0, 0), 1)[..., None]
    mat = np.clip(mat, 0, 255).astype(np.uint8)
    for u in range(-200, 1600, 70):
        line = to_image([(u, -60), (u, 460)]).astype(np.int32)
        cv2.line(mat, tuple(line[0]), tuple(line[1]), (105, 72, 45), 1, cv2.LINE_AA)
    for v in range(-35, 460, 70):
        line = to_image([(-200, v), (1600, v)]).astype(np.int32)
        cv2.line(mat, tuple(line[0]), tuple(line[1]), (105, 72, 45), 1, cv2.LINE_AA)
    a = (mask.astype(np.float32) / 255)[..., None]
    out = (img * (1 - a) + mat * a).astype(np.uint8)
    out[1022:1060, 1722:1756] = img[1022:1060, 1756:1790]            # ancienne boucle en façade
    light = float(img[blue].mean()) / 120                             # jour / nuit
    red, back = spiral()
    drawn = out.copy()
    pipe(drawn, red.astype(np.int32), tuple(min(255, c * light * 1.15) for c in RED), .7)
    pipe(drawn, back.astype(np.int32), tuple(min(255, c * light * 1.15) for c in BLUE), .7)
    out[mask > 0] = drawn[mask > 0]
    return out


def whiten(room):
    """Murs et plafond blancs, l'éclairage d'origine est conservé."""
    mask = np.zeros(room.shape[:2], np.uint8)
    walls = [(808, 139), (2048, 139), (2048, 820), (1973, 799), (872, 799), (816, 878), (808, 878)]
    cv2.fillPoly(mask, [np.array(walls, np.int32)], 255, cv2.LINE_AA)
    gray = cv2.cvtColor(room, cv2.COLOR_BGR2GRAY).astype(np.float32)
    white = np.clip(gray * 1.08 + 16, 0, 250)[..., None] * np.array([1.0, 1.0, .995], np.float32)
    a = (mask.astype(np.float32) / 255)[..., None]
    return (room * (1 - a) + white * a).astype(np.uint8)


def side_wall(room):
    """Mur latéral gauche lisse (teinte d'une ligne sans objet)."""
    mask = np.zeros(room.shape[:2], np.uint8)
    cv2.fillPoly(mask, [np.array([(808, 141), (872, 236), (872, 799), (816, 878), (808, 878)], np.int32)], 255, cv2.LINE_AA)
    profile = room[250:262, 808:873].astype(np.float32).mean(axis=0)
    fill = room.copy()
    fill[:, 808:873] = profile[None]
    a = (mask.astype(np.float32) / 255)[..., None]
    return (room * (1 - a) + fill * a).astype(np.uint8)


SKIRTING = [[(870, 776), (1973, 776), (1973, 799), (870, 799)],
            [(816, 857), (872, 777), (874, 799), (818, 882)],
            [(1973, 799), (1997, 818), (2048, 820), (2048, 853), (1997, 851), (1973, 828)]]


def skirting(room, colour):
    """Plinthes assorties au sol du niveau."""
    lum = float(cv2.cvtColor(room[780:796, 1200:1800], cv2.COLOR_BGR2GRAY).mean())
    wall = float(cv2.cvtColor(room[600:700, 1200:1800], cv2.COLOR_BGR2GRAY).mean())
    k = np.clip(wall / 200, .5, 1.05)
    out = room.copy()
    for poly in SKIRTING:
        pts = np.array(poly, np.int32)
        cv2.fillPoly(out, [pts], tuple(float(c * k) for c in colour), cv2.LINE_AA)
    cv2.line(out, (870, 777), (1973, 777), tuple(float(min(255, c * k * 1.35)) for c in colour), 2, cv2.LINE_AA)
    cv2.line(out, (870, 799), (1973, 799), tuple(float(c * k * .55) for c in colour), 1, cv2.LINE_AA)
    return out


def extend_left(out, img):
    """Ciel continu au-dessus, puis jardin d'origine remonté de CUT ; prolongé en miroir jusqu'à EXT."""
    height = S + 315 - CUT
    sky = img[0:315, 0:540].astype(np.float32)
    smooth = cv2.GaussianBlur(sky, (0, 0), 14)
    tone = cv2.GaussianBlur(cv2.resize(smooth, (EXT, height), interpolation=cv2.INTER_CUBIC), (0, 0), 30)
    detail = sky - cv2.GaussianBlur(sky, (0, 0), 3)
    rng = np.random.default_rng(9)
    layer = np.zeros_like(tone)
    for y in range(0, height, 250):
        for x in range(0, EXT, 300):
            h, w = min(250, height - y), min(300, EXT - x)
            oy, ox = int(rng.integers(0, 315 - 250)), int(rng.integers(0, 540 - 300))
            layer[y:y + h, x:x + w] = detail[oy:oy + h, ox:ox + w]
    big = tone + layer
    ramp = np.clip((np.arange(height) - (height - 200)) / 200, 0, 1)[:, None, None]
    low = np.concatenate([sky, sky[:, ::-1][:, :EXT - 540]], axis=1)
    low = cv2.copyMakeBorder(low, height - 315, 0, 0, 0, cv2.BORDER_REFLECT)
    out[:height, :EXT] = np.clip(big * (1 - ramp) + low * ramp, 0, 255).astype(np.uint8)
    out[height:height + 45, :EXT] = out[height - 45:height, :EXT][::-1]
    garden = img[315:1112]
    scene = np.concatenate([garden[:, :672], garden[:, 672 - (EXT - 672):672][:, ::-1]], axis=1).astype(np.float32)
    a = np.clip(np.arange(scene.shape[0]) / 45, 0, 1)[:, None, None]
    out[height:HH, :EXT] = np.clip(out[height:HH, :EXT] * (1 - a) + scene * a, 0, 255).astype(np.uint8)
    out[height:HH, :EXT][45:] = scene[45:].astype(np.uint8)


def smooth_ceiling(room):
    """Plafond uni, de la même teinte que les murs (les spots sont conservés)."""
    mask = np.zeros(room.shape[:2], np.uint8)
    cv2.fillPoly(mask, [np.array([(808, 140), (2048, 140), (2048, 236), (872, 236)], np.int32)], 255, cv2.LINE_AA)
    gray = cv2.cvtColor(room, cv2.COLOR_BGR2GRAY).astype(np.float32)
    ceil = float(np.median(gray[150:225, 1000:1800]))
    wall = float(np.median(gray[320:420, 1200:1800]))
    lamps = cv2.dilate(((gray > ceil + 35) & (mask > 0)).astype(np.uint8), np.ones((9, 9), np.uint8))
    a = mask.astype(np.float32) / 255 * (1 - cv2.GaussianBlur(lamps.astype(np.float32), (0, 0), 3))
    ramp = np.interp(np.arange(H), [140, 236], [wall * .96, wall * 1.0])[:, None]
    flat = np.broadcast_to((ramp)[..., None], (H, W, 1)) * np.array([1.0, 1.0, .995], np.float32)
    out = (room * (1 - a[..., None]) + np.clip(flat, 0, 255) * a[..., None]).astype(np.uint8)
    edge = tuple(wall * .86 for _ in range(3))
    cv2.line(out, (872, 236), (1973, 236), edge, 1, cv2.LINE_AA)
    cv2.line(out, (808, 140), (872, 236), edge, 1, cv2.LINE_AA)
    return out


def shrink(a):
    """Retire CUT lignes de mur : image d'origine -> pixels d'un niveau (815 lignes)."""
    short = cv2.resize(a[235:776], (W, 541 - CUT), interpolation=cv2.INTER_AREA)
    return np.concatenate([a[:235], short, a[776:1112]])


def scaled_module(a):
    """Module intérieur réduit, posé au sol du niveau."""
    part = a[283:844, 880:1062]
    return cv2.resize(part, (round(182 * K), round(561 * K)), interpolation=cv2.INTER_AREA)


def open_wall(out, back, dy):
    """Retire la colonne maçonnerie + isolant de gauche ; il ne reste qu'un voile fin."""
    mask = np.zeros(out.shape[:2], np.uint8)
    poly = np.array([(676, 112), (797, 112), (797, 598), (748, 716), (676, 716)], np.int32) + (0, dy)
    cv2.fillPoly(mask, [poly], 255, cv2.LINE_AA)
    a = (mask.astype(np.float32) / 255)[..., None]
    out[:] = (out * (1 - a) + back * a).astype(np.uint8)
    tone = float(out[dy + 300, 1500].mean())
    cv2.rectangle(out, (795, dy + 112), (808, dy + 598), (tone * .93,) * 3, -1)
    cv2.line(out, (795, dy + 112), (795, dy + 598), (tone * .55,) * 3, 2, cv2.LINE_AA)


def build_base(img):
    img = single_coil(img)
    room = smooth_ceiling(whiten(side_wall(clean_room(img))))
    upstairs = shrink(lay(skirting(room, (62, 98, 145)), chevrons(), 1.0, [(880, 799)] + FLOOR[1:-2]))
    ground = shrink(lay(skirting(room, (128, 130, 132)), tiles(), 1.04, [(880, 799)] + FLOOR[1:-2]))
    back = np.zeros((HH, W, 3), np.uint8)
    extend_left(back, img)
    out = back.copy()
    out[S + 115:, 690:] = ground[115:, 690:]
    out[:815, 690:] = upstairs[:, 690:]
    out[S + 112:S + 142, 690:] = out[S + 82:S + 112, 690:]           # dalle entre les deux niveaux
    open_wall(out, back, 0)
    open_wall(out, back, S)
    eave = np.zeros((H, W), np.uint8)
    cv2.fillPoly(eave, [np.array([(560, 76), (700, 70), (700, 138), (622, 140), (568, 112)])], 255, cv2.LINE_AA)
    a = (eave[0:262, 540:690].astype(np.float32) / 255)[..., None]
    out[0:262, 540:690] = (out[0:262, 540:690] * (1 - a) + img[0:262, 540:690] * a).astype(np.uint8)
    valve(img, 962, 492)
    unit = scaled_module(img)
    y0 = S + 547 - unit.shape[0]
    shadow = np.zeros(out.shape[:2], np.float32)
    shadow[y0 + 8:S + 556, 888:888 + unit.shape[1]] = .3
    out = (out * (1 - cv2.GaussianBlur(shadow, (0, 0), 7))[..., None]).astype(np.uint8)
    lower = out[S:]
    pipe(lower, GAZ[:2], PURPLE, 2.2)
    pipe(lower, LIQUIDE[2:], CYAN, 2.2)
    pipe(lower, GAZ[1:], PURPLE, 1.3)
    pipe(lower, LIQUIDE[:3], CYAN, 1.3)
    pipe(lower, RDC_BLUE, BLUE)
    pipe(lower, RDC_RED, RED)
    pipe(out, UP_BLUE, BLUE)
    pipe(out, UP_RED, RED)
    out[y0:y0 + unit.shape[0], 880:880 + unit.shape[1]] = unit
    return out


def glow_layer(routes, dy, channels):
    """Halo rouge (départ) et bleu (retour) qui suit la tuyauterie d'un niveau."""
    glow = np.zeros((HH, W, 3), np.uint8)
    for points, colour in routes:
        cv2.polylines(glow, [(np.float32(points) + (0, dy)).astype(np.int32)], False, colour, 5, cv2.LINE_AA)
    glow = cv2.add(glow, cv2.GaussianBlur(glow, (0, 0), 6))
    return glow if channels == 3 else np.dstack([glow, glow.max(axis=2)])


def build_layer(name, layers):
    channels = layers[name].shape[2]
    hot, cold = (40, 90, 255), (255, 160, 58)
    red, blue = spiral()
    red, blue = red - (0, CUT), blue - (0, CUT)
    if name == "calque_c1":                                          # RDC
        return glow_layer([(RDC_RED, hot), (RDC_BLUE, cold), (red, hot), (blue, cold)], S, channels)
    if name == "calque_c2":                                          # étage
        return glow_layer([(UP_RED, hot), (UP_BLUE, cold), (red, hot), (blue, cold)], 0, channels)
    if name == "calque_frigo":
        return glow_layer([(GAZ, (255, 100, 200)), (LIQUIDE, (255, 240, 60))], S, channels)
    out = np.zeros((HH, W, channels), np.uint8)
    if name in ("calque_module", "calque_ecs_resistance", "calque_ecs_serpentin"):
        unit = scaled_module(layers[name])
        out[S + 547 - unit.shape[0]:S + 547, 880:880 + unit.shape[1]] = unit
        return out
    part = shrink(layers[name])
    out[S + 115:, 690:] = part[115:, 690:]
    out[S + 315 - CUT:, :690] = layers[name][315:1112, :690]
    return out


def main():
    for name in SETS:
        (DST / name).mkdir(parents=True, exist_ok=True)
        read = lambda f: cv2.imread(str(SRC / name / f"{f}.webp"), cv2.IMREAD_UNCHANGED)
        save = lambda f, a, q: cv2.imwrite(str(DST / name / f"{f}.webp"), a, [cv2.IMWRITE_WEBP_QUALITY, q])
        save("base", build_base(read("base")[..., :3]), 84)
        layers = {p.stem: read(p.stem) for p in (SRC / name).glob("calque_*.webp")
                  if p.stem not in ("calque_c1_radiateur", "calque_ventilateur_double", "calque_frigo_sans_ecs")}
        if "calque_c2" in layers:
            layers["calque_c1"] = layers["calque_c2"]
        for layer in layers:
            save(layer, build_layer(layer, layers), 80)
        save("calque_c1_radiateur", np.zeros((4, 4, 4), np.uint8), 80)


if __name__ == "__main__":
    main()
