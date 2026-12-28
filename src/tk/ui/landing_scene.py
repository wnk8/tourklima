"""Szene im Hero der Startseite: Deutschland als Punktfeld, darüber ein frei erfundenes Netz.

Die Punkte kommen aus den Umrissen von Natural Earth (``assets/geo/europe.json``). Startorte, Ziele und Linien
würfelt der Browser je Durchlauf neu; sie haben keinen Bezug zu den Sendungen.
"""

from __future__ import annotations

import functools
import json
import math

from tk.ui.theme import GEO_DIR, TOKENS

CENTER = (10.3, 51.2)
KM_PER_DEGREE = 111.0
STEP = 18
"""Abstand der Punkte in km."""

EXTENT = (-900, 900, -720, 900)
"""Ausschnitt in km um die Mitte: West, Ost, Süd, Nord."""

Ring = list[tuple[float, float]]


def _rings() -> list[tuple[bool, Ring]]:
    """Außenringe aller Länder in km um die Mitte; das Kennzeichen steht für Deutschland."""
    kx = KM_PER_DEGREE * math.cos(math.radians(CENTER[1]))
    data = json.loads((GEO_DIR / "europe.json").read_text(encoding="utf-8"))
    out: list[tuple[bool, Ring]] = []
    for feature in data["features"]:
        geometry = feature["geometry"]
        polygons = (
            geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
        )
        for polygon in polygons:
            ring = [((x - CENTER[0]) * kx, (y - CENTER[1]) * KM_PER_DEGREE) for x, y, *_ in polygon[0]]
            out.append((feature["properties"].get("iso") == "DE", ring))
    return out


def _crossings(ring: Ring, y: float) -> list[float]:
    """Schnittpunkte des Rings mit der Waagerechten ``y``, sortiert."""
    return sorted(
        x1 + (y - y1) / (y2 - y1) * (x2 - x1)
        for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1], strict=True)
        if (y1 > y) != (y2 > y)
    )


