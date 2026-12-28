// Map element: MapLibre GL JS (bundled in assets/maplibre) with vector tiles from OpenFreeMap.
// Python (map_canvas.py) owns the data and sends complete scenes; this file draws them and reports clicks.
// Land and borders come from a bundled outline, so the map stays usable without a network.

const TILES = "https://tiles.openfreemap.org/planet";
const TILE_TIMEOUT_MS = 8000;
const FONT = ["Montserrat"]; // The style has no glyph URL: MapLibre then draws labels with the page's own font.
const EMPTY = { type: "FeatureCollection", features: [] };
// Labels grow with the window like the type scale of the page (0.88 on phones, 1 up to 1600 px, 1.2 from 1920 px).
const TYPE = window.innerWidth < 700 ? 0.88 : Math.min(1.2, Math.max(1, window.innerWidth / 1600));
const SOLID = 0, DASHED = 1, DOTTED = 2;

const TEXT = {
  "NavigationControl.ZoomIn": "Vergrößern",
  "NavigationControl.ZoomOut": "Verkleinern",
  "FullscreenControl.Enter": "Vollbild",
  "FullscreenControl.Exit": "Vollbild verlassen",
  "AttributionControl.ToggleAttribution": "Quellen",
  "Map.Title": "Karte",
  "Popup.Close": "Schließen",
  "CooperativeGesturesHandler.WindowsHelpText": "Strg und Scrollen vergrößert die Karte",
  "CooperativeGesturesHandler.MacHelpText": "⌘ und Scrollen vergrößert die Karte",
  "CooperativeGesturesHandler.MobileHelpText": "Karte mit zwei Fingern bewegen",
};

function loadCss(href) {
  if ([...document.styleSheets].some((s) => s.href && s.href.endsWith(href))) return;
  if (document.querySelector(`link[data-tk-map]`)) return;
  const link = document.createElement("link");
  Object.assign(link, { rel: "stylesheet", href });
  link.dataset.tkMap = "1";
  document.head.appendChild(link);
}

const zoomed = (...stops) => ["interpolate", ["linear"], ["zoom"], ...stops];

function baseStyle(outlineUrl, c) {
  const name = ["coalesce", ["get", "name:de"], ["get", "name:latin"], ["get", "name"]];
  const place = (id, filter, minzoom, size, color, maxzoom = 24) => ({
    id, type: "symbol", source: "tiles", "source-layer": "place", minzoom, maxzoom, filter,
    layout: { "text-field": name, "text-font": FONT, "text-size": size, "text-max-width": 8, "text-padding": 6,
      "symbol-sort-key": ["coalesce", ["get", "rank"], 99] },
    paint: { "text-color": color, "text-halo-color": c.land, "text-halo-width": 1.4 },
  });
  const road = (id, classes, minzoom, width) => ({
    id, type: "line", source: "tiles", "source-layer": "transportation", minzoom,
    filter: ["match", ["get", "class"], classes, true, false],
    layout: { "line-cap": "round", "line-join": "round" },
    paint: { "line-color": c.road, "line-width": width },
  });
  return {
    version: 8,
    sources: {
      outline: { type: "geojson", data: outlineUrl },
      tiles: { type: "vector", url: TILES },
    },
    layers: [
      { id: "sea", type: "background", paint: { "background-color": c.water } },
      { id: "outline-land", type: "fill", source: "outline", paint: { "fill-color": c.land } },
      { id: "outline-border", type: "line", source: "outline", paint: { "line-color": c.border, "line-width": 1 } },
      { id: "water", type: "fill", source: "tiles", "source-layer": "water", paint: { "fill-color": c.water } },
      { id: "river", type: "line", source: "tiles", "source-layer": "waterway", minzoom: 6,
        filter: ["==", ["get", "class"], "river"],
        paint: { "line-color": c.water, "line-width": zoomed(6, 0.6, 12, 3) } },
      road("road-minor", ["minor", "service", "tertiary"], 11, zoomed(11, 0.5, 16, 5)),
      road("road-major", ["primary", "secondary"], 8, zoomed(8, 0.5, 16, 8)),
      road("road-motorway", ["motorway", "trunk"], 5, zoomed(5, 0.5, 8, 1.4, 16, 12)),
      { id: "border-state", type: "line", source: "tiles", "source-layer": "boundary",
        filter: ["all", ["==", ["get", "admin_level"], 4], ["!=", ["get", "maritime"], 1]],
        paint: { "line-color": c.border, "line-width": 0.8, "line-dasharray": [3, 3] } },
      { id: "border-country", type: "line", source: "tiles", "source-layer": "boundary",
        filter: ["all", ["==", ["get", "admin_level"], 2], ["!=", ["get", "maritime"], 1]],
        paint: { "line-color": c.border, "line-width": zoomed(4, 1, 10, 2) } },
      place("place-village", ["match", ["get", "class"], ["village", "suburb"], true, false], 11, 12 * TYPE, c.label),
      place("place-town", ["==", ["get", "class"], "town"], 8, 12 * TYPE, c.label),
      place("place-city", ["==", ["get", "class"], "city"], 5.6, zoomed(5, 11 * TYPE, 10, 14 * TYPE), c.label),
      place("place-country", ["==", ["get", "class"], "country"], 3, 12 * TYPE, c.label, 7),
    ],
  };
}

