"""Szene im Hero der Startseite: Deutschland als Punktfeld, darüber ein frei erfundenes Netz.

Die Punkte kommen aus den Umrissen von Natural Earth (``assets/geo/europe.json``). Startorte, Ziele und Linien
würfelt der Browser je Durchlauf neu; sie haben keinen Bezug zu den Sendungen.
"""

from __future__ import annotations

import functools
import json
import math
from typing import Any

from tk.ui.theme import GEO_DIR, TOKENS, mode

CENTER = (10.3, 51.2)
KM_PER_DEGREE = 111.0
STEP = 18
"""Abstand der Punkte in km."""

EXTENT = (-900, 900, -720, 900)
"""Ausschnitt in km um die Mitte: West, Ost, Süd, Nord."""

Ring = list[tuple[float, float]]


def project(lon: float, lat: float) -> tuple[int, int]:
    """Lage eines Orts in km um die Mitte des Punktfelds."""
    kx = KM_PER_DEGREE * math.cos(math.radians(CENTER[1]))
    return round((lon - CENTER[0]) * kx), round((lat - CENTER[1]) * KM_PER_DEGREE)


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
    colours: dict[str, Any] = {
        "dot": TOKENS["text-soft"],
        "trip": TOKENS["act"],
        "tour": TOKENS["act"],
        "rail": TOKENS["info"],
        "hub": TOKENS["act"],
    }
    white = TOKENS["ground"] if mode() == "light" else TOKENS["text"]
    colours["story"] = {
        "dot": TOKENS["stage-soft"], "tour": white, "hub": white, "rail": TOKENS["stage-rail"], "fill": TOKENS["stage"],
        "cab": TOKENS["stage-rail"], "wagon": white if mode() == "light" else TOKENS["plan-2"],
    }  # fmt: skip
    light = mode() == "light"
    colours["fleet"] = {
        "cab": TOKENS["act" if light else "info"], "box": white, "glass": TOKENS["text" if light else "ground"],
        "edge": TOKENS["text" if light else "ground"], "loco": TOKENS["info"],
        "cargo": [TOKENS[n] for n in (("mat", "plan-1", "act") if light else ("text", "plan-2", "info"))],
    }  # fmt: skip
    data = json.dumps({"colours": colours, **dots()}, separators=(",", ":"))
    return (
        '<canvas class="lp-scene" role="img" aria-label="Animation: Über einem Punktfeld von Deutschland werden '
        f"einzelne Fahrten zu Touren und Bahnstrecken gebündelt\" data-scene='{data}'></canvas>"
    )