@functools.lru_cache(maxsize=1)
def dots() -> dict[str, list[int]]:
    """Punktraster über Land, Zeilen versetzt: ``de`` für Deutschland, ``eu`` für die Nachbarn (x, y im Wechsel)."""
    west, east, south, north = EXTENT
    rings = _rings()
    found: dict[str, list[int]] = {"de": [], "eu": []}
    for row, y in enumerate(range(south, north, STEP)):
        inside: dict[int, bool] = {}
        for german, ring in rings:
            cuts = _crossings(ring, y + 0.5)
            for left, right in zip(cuts[::2], cuts[1::2], strict=True):
                for x in range(west + (row % 2) * STEP // 2, east, STEP):
                    if left <= x <= right:
                        inside[x] = inside.get(x, False) or german
        for x, german in inside.items():
            found["de" if german else "eu"] += [x, y]
    return found


def markup() -> str:
    """Zeichenfläche mit Daten und Farben; ``SCRIPT`` zeichnet hinein."""
    colours = {
        "dot": TOKENS["text-soft"],
        "trip": TOKENS["text"],
        "tour": TOKENS["text"],
        "rail": TOKENS["info"],
        "hub": TOKENS["text"],
    }
    data = json.dumps({"colours": colours, **dots()}, separators=(",", ":"))
    return (
        '<canvas class="lp-scene" role="img" aria-label="Animation: Über einem Punktfeld von Deutschland werden '
        f"einzelne Fahrten zu Touren und Bahnstrecken gebündelt\" data-scene='{data}'></canvas>"
    )


SCRIPT = """<script>
// Hero scene: a tilted field of dots. Each loop draws a new made-up network: single trips rise as arcs from three
// depots, then fold into tours (solid) and rail legs (dashed). Scrolling lifts the camera, the pointer sways it.
(() => {
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const LOOP = 13, FOLD = 4.4;
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), ease = (v) => 1 - Math.pow(1 - clamp(v), 3);
  const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  const pairs = (flat) => { const out = []; for (let i = 0; i < flat.length; i += 2) out.push([flat[i], flat[i + 1]]); return out; };
  const arc = (a, b, lift) => { const h = dist(a, b) * lift, out = [];
    for (let i = 0; i <= 26; i++) { const t = i / 26; out.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 4 * h * t * (1 - t)]); } return out; };

  function network(land) {
    const taken = [], place = (gap, ok) => { for (let n = 0; n < 400; n++) { const p = land[Math.floor(Math.random() * land.length)];
      if (ok(p) && taken.every((q) => dist(p, q) > gap)) { taken.push(p); return p; } } return null; };
    const hubs = [0, 1, 2].map(() => place(250, () => true)).filter(Boolean);
    const home = (p) => hubs.reduce((b, h) => (dist(h, p) < dist(b, p) ? h : b));
    const stops = Array.from({length: 17}, () => place(62, () => true)).filter(Boolean);
    const far = hubs.map((h) => place(60, (p) => dist(p, h) > 380)).filter(Boolean);
    const trips = [...stops.map((p) => arc(home(p), p, 0.42)), ...far.map((p, i) => arc(hubs[i], p, 0.36))];
    // Stops in angular order, starting after the widest gap: a tour never crosses itself.
    const tours = hubs.map((h) => { const at = (p) => Math.atan2(p[1] - h[1], p[0] - h[0]);
      const own = stops.filter((p) => home(p) === h).sort((a, b) => at(a) - at(b)); if (!own.length) return null;
      const gap = (i) => (at(own[i]) - at(own[(i || own.length) - 1]) + 2 * Math.PI) % (2 * Math.PI) || 2 * Math.PI;
      own.push(...own.splice(0, own.reduce((b, _, i) => (gap(i) > gap(b) ? i : b), 0)));
      return [h, ...own].flatMap((p, i, all) => arc(p, all[i + 1] || h, 0.08)); }).filter(Boolean);
    return {hubs, stops, far, trips, tours, rails: far.map((p, i) => arc(hubs[i], p, 0.12))};
  }

  function run(canvas) {
    const {colours: c, de, eu} = JSON.parse(canvas.dataset.scene), g = canvas.getContext('2d'), button = document.querySelector('.lp-pause');
    const land = pairs(de), around = pairs(eu);
    let W = 0, H = 0, time = still ? 10 : 0, age = still ? 9 : 0, last = 0, net = network(land), seen = true, paused = false, frame = 0;
    let mx = 0, my = 0, px = 0, py = 0;
    const size = () => { const r = canvas.getBoundingClientRect(), d = Math.min(devicePixelRatio || 1, 2); W = r.width; H = r.height;
      canvas.width = W * d; canvas.height = H * d; g.setTransform(d, 0, 0, d, 0, 0); };

    function draw() {
      const wide = W > 1000, up = clamp(scrollY / Math.max(H, 1)), rise = ease(age / 2.6);
      const yaw = -0.16 + Math.sin(age / 9) * 0.07 + px * 0.08, pitch = 1.32 - 0.42 * rise - up * 0.45 + py * 0.05;
      const near = (wide ? Math.min(H * 0.8 / 560, W * 0.5 / 640) : Math.min(W * 1.02 / 640, H * 0.5 / 560)) * (0.8 + 0.2 * rise + up * 0.3);
      const cx = W * (wide ? 0.735 : 0.5), cy = H * (wide ? 0.53 : 0.74), cam = 1650;
      const cosY = Math.cos(yaw), sinY = Math.sin(yaw), cosP = Math.cos(pitch), sinP = Math.sin(pitch);
      const to = ([x, y, z = 0]) => { const u = x * cosY - y * sinY, v = x * sinY + y * cosY, k = cam / (cam + v * sinP - z * cosP) * near;
        return [cx + u * k, cy - (v * cosP + z * sinP) * k, k]; };
      // Beside the headline the field gives way to the text.
      const side = (x) => (wide ? clamp((x - W * 0.36) / (W * 0.16)) : 1);
      g.clearRect(0, 0, W, H);
      const show = rise * (1 - up * 0.85), end = still ? 1 : clamp((LOOP - time) / 0.8) * clamp(time / 0.4);
      g.fillStyle = c.dot;
      for (const p of around) { const [x, y, k] = to(p); if (x < 0 || x > W || y < 0 || y > H) continue;
        const a = 0.34 * side(x) * clamp(1.5 - Math.hypot(p[0], p[1]) / 640) * show; if (a < 0.02) continue;
        g.globalAlpha = a; const r = 1.6 * k; g.fillRect(x - r / 2, y - r / 2, r, r); }
      // A slow swell runs outwards from the middle.
      for (const p of land) { const [x, y, k] = to(p); g.globalAlpha = (0.62 + 0.3 * Math.sin(Math.hypot(p[0], p[1]) / 85 - age * 1.1)) * show;
        const r = 2.1 * k; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); }
      g.lineCap = g.lineJoin = 'round';
      const line = (pts, part, colour, width, alpha, dash) => { if (part <= 0 || alpha <= 0) return;
        const n = Math.max(1, Math.floor((pts.length - 1) * part)); g.globalAlpha = alpha * show * end; g.strokeStyle = colour; g.lineWidth = width; g.setLineDash(dash || []);
        g.beginPath(); for (let i = 0; i <= n; i++) { const [x, y] = to(pts[i]); if (i) g.lineTo(x, y); else g.moveTo(x, y); } g.stroke(); g.setLineDash([]); };
      const rider = (pts, at, colour, r, alpha) => { const f = clamp(at) * (pts.length - 1), i = Math.min(Math.floor(f), pts.length - 2), t = f - i;
        const [x, y] = to([0, 1, 2].map((n) => pts[i][n] + (pts[i + 1][n] - pts[i][n]) * t)); g.fillStyle = colour;
        g.globalAlpha = 0.22 * alpha * show * end; g.beginPath(); g.arc(x, y, r * 3, 0, 7); g.fill();
        g.globalAlpha = alpha * show * end; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); };
      const w = wide ? 1 : 0.8, fold = clamp((time - FOLD) / 0.9);
      net.trips.forEach((p, i) => { const t0 = 0.5 + i * 0.09; line(p, ease((time - t0) / 1.1), c.trip, 1.4 * w, 0.75 - 0.68 * fold);
        if (!still && fold < 1 && time > t0) rider(p, ((time - t0) % 1.9) / 1.9, c.trip, 2.2 * w, 1 - fold); });
      net.tours.forEach((p, i) => { const t0 = FOLD + 0.4 + i * 0.3; line(p, ease((time - t0) / 2), c.tour, 3.2 * w, 1);
        if (!still && time > t0 + 1.6) rider(p, ((time - t0 - 1.6) % 4.2) / 4.2, c.tour, 3.6 * w, 1); });
      net.rails.forEach((p, i) => { const t0 = FOLD + 1 + i * 0.3; line(p, ease((time - t0) / 1.4), c.rail, 2.8 * w, 1, [9 * w, 7 * w]);
        if (!still && time > t0 + 1.2) rider(p, ((time - t0 - 1.2) % 2.8) / 2.8, c.rail, 3.4 * w, 1); });
      g.fillStyle = c.hub;
      [...net.stops, ...net.far].forEach((p) => { const [x, y] = to(p); g.globalAlpha = show * end; g.beginPath(); g.arc(x, y, 2.6 * w, 0, 7); g.fill(); });
      net.hubs.forEach((p) => { const [x, y] = to(p), pulse = ((time + 0.6) % 2.4) / 2.4; g.fillStyle = c.hub; g.globalAlpha = show * end; g.beginPath(); g.arc(x, y, 6 * w, 0, 7); g.fill();
        if (!still) { g.globalAlpha = 0.5 * (1 - pulse) * show * end; g.strokeStyle = c.hub; g.lineWidth = 1.2; g.beginPath(); g.ellipse(x, y, 8 + 34 * pulse, (8 + 34 * pulse) * Math.max(cosP, 0.3), 0, 0, 7); g.stroke(); } });
      g.globalAlpha = 1;
    }
    function tick(now) { frame = 0; const dt = Math.min((now - (last || now)) / 1000, 0.05); last = now;
      if (!paused) { age += dt; time += dt; px += (mx - px) * 0.04; py += (my - py) * 0.04; }
      if (time > LOOP) { time = 0; net = network(land); }
      draw(); go(); }
    const go = () => { if (!still && seen && !paused && !frame) frame = requestAnimationFrame(tick); };
    size(); draw(); go();
    new ResizeObserver(() => { size(); draw(); }).observe(canvas);
    new IntersectionObserver(([it]) => { seen = it.isIntersecting; last = 0; go(); }).observe(canvas);
    addEventListener('pointermove', (e) => { mx = e.clientX / innerWidth - 0.5; my = e.clientY / innerHeight - 0.5; }, {passive: true});
    addEventListener('scroll', () => { if (paused && seen) draw(); }, {passive: true});
    button?.addEventListener('click', () => { paused = !paused; last = 0; button.classList.toggle('is-paused', paused);
      button.setAttribute('aria-label', paused ? 'Animation abspielen' : 'Animation anhalten'); go(); });
  }

  // The statement lights up word by word while it moves through the window.
  function words(h) {
    const all = [...h.querySelectorAll('span')], update = () => { const top = h.getBoundingClientRect().top / innerHeight;
      const lit = still ? all.length : Math.round(clamp((0.86 - top) / 0.5) * all.length); all.forEach((w, i) => w.classList.toggle('is-lit', i < lit)); };
    addEventListener('scroll', update, {passive: true}); addEventListener('resize', update); update();
  }
  const start = () => { const canvas = document.querySelector('.lp-scene'), h = document.querySelector('.lp-say'); if (!canvas || !h) return setTimeout(start, 50); run(canvas); words(h); };
  start();
})();
</script>"""