const lineLayer = (id, pattern, dash) => ({
  id, type: "line", source: "lines", filter: ["==", ["get", "d"], pattern],
  layout: { "line-cap": pattern === SOLID ? "round" : "butt", "line-join": "round", "line-sort-key": ["get", "s"] },
  paint: {
    "line-color": ["get", "c"],
    "line-width": ["+", ["get", "w"], ["case", ["boolean", ["feature-state", "hover"], false], 2.5, 0]],
    "line-opacity": ["case", ["boolean", ["feature-state", "hover"], false], 1, ["get", "o"]],
    "line-offset": ["get", "f"],
    ...(dash ? { "line-dasharray": dash } : {}),
  },
});

function dataLayers(c) {
  const start = ["get", "start"];
  return [
    { id: "casing", type: "line", source: "lines", filter: [">", ["get", "o"], 0.5],
      layout: { "line-cap": "round", "line-join": "round" },
      paint: { "line-color": c.land, "line-width": ["+", ["get", "w"], 2], "line-opacity": 0.75,
        "line-offset": ["get", "f"] } },
    lineLayer("line-solid", SOLID),
    lineLayer("line-dotted", DOTTED, [0.8, 1.6]),
    lineLayer("line-dashed", DASHED, [2.2, 1.4]),
    { id: "hit", type: "line", source: "lines",
      paint: { "line-color": c.ink, "line-opacity": 0, "line-width": ["max", 14, ["+", ["get", "w"], 8]],
        "line-offset": ["get", "f"] } },
    { id: "node", type: "circle", source: "nodes",
      paint: { "circle-radius": ["get", "r"], "circle-color": ["get", "c"], "circle-stroke-color": c.halo,
        "circle-stroke-width": ["case", start, 2.5, 1.5] } },
    { id: "node-number", type: "symbol", source: "nodes", filter: ["has", "no"],
      layout: { "text-field": ["get", "no"], "text-font": FONT, "text-size": 12 * TYPE, "text-allow-overlap": true },
      paint: { "text-color": c.halo } },
    { id: "node-label", type: "symbol", source: "nodes",
      layout: { "text-field": ["get", "name"], "text-font": FONT, "text-size": ["case", start, 16 * TYPE, 14 * TYPE],
        "text-variable-anchor": ["left", "right", "bottom", "top"], "text-radial-offset": ["get", "gap"],
        "text-justify": "auto", "text-padding": 2, "symbol-sort-key": ["case", start, 0, 1] },
      paint: { "text-color": c.ink, "text-halo-color": c.halo, "text-halo-width": 2 } },
  ];
}