SCRIPT = """<script>
// Hero scene: a tilted field of dots. Each loop draws a new made-up network: single trips rise as arcs from three
// depots, then fold into tours (solid) and rail legs (dashed) with small lorries, vans and trains on them; the kind of
// network, its depots, stops and fleet change with every loop. Scrolling lifts the camera, the pointer sways it.
(() => {
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const FOLD = 4.4;
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), ease = (v) => 1 - Math.pow(1 - clamp(v), 3);
  const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  const pairs = (flat) => { const out = []; for (let i = 0; i < flat.length; i += 2) out.push([flat[i], flat[i + 1]]); return out; };
  const arc = (a, b, lift) => { const h = dist(a, b) * lift, out = [];
    for (let i = 0; i <= 26; i++) { const t = i / 26; out.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 4 * h * t * (1 - t)]); } return out; };

  const pick = (list) => list[Math.floor(Math.random() * list.length)], shuffle = (list) => list.map((v) => [Math.random(), v]).sort((a, b) => a[0] - b[0]).map((v) => v[1]);

  // A path with its running length, so that a vehicle keeps its speed and every part of it follows the line.
  function track(pts) { const sum = [0]; for (let i = 1; i < pts.length; i++) sum.push(sum[i - 1] + dist(pts[i - 1], pts[i])); return {pts, sum, len: sum[sum.length - 1]}; }
  function place(t, s) { let a = 0, b = t.sum.length - 1;
    while (b - a > 1) { const m = (a + b) >> 1; if (t.sum[m] <= s) a = m; else b = m; }
    const f = (s - t.sum[a]) / (t.sum[b] - t.sum[a] || 1); return [0, 1, 2].map((n) => t.pts[a][n] + (t.pts[b][n] - t.pts[a][n]) * f); }

  // Vehicles from front to back: length, width, height, gap to the part before, colour and windows.
  const FLEET = {
    semi: () => [{l: 9, w: 11, h: 12, c: 'cab', glass: 1}, {l: 31, w: 11.5, h: 15, gap: 1.6, c: 'box'}],
    lorry: () => [{l: 8, w: 10.5, h: 11, c: 'cab', glass: 1}, {l: 19, w: 11, h: 14, gap: 0.6, c: 'box'}],
    van: () => [{l: 4.5, w: 8.6, h: 5.5, c: 'cab'}, {l: 14, w: 8.8, h: 10.5, gap: -0.2, c: 'cab', glass: 1}],
    train: () => [{l: 25, w: 10, h: 12.5, c: 'loco', glass: 1}, ...Array.from({length: 2 + Math.floor(Math.random() * 2)}, () => ({l: 22, w: 10, h: 10.5, gap: 2.6, cargo: Math.floor(Math.random() * 3)}))],
  };
  const extent = (parts) => parts.reduce((n, p) => n + p.l + (p.gap || 0), 0);

  // Kinds of networks, each with two or three routes and one vehicle per route. Each returns its depots, stops, the single trips of the opening and the routes they fold into.
  const PLOTS = {
    // Two depots, each with one round tour.
    rounds: (k) => { const [a, b] = k.hubs(2, 300), own = k.split([a, b], 10); return {hubs: [a, b], routes: [k.round(a, own[0]), k.round(b, own[1], 0.6)]}; },
    // One depot in the middle with three short loops.
    petals: (k) => { const h = k.spot(0, (p) => Math.hypot(p[0], p[1]) < 120), near = k.around(k.stops(9, h, 90), h);
      return {hubs: [h], routes: [0, 1, 2].map((i) => k.round(h, near.slice(i * 3, i * 3 + 3), i * 0.7))}; },
    // One vehicle covers the distance, a second one hands out the load at the other end.
    relay: (k) => { const h = k.spot(0, () => true), t = k.spot(0, (p) => dist(p, h) > 430), leg = k.leg(h, t);
      return {hubs: [h], ends: [t], routes: [leg, k.round(h, k.stops(4, h, 70, 240), 0.8), k.round(t, k.stops(4, t, 60, 210), leg.last - 0.6)]}; },
    // Two long one-way runs from stop to stop.
    lines: (k) => { const [a, b] = k.hubs(2, 380), own = k.split([a, b], 9); return {hubs: [a, b], routes: [k.way([a, ...k.chain(a, own[0])]), k.way([b, ...k.chain(b, own[1])], 0.9)]}; },
    // Traffic between depots: the longest leg direct, the others with stops on the way.
    link: (k) => { const [a, b, c] = k.hubs(3, 260), [p, q, r] = [[a, b, c], [b, c, a], [c, a, b]].sort((x, y) => dist(y[0], y[1]) - dist(x[0], x[1]))[0];
      return {hubs: [a, b, c], routes: [k.leg(p, q), k.way([q, ...k.between(q, r, 3), r], 0.6), k.way([r, ...k.between(r, p, 3), p], 1.2)]}; },
  };
  let deck = [];
  function network(land) {
    for (let n = 0; n < 30; n++) { if (!deck.length) deck = shuffle(Object.keys(PLOTS)); const net = build(land, PLOTS[deck[deck.length - 1]]); if (net) { deck.pop(); return net; } }
    return build(land, PLOTS.petals) || network(land);
  }
  function build(land, plot) {
    const taken = [], bends = Math.random() < 0.6, stops = [], kinds = shuffle(Object.keys(FLEET));
    const spot = (gap, ok) => { for (let n = 0; n < 500; n++) { const p = pick(land); if (ok(p) && taken.every((q) => dist(p, q) > gap)) { taken.push(p); return p; } } throw new RangeError('no room'); };
    const around = (list, h) => { const at = (p) => Math.atan2(p[1] - h[1], p[0] - h[0]), own = [...list].sort((a, b) => at(a) - at(b));
      // Angular order that starts after the widest gap: a tour never crosses itself.
      const gap = (i) => (at(own[i]) - at(own[(i || own.length) - 1]) + 2 * Math.PI) % (2 * Math.PI) || 2 * Math.PI;
      own.push(...own.splice(0, own.reduce((m, _, i) => (gap(i) > gap(m) ? i : m), 0))); return own; };
    // Either low arcs from stop to stop or one bending road through all of them; tracks always bend.
    const road = (list, rail) => { if (!bends && !rail) return list.slice(1).flatMap((p, i) => arc(list[i], p, 0.08));
      const out = [], q = (i) => list[clamp(i, 0, list.length - 1)];
      for (let i = 0; i < list.length - 1; i++) { const [a, b, c, d] = [q(i - 1), q(i), q(i + 1), q(i + 2)];
        for (let n = 0; n < 24; n++) { const t = n / 24; out.push([0, 1].map((x) => b[x] + 0.5 * t * ((c[x] - a[x]) * 0.7 + t * (3 * (c[x] - b[x]) * 2 - (c[x] - a[x]) * 1.4 - (d[x] - b[x]) * 0.7 + t * ((c[x] - a[x]) * 0.7 + (d[x] - b[x]) * 0.7 - 4 * (c[x] - b[x]))))).concat(0)); } }
      return [...out, [...list[list.length - 1], 0]]; };
    const route = (path, wait = 0) => { const kind = kinds.pop(), pts = path(kind === 'train'); const t = track(pts), parts = FLEET[kind](), from = 1.5 + wait, v = kind === 'train' ? Math.max(115, t.len / 7) : Math.max(kind === 'van' ? 105 : 85, t.len / 8.5); return {t, pts, kind, parts, wait, from, v, last: from + t.len / v}; };
    const keep = (list) => { stops.push(...list); return list; };
    const k = {
      spot, around, hubs: (n, gap) => Array.from({length: n}, () => spot(gap, () => true)),
      stops: (n, h, gap, reach = 900) => keep(Array.from({length: n}, () => spot(gap * 0.75, (p) => dist(p, h) < reach && dist(p, h) > gap))),
      split: (hubs, n) => { const all = keep(Array.from({length: n}, () => spot(80, () => true))), near = (p) => hubs.reduce((m, h, i) => (dist(h, p) < dist(hubs[m], p) ? i : m), 0);
        const own = hubs.map((_, i) => all.filter((p) => near(p) === i)); if (own.some((l) => l.length < 3)) throw new RangeError('uneven'); return own; },
      chain: (h, list) => { const rest = [...list], out = []; let at = h; while (rest.length) { rest.sort((a, b) => dist(at, a) - dist(at, b)); at = rest.shift(); out.push(at); } return out; },
      between: (a, b, n) => { const d = dist(a, b), along = (p) => ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / d, off = (p) => Math.abs((p[0] - a[0]) * (b[1] - a[1]) - (p[1] - a[1]) * (b[0] - a[0])) / d;
        return keep(Array.from({length: n}, () => spot(50, (p) => along(p) > 50 && along(p) < d - 50 && off(p) < 100)).sort((x, y) => along(x) - along(y))); },
      round: (h, list, wait) => { const own = around(list, h); if (Math.random() < 0.5) own.reverse(); return route((rail) => road([h, ...own, h], rail), wait); },
      way: (list, wait) => route((rail) => road(list, rail), wait), leg: (a, b) => route(() => arc(a, b, 0.12)),
    };
    try {
      const net = plot(k), ends = net.ends || [], home = (p) => net.hubs.reduce((m, h) => (dist(h, p) < dist(m, p) ? h : m));
      const trips = [...stops.map((p) => arc(home(p), p, 0.42)), ...ends.map((p) => arc(home(p), p, 0.36))];
      return {hubs: net.hubs, stops, ends, trips, routes: net.routes, until: FOLD + Math.max(...net.routes.map((r) => r.last + extent(r.parts) * 1.2 / r.v)) + 1.4};
    } catch (e) { if (e instanceof RangeError) return null; throw e; }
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
      const show = rise * (1 - up * 0.85), end = still ? 1 : clamp((net.until - time) / 0.8) * clamp(time / 0.4);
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
      // One body of a vehicle: a box between two points of its path, shaded by side; far sides are left out.
      const box = (t, s, p, size, colour, alpha) => { const L = p.l * size, a = place(t, s), b = place(t, s - L), d = dist(a, b) || 1, ux = (a[0] - b[0]) / d, uy = (a[1] - b[1]) / d;
        const W2 = p.w * size / 2, m = [0, 1, 2].map((n) => (a[n] + b[n]) / 2), slope = (a[2] - b[2]) / 2;
        const at = (f, r, z) => to([m[0] + ux * f * L / 2 - uy * r * W2, m[1] + uy * f * L / 2 + ux * r * W2, m[2] + slope * f + z * size]);
        const face = (q, fill, shade, edge) => { g.beginPath(); q.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.closePath(); g.globalAlpha = alpha; g.fillStyle = fill; g.fill();
          if (shade) { g.globalAlpha = alpha * shade; g.fillStyle = '#000'; g.fill(); } if (edge) { g.globalAlpha = alpha * 0.75; g.strokeStyle = c.fleet.edge; g.lineWidth = 0.8; g.stroke(); } };
        const seen = (q) => { let n = 0; q.forEach((e, i) => { const o = q[(i + 1) % q.length]; n += e[0] * o[1] - o[0] * e[1]; }); return n < 0; };
        const low = 2.4, top = p.h, side = (f0, r0, f1, r1, z0, z1) => [at(f0, r0, z0), at(f1, r1, z0), at(f1, r1, z1), at(f0, r0, z1)];
        const wheels = (r) => (p.l < 6 ? [0] : p.l < 12 ? [0.1] : [-0.62, 0.62]).forEach((f) => { const [x, y, k] = at(f, r, 1.6); g.globalAlpha = alpha; g.fillStyle = c.fleet.edge; g.beginPath(); g.arc(x, y, 2 * size * k, 0, 7); g.fill(); });
        const sides = [[1, 1, -1, 1, 0.22], [-1, -1, 1, -1, 0.22], [1, -1, 1, 1, 0.1], [-1, 1, -1, -1, 0.32]];
        sides.forEach(([f0, r0, f1, r1, dark], i) => { const q = side(f0, r0, f1, r1, low, top); if (!seen(q)) return; if (i < 2) wheels(r0); face(q, colour, dark, true);
          if (p.glass && i === 2) face(side(1, -0.82, 1, 0.82, top * 0.52, top * 0.9), c.fleet.glass, 0);
          if (p.glass && i < 2) face(side(0.9, r0, p.l > 10 ? 0.55 : 0.1, r0, top * 0.55, top * 0.88), c.fleet.glass, 0); });
        face([at(1, 1, top), at(1, -1, top), at(-1, -1, top), at(-1, 1, top)], colour, 0, true); };
      // Each vehicle drives its route once: it comes out of the depot, part by part, and goes at the end.
      const drive = (r) => { const run = time - FOLD - r.from; if (run <= 0) return; const size = wide ? 1.1 : 1.4, s = run * r.v, bodies = []; let back = 0;
        for (const p of r.parts) { back += (p.gap || 0) * size; const mid = s - back - p.l * size / 2, there = clamp(mid / 14) * clamp((r.t.len - mid) / 14);
          if (there > 0) bodies.push([place(r.t, mid), s - back, p, there]); back += p.l * size; }
        const depth = ([x, y]) => x * sinY + y * cosY; bodies.sort((a, b) => depth(b[0]) - depth(a[0]));
        bodies.forEach(([, at, p, there]) => box(r.t, at, p, size, p.cargo === undefined ? c.fleet[p.c] : c.fleet.cargo[p.cargo], show * end * there)); };
      const w = wide ? 1 : 0.8, fold = clamp((time - FOLD) / 0.9);
      net.trips.forEach((p, i) => { const t0 = 0.5 + i * 0.09; line(p, ease((time - t0) / 1.1), c.trip, 1.4 * w, 0.75 * (1 - fold));
        if (!still && fold < 1 && time > t0) rider(p, ((time - t0) % 1.9) / 1.9, c.trip, 2.2 * w, 1 - fold); });
      net.routes.forEach((r) => { const rail = r.kind === 'train'; line(r.pts, still ? 1 : ease((time - FOLD - 0.3 - r.wait) / 2), rail ? c.rail : c.tour, 2.2 * w, 1, rail && [9 * w, 7 * w]); });
      g.fillStyle = c.hub;
      [...net.stops, ...net.ends].forEach((p) => { const [x, y] = to(p); g.globalAlpha = show * end; g.beginPath(); g.arc(x, y, 2.6 * w, 0, 7); g.fill(); });
      net.hubs.forEach((p) => { const [x, y] = to(p), pulse = ((time + 0.6) % 2.4) / 2.4; g.fillStyle = c.hub; g.globalAlpha = show * end; g.beginPath(); g.arc(x, y, 6 * w, 0, 7); g.fill();
        if (!still) { g.globalAlpha = 0.5 * (1 - pulse) * show * end; g.strokeStyle = c.hub; g.lineWidth = 1.2; g.beginPath(); g.ellipse(x, y, 8 + 34 * pulse, (8 + 34 * pulse) * Math.max(cosP, 0.3), 0, 0, 7); g.stroke(); } });
      net.routes.forEach(drive);
      g.globalAlpha = 1;
    }
    function tick(now) { frame = 0; const dt = Math.min((now - (last || now)) / 1000, 0.05); last = now;
      if (!paused) { age += dt; time += dt; px += (mx - px) * 0.04; py += (my - py) * 0.04; }
      if (time > net.until) { time = 0; net = network(land); }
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
