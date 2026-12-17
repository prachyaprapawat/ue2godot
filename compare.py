"""Picture comparison: Unreal base colour vs the Godot render of the exported .glb."""
import numpy as np
from PIL import Image

GREY = 128.0
BLOCK = 32          # px; small enough to notice a wrong tree trunk
BLOCK_MIN = 80      # px of the model a block needs before it counts
# pass = hard to tell apart; warn = usable, but look at it; fail = wrong
PASS = {'colour': 5.0, 'worst': 10.0, 'shape': 0.95}
WARN = {'colour': 10.0, 'worst': 25.0, 'shape': 0.90}


def load_unreal(mask_path, base_path):
    """-> (rgb on grey, coverage). Scene captures store coverage in alpha, usually inverted."""
    m = np.asarray(Image.open(mask_path).convert('RGBA'), np.float64)
    b = np.asarray(Image.open(base_path).convert('RGBA'), np.float64)
    a = m[..., 3] / 255.0
    corners = np.array([a[0, 0], a[0, -1], a[-1, 0], a[-1, -1]]).mean()
    if a.std() < 1e-3:
        a = ((m[..., :3].max(-1) > 1) | (b[..., :3].max(-1) > 1)).astype(np.float64)
    elif corners > 0.5:
        a = 1.0 - a
    return on_grey(b[..., :3], a), a > 0.5


def load_godot(path):
    g = np.asarray(Image.open(path).convert('RGBA'), np.float64)
    a = g[..., 3] / 255.0
    return on_grey(g[..., :3], (a > 0.5).astype(np.float64)), a > 0.5


def on_grey(rgb, a):
    return rgb * a[..., None] + GREY * (1.0 - a[..., None])


def to_lab(rgb255):
    c = rgb255 / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]])
    xyz = (c @ m.T) / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > (6 / 29) ** 3, np.cbrt(xyz), xyz / (3 * (6 / 29) ** 2) + 4 / 29)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def ciede2000(p, q):
    L1, a1, b1 = p[..., 0], p[..., 1], p[..., 2]
    L2, a2, b2 = q[..., 0], q[..., 1], q[..., 2]
    cm = (np.hypot(a1, b1) + np.hypot(a2, b2)) / 2
    g = 0.5 * (1 - np.sqrt(cm ** 7 / (cm ** 7 + 25.0 ** 7)))
    a1, a2 = (1 + g) * a1, (1 + g) * a2
    c1, c2 = np.hypot(a1, b1), np.hypot(a2, b2)
    h1, h2 = np.degrees(np.arctan2(b1, a1)) % 360, np.degrees(np.arctan2(b2, a2)) % 360
    dh = h2 - h1
    dh = np.where(c1 * c2 == 0, 0, np.where(dh > 180, dh - 360, np.where(dh < -180, dh + 360, dh)))
    dH = 2 * np.sqrt(c1 * c2) * np.sin(np.radians(dh / 2))
    lm, cm, hs = (L1 + L2) / 2, (c1 + c2) / 2, h1 + h2
    hm = np.where(c1 * c2 == 0, hs, np.where(np.abs(h1 - h2) <= 180, hs / 2, np.where(hs < 360, (hs + 360) / 2, (hs - 360) / 2)))
    t = (1 - 0.17 * np.cos(np.radians(hm - 30)) + 0.24 * np.cos(np.radians(2 * hm))
         + 0.32 * np.cos(np.radians(3 * hm + 6)) - 0.20 * np.cos(np.radians(4 * hm - 63)))
    rc = 2 * np.sqrt(cm ** 7 / (cm ** 7 + 25.0 ** 7))
    rt = -np.sin(np.radians(60 * np.exp(-(((hm - 275) / 25) ** 2)))) * rc
    sl = 1 + 0.015 * (lm - 50) ** 2 / np.sqrt(20 + (lm - 50) ** 2)
    sc, sh = 1 + 0.045 * cm, 1 + 0.015 * cm * t
    x, y, z = (L2 - L1) / sl, (c2 - c1) / sc, dH / sh
    return np.sqrt(np.maximum(x * x + y * y + z * z + rt * y * z, 0))


def grow(m):
    o = m.copy()
    o[1:] |= m[:-1]
    o[:-1] |= m[1:]
    o[:, 1:] |= m[:, :-1]
    o[:, :-1] |= m[:, 1:]
    return o


def blur2(x):
    p = np.pad(x, ((0, 1), (0, 1), (0, 0)), mode='edge')
    return (p[:-1, :-1] + p[1:, :-1] + p[:-1, 1:] + p[1:, 1:]) / 4.0


def compare_view(unreal, godot):
    """colour = mean colour difference, worst = worst small block, shape = silhouette match (1 = same).

    Edges may be off by one pixel, because two engines never rasterise the same way."""
    (u, mu), (g, mg) = unreal, godot
    union = mu | mg
    n = int(union.sum())
    if n < 20 or not mu.any():
        return None
    off = (mu & ~grow(mg)) | (mg & ~grow(mu))
    shape = 1.0 - float(off.sum()) / n
    both = mu & mg
    core = ~grow(grow(~both))
    if core.sum() < 50:
        core = both
    if not core.any():
        return {'colour': 100.0, 'worst': 100.0, 'shape': round(shape, 4)}
    de = ciede2000(to_lab(blur2(u)), to_lab(blur2(g)))
    worst = colour = float(de[core].mean())
    for y in range(0, de.shape[0], BLOCK):
        for x in range(0, de.shape[1], BLOCK):
            m = core[y:y + BLOCK, x:x + BLOCK]
            if m.sum() >= BLOCK_MIN:
                worst = max(worst, float(de[y:y + BLOCK, x:x + BLOCK][m].mean()))
    return {'colour': round(colour, 2), 'worst': round(worst, 2), 'shape': round(shape, 4)}


def verdict(views):
    """The worst view decides."""
    if not views:
        return 'unchecked', None
    s = {'colour': max(v['colour'] for v in views), 'worst': max(v['worst'] for v in views), 'shape': min(v['shape'] for v in views)}
    for name, bar in (('pass', PASS), ('warn', WARN)):
        if s['colour'] <= bar['colour'] and s['worst'] <= bar['worst'] and s['shape'] >= bar['shape']:
            return name, s
    return 'fail', s


def is_black(views):
    """True when Unreal itself shows a black model, so a match proves nothing."""
    return all(not mask.any() or rgb[mask].mean() < 6 for rgb, mask in views)


def sheet(unreal_views, godot_views, path, tile=192):
    """top row Unreal, bottom row Godot."""
    im = Image.new('RGB', (tile * len(unreal_views), tile * 2))
    for row, views in enumerate((unreal_views, godot_views)):
        for i, (rgb, _) in enumerate(views):
            im.paste(Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).resize((tile, tile), Image.LANCZOS), (i * tile, row * tile))
    im.save(path, quality=88)