export default {
  template: `<div class="tk-map"><div ref="box" class="tk-map-box"></div></div>`,
  props: { resourcePath: String, outline: String, palette: Object, label: String, start: Array },
  async mounted() {
    await this.$nextTick(); // wait for window.path_prefix to be set
    const base = (window.path_prefix || "") + this.resourcePath;
    this.geometry ||= {};
    this.hovered = [];
    this.bounds = null;
    this.fitted = false;
    loadCss(`${base}/maplibre-gl.css`);
    let gl;
    try {
      [gl] = await Promise.all([import(`${base}/maplibre-gl.mjs`), document.fonts.load("500 16px Montserrat", "Aä")]);
      if (!this.$refs.box) return; // unmounted while loading
      this.gl = gl;
      this.map = new gl.Map({
        container: this.$refs.box,
        style: baseStyle((window.path_prefix || "") + this.outline, this.palette),
        bounds: this.start,
        minZoom: 3, maxZoom: 15, maxBounds: [[-25, 33], [45, 68]],
        dragRotate: false, pitchWithRotate: false, touchPitch: false,
        cooperativeGestures: true, attributionControl: false, locale: TEXT, fadeDuration: 0,
      });
    } catch (error) {
      this.$el.dataset.state = "unsupported";
      this.$emit("unsupported", String(error && error.message ? error.message : error).slice(0, 200));
      return;
    }
    const map = this.map;
    map.touchZoomRotate.disableRotation();
    map.keyboard.disableRotation();
    map.getCanvas().setAttribute("aria-label", this.label || "Karte");
    map.addControl(new gl.NavigationControl({ showCompass: false }), "top-right");
    map.addControl(new gl.AttributionControl({ compact: false }), "bottom-right");
    map.addControl({ onAdd: () => this.fitButton(), onRemove() {} }, "top-right");
    if (document.fullscreenEnabled) map.addControl(new gl.FullscreenControl({ container: this.$el }), "top-right");
    this.watchTiles();
    // Not "load": that waits for every visible tile, so a slow tile server would hold back our own lines.
    map.once("style.load", () => {
      map.addSource("lines", { type: "geojson", data: EMPTY, promoteId: "id", tolerance: 0.2 });
      map.addSource("nodes", { type: "geojson", data: EMPTY });
      for (const layer of dataLayers(this.palette)) map.addLayer(layer);
      this.bindPointer();
      map.on("resize", () => this.fitWhenSized());
      map.on("movestart", (e) => { if (e.originalEvent) this.moved = true; });
      this.$el.dataset.state = "ready";
      if (this.pending) { const scene = this.pending; this.pending = null; this.setScene(scene); }
      this.$emit("ready");
    });
  },
  beforeUnmount() {
    clearTimeout(this.tileTimer);
    this.map?.remove();
    this.map = null;
  },
  methods: {
    // ---------- called from Python ----------
    setScene(scene) {
      this.geometry = Object.assign(this.geometry || {}, scene.geometry || {});
      // A scene can arrive before the style has loaded: keep it, "style.load" draws the latest one.
      if (!this.map?.getSource("lines")) { this.pending = scene; return; }
      this.closePopups();
      this.hover(null);
      const lines = scene.lines.filter((l) => this.geometry[l.g]);
      this.tips = Object.fromEntries(lines.map((l) => [l.k, l.t]));
      this.titles = Object.fromEntries(lines.map((l) => [l.k, l.n]));
      this.clickable = scene.clickable !== false;
      this.map.getSource("lines").setData({ type: "FeatureCollection", features: lines.map((l, i) => ({
        type: "Feature",
        properties: { id: i + 1, k: l.k, c: l.c, w: l.w, o: l.o, d: l.d || 0, f: l.f || 0, s: l.s || 0 },
        geometry: { type: "LineString", coordinates: this.geometry[l.g] },
      })) });
      this.byKey = {};
      lines.forEach((l, i) => (this.byKey[l.k] ||= []).push(i + 1));
      this.map.getSource("nodes").setData({ type: "FeatureCollection", features: scene.nodes.map((n) => ({
        type: "Feature",
        properties: { name: n.name, start: !!n.start, c: n.c, r: n.r, gap: n.r / 13 + 0.35, ...(n.no ? { no: n.no } : {}) },
        geometry: { type: "Point", coordinates: n.at },
      })) });
      // Our own nodes carry a label already: the base map must not print the same city twice.
      const names = scene.nodes.map((n) => n.name);
      const own = ["match", ["coalesce", ["get", "name:de"], ["get", "name"]], names, false, true];
      if (names.length) for (const [id, cls] of [["place-city", "city"], ["place-town", "town"]])
        this.map.setFilter(id, ["all", ["==", ["get", "class"], cls], own]);
      this.bounds = scene.bounds;
      if (scene.fit) this.moved = false;
      if (scene.fit || !this.fitted) this.fit(this.fitted);
      this.$el.dataset.lines = lines.length;
      this.$el.dataset.dashed = lines.filter((l) => l.d === DASHED).length;
      this.$el.dataset.scene = scene.name || "";
    },
    hover(key) {
      if (!this.map || !this.map.getSource("lines")) return;
      for (const id of this.hovered) this.map.setFeatureState({ source: "lines", id }, { hover: false });
      this.hovered = (key && this.byKey && this.byKey[key]) || [];
      for (const id of this.hovered) this.map.setFeatureState({ source: "lines", id }, { hover: true });
      // The list entry of the same relation lights up with the line, wherever the pointer is.
      for (const el of document.querySelectorAll("[data-rel].is-hover")) if (el.dataset.rel !== key) el.classList.remove("is-hover");
      if (key) document.querySelector(`[data-rel="${CSS.escape(key)}"]`)?.classList.add("is-hover");
    },
    refit() {
      // The detail panel covers part of the map: move the country into the free part, unless the person moved the map.
      setTimeout(() => { if (this.map && !this.moved) this.fit(true); }, 40);
    },
    covered() {
      const panel = this.$el.closest(".tk-map-frame")?.querySelector(".tk-detail");
      return panel && getComputedStyle(panel).position === "absolute" ? panel.offsetWidth : 0;
    },
    // ---------- view ----------
    fit(animate) {
      const { clientWidth: w, clientHeight: h } = this.$refs.box;
      if (!this.bounds || w < 50 || h < 50) { this.fitted = false; return; }
      this.fitted = true;
      const pad = Math.min(48, w / 8);
      this.moved = false;
      this.map.fitBounds(this.bounds, { padding: { top: pad, bottom: pad, left: w - this.covered() < 500 ? pad + 56 : pad, right: pad + 48 + this.covered() },
        maxZoom: 11, duration: animate ? 350 : 0 });
    },
    fitWhenSized() { if (!this.fitted || !this.moved) this.fit(false); },
    fitButton() {
      const box = document.createElement("div");
      box.className = "maplibregl-ctrl maplibregl-ctrl-group";
      const btn = document.createElement("button");
      Object.assign(btn, { type: "button", title: "Alles zeigen", className: "tk-map-fit" });
      btn.setAttribute("aria-label", "Alles zeigen");
      btn.addEventListener("click", () => this.fit(true));
      box.appendChild(btn);
      return box;
    },
    watchTiles() {
      // The bundled outline shows until the first vector tile arrives; afterwards the sharper tiles take over.
      const map = this.map;
      const done = (ok) => {
        clearTimeout(this.tileTimer);
        if (this.$el.dataset.tiles === (ok ? "online" : "offline")) return;
        this.$el.dataset.tiles = ok ? "online" : "offline";
        if (ok) {
          map.setPaintProperty("sea", "background-color", this.palette.land);
          for (const id of ["outline-land", "outline-border"]) map.setLayoutProperty(id, "visibility", "none");
        }
        this.$emit("tiles", ok);
      };
      const seen = (e) => {
        if (e.sourceId !== "tiles" || !e.tile || !map.isStyleLoaded()) return;
        if (e.tile.state && e.tile.state !== "loaded") return;
        map.off("sourcedata", seen);
        done(true);
      };
      map.on("sourcedata", seen);
      map.on("error", (e) => { if (e.sourceId === "tiles" && this.$el.dataset.tiles !== "online") done(false); });
      this.tileTimer = setTimeout(() => { if (!this.$el.dataset.tiles) done(false); }, TILE_TIMEOUT_MS);
    },
    // ---------- pointer ----------
    keysAt(point) {
      const hits = this.map.queryRenderedFeatures(point, { layers: ["hit"] });
      return [...new Set(hits.map((f) => f.properties.k))].filter((k) => this.tips[k]);
    },
    bindPointer() {
      const map = this.map;
      const touch = matchMedia("(hover: none)").matches;
      this.tip = new this.gl.Popup({ closeButton: false, closeOnClick: false, maxWidth: "300px", offset: 14, className: "tk-map-tip" });
      this.menu = new this.gl.Popup({ closeButton: true, maxWidth: "300px", offset: 8, className: "tk-map-menu" });
      let queued = null;
      map.on("mousemove", (e) => {
        if (touch) return;
        if (!queued) requestAnimationFrame(() => {
          const ev = queued; queued = null;
          if (!this.map || !this.tips) return;
          const keys = this.keysAt(ev.point);
          map.getCanvas().style.cursor = keys.length && this.clickable ? "pointer" : "";
          this.hover(keys[0] || null);
          if (!keys.length || this.menu.isOpen()) { this.tip.remove(); return; }
          const more = keys.length > 1 ? `<p>und ${keys.length - 1} weitere auf dieser Strecke, klicken zum Auswählen</p>` : "";
          this.tip.setLngLat(ev.lngLat).setHTML(this.tips[keys[0]] + more).addTo(map);
        });
        queued = e;
      });
      map.on("mouseout", () => { this.tip.remove(); this.hover(null); });
      map.on("click", (e) => {
        if (!this.tips) return;
        const keys = this.keysAt(e.point);
        this.tip.remove();
        if (!keys.length || !this.clickable) return;
        if (keys.length === 1) { this.$emit("relation", keys[0]); return; }
        this.menu.setLngLat(e.lngLat).setDOMContent(this.chooser(keys)).addTo(map);
      });
    },
    chooser(keys) {
      // Several relations share one motorway: let the person pick instead of guessing.
      const box = document.createElement("div");
      const head = document.createElement("strong");
      head.textContent = `${keys.length} Relationen auf dieser Strecke`;
      box.appendChild(head);
      for (const key of keys) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.textContent = this.titles[key];
        btn.addEventListener("mouseenter", () => this.hover(key));
        btn.addEventListener("focus", () => this.hover(key));
        btn.addEventListener("click", () => { this.menu.remove(); this.$emit("relation", key); });
        box.appendChild(btn);
      }
      return box;
    },
    closePopups() { this.tip?.remove(); this.menu?.remove(); },
  },
};
