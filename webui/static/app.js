// A failed htmx request changes nothing on the page by itself, so without this a click
// looks like it did nothing and a part still loading says "Loading" forever.
(() => {
  // Polls retry on their own, and would bring the message back every few seconds.
  const isPoll = (elt) => (elt?.getAttribute?.("hx-trigger") || "").includes("every");
  let leaving = false;
  window.addEventListener("beforeunload", () => {
    leaving = true;
    setTimeout(() => { leaving = false; }, 2000); // the visitor chose to stay
  });

  function reason(xhr) {
    const type = xhr.getResponseHeader("content-type") || "";
    let text = "";
    if (type.startsWith("text/plain")) text = xhr.responseText.trim();
    else if (type.startsWith("application/json")) {
      try {
        const { detail, error } = JSON.parse(xhr.responseText);
        text = [detail, error].find((t) => typeof t === "string") || "";
      } catch (e) {}
    }
    return text && text.length <= 300 ? text : `The app answered with an error (${xhr.status}), see its log.`;
  }

  window.hideRequestError = () => document.getElementById("request-error")?.remove();
  window.showRequestError = (text) => {
    window.hideRequestError();
    const box = document.createElement("div");
    box.id = "request-error";
    box.className = "request-error";
    box.setAttribute("role", "alert");
    box.innerHTML = '<svg class="icon icon-sm"><use href="#i-alert"/></svg><span></span>' +
      '<button type="button" class="icon-btn" aria-label="Dismiss"><svg class="icon icon-sm"><use href="#i-x"/></svg></button>';
    box.querySelector("span").textContent = text;
    box.querySelector("button").addEventListener("click", window.hideRequestError);
    document.body.appendChild(box);
  };

  function failed(elt, text) {
    if (leaving || isPoll(elt)) return;
    window.showRequestError(text);
    // Loads by itself when the page opens: say it there too, nothing else will.
    if (/\bload\b/.test(elt?.getAttribute?.("hx-trigger") || "")) {
      elt.innerHTML = '<p class="form-error"></p>';
      elt.firstChild.textContent = `Couldn't load this. ${text}`;
      if (elt.id === "device-table") window.hideMapLoading?.();
    }
  }

  document.addEventListener("htmx:responseError", (e) => failed(e.detail.elt, reason(e.detail.xhr)));
  document.addEventListener("htmx:sendError", (e) => failed(e.detail.elt, "No answer from the app. Is it running, and is this device online?"));
  document.addEventListener("htmx:afterRequest", (e) => {
    if (e.detail.successful && !isPoll(e.detail.elt)) window.hideRequestError();
  });
})();

// Browsers only offer navigator.clipboard on HTTPS and localhost; anywhere else a selected
// field and the old copy command still work. Resolves to whether it was copied.
window.copyText = async (text) => {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (e) {}
  const before = document.activeElement;
  const field = document.createElement("textarea");
  field.value = text;
  field.style.cssText = "position:fixed;top:0;left:0;opacity:0";
  document.body.appendChild(field);
  field.select();
  let copied = false;
  try { copied = document.execCommand("copy"); } catch (e) {}
  field.remove();
  before?.focus?.({ preventScroll: true });
  return copied;
};

document.addEventListener("DOMContentLoaded", () => {
  const mapEl = document.getElementById("map");
  if (!mapEl) return;

  // Per-browser map preferences (style, overlays, hidden devices, panel
  // state) - same localStorage convention as card_reorder.js, wrapped since
  // storage can be unavailable (private browsing) and the map must still work.
  function loadPref(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw === null ? fallback : JSON.parse(raw);
    } catch (e) {
      return fallback;
    }
  }
  function savePref(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) {}
  }

  // Restored before L.map() below reads the container's size, so the very
  // first render is already the right height instead of starting at the
  // CSS default and jumping once the ResizeObserver below corrects it.
  const MAP_HEIGHT_KEY = "gfmt-map-height";
  let savedMapHeight = null;
  try { savedMapHeight = localStorage.getItem(MAP_HEIGHT_KEY); } catch (e) {}
  if (savedMapHeight) mapEl.style.height = savedMapHeight;

  // Zoom buttons go bottom-right (the top-right corner is the toolbar's,
  // see devices/list.html), attribution bottom-left to stay clear of
  // .map-resize-handle.
  const map = L.map("map", { zoomControl: false }).setView([0, 0], 2);
  L.control.zoom({ position: "bottomright" }).addTo(map);
  map.attributionControl.setPosition("bottomleft");

  // --- Base layers ---------------------------------------------------------
  // "auto" follows the app's own light/dark theme (see base.html's theme
  // switch). Dark is the same OpenStreetMap tiles recolored by a CSS filter
  // (map.css's #map[data-tiles="dark"]) rather than a separate dark tile
  // provider - one fewer third-party host, and the commonly used dark tile
  // CDNs are on some ad/tracker blocklists, which left the map blank.
  const OSM = {
    url: "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
    options: { attribution: "&copy; OpenStreetMap contributors", maxZoom: 19 },
  };
  const BASE_LAYERS = {
    light: { label: "Light", ...OSM },
    dark: { label: "Dark", ...OSM },
    satellite: {
      label: "Satellite",
      url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      options: { attribution: "Tiles &copy; Esri", maxZoom: 19 },
    },
  };
  const LAYER_CHOICES = [["auto", "Auto (follows theme)"], ...Object.entries(BASE_LAYERS).map(([k, v]) => [k, v.label])];
  const LAYER_KEY = "gfmt-map-layer";
  let layerChoice = loadPref(LAYER_KEY, "auto");
  if (!LAYER_CHOICES.some(([k]) => k === layerChoice)) layerChoice = "auto";
  let activeTileLayer = null;
  let activeTileKey = null;

  const darkQuery = window.matchMedia("(prefers-color-scheme: dark)");
  function themeIsDark() {
    const forced = document.documentElement.getAttribute("data-theme");
    return forced ? forced === "dark" : darkQuery.matches;
  }

  function applyBaseLayer() {
    const key = layerChoice === "auto" ? (themeIsDark() ? "dark" : "light") : layerChoice;
    mapEl.dataset.tiles = key;
    // Light and Dark share one tile source, only the CSS filter differs.
    const source = BASE_LAYERS[key].url;
    if (source === activeTileKey) return;
    if (activeTileLayer) map.removeLayer(activeTileLayer);
    activeTileLayer = L.tileLayer(source, BASE_LAYERS[key].options).addTo(map);
    activeTileKey = source;
  }
  applyBaseLayer();
  darkQuery.addEventListener?.("change", applyBaseLayer);
  new MutationObserver(applyBaseLayer).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });

  // Every size change (dragged via .map-resize-handle below, or entering/
  // leaving fullscreen below) needs an explicit invalidateSize() or the tile
  // grid stays clipped/misaligned to the old height. Also persists the new
  // height per viewer - except while fullscreen, where #map-wrap's CSS (not
  // mapEl.style.height) is what's driving the size, and saving it would
  // otherwise overwrite the real saved height with the viewport's own.
  const mapWrapEl = document.getElementById("map-wrap");
  new ResizeObserver(() => {
    map.invalidateSize();
    if (document.fullscreenElement === mapWrapEl) return;
    try { localStorage.setItem(MAP_HEIGHT_KEY, `${mapEl.offsetHeight}px`); } catch (e) {}
  }).observe(mapEl);

  // Fullscreen toggles #map-wrap itself (not just #map) so the panel,
  // toolbar and resize handle come along. Falls back to the webkit-prefixed
  // API for older Safari, which never shipped the unprefixed one.
  const fullscreenBtn = document.getElementById("map-fullscreen-btn");
  function isMapFullscreen() {
    return document.fullscreenElement === mapWrapEl;
  }
  function updateFullscreenBtn() {
    if (!fullscreenBtn) return;
    const active = isMapFullscreen();
    fullscreenBtn.querySelector(".icon use").setAttribute("href", active ? "#i-collapse" : "#i-expand");
    fullscreenBtn.title = active ? "Exit fullscreen" : "Fullscreen";
  }
  fullscreenBtn?.addEventListener("click", () => {
    if (isMapFullscreen()) {
      (document.exitFullscreen || document.webkitExitFullscreen)?.call(document);
    } else {
      (mapWrapEl.requestFullscreen || mapWrapEl.webkitRequestFullscreen)?.call(mapWrapEl);
    }
  });
  document.addEventListener("fullscreenchange", updateFullscreenBtn);
  document.addEventListener("webkitfullscreenchange", updateFullscreenBtn);

  // A plain CSS `resize` handle on #map itself fights Leaflet for the same
  // mousedown/drag it uses to pan the map - dragging the native grip just
  // panned the tiles instead of resizing the container. This is our own
  // handle instead, sitting above every Leaflet pane (see app.css's
  // z-index) so it gets the pointer events first. Document-level
  // move/up listeners rather than the handle's own setPointerCapture -
  // see card_reorder.js's own note on why.
  const mapResizeHandle = document.querySelector(".map-resize-handle");
  const MAP_MIN_HEIGHT = 200;
  mapResizeHandle?.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    const startY = e.clientY;
    const startHeight = mapEl.offsetHeight;
    document.body.classList.add("map-resizing");

    const onMove = (ev) => {
      const maxHeight = window.innerHeight * 0.8;
      const nextHeight = Math.min(maxHeight, Math.max(MAP_MIN_HEIGHT, startHeight + (ev.clientY - startY)));
      mapEl.style.height = `${nextHeight}px`;
    };
    const stop = () => {
      document.removeEventListener("pointermove", onMove);
      document.removeEventListener("pointerup", stop);
      document.body.classList.remove("map-resizing");
    };
    document.addEventListener("pointermove", onMove);
    document.addEventListener("pointerup", stop);
  });

  // Shown until the devices table's (often slow) load actually reaches the
  // map - see seedMapMarkers and _not_signed_in.html's script.
  window.hideMapLoading = function () {
    document.getElementById("map-loading")?.remove();
  };

  // --- Overlays: clustering and accuracy circles ----------------------------
  const CLUSTER_KEY = "gfmt-map-cluster";
  const ACCURACY_KEY = "gfmt-map-accuracy";
  let clusterOn = loadPref(CLUSTER_KEY, true) !== false;
  let accuracyOn = loadPref(ACCURACY_KEY, true) !== false;

  // Pins live in one of two containers: a cluster group (nearby pins merge
  // into a count bubble, styled in map.css) or a plain layer group, swapped
  // by the "Group nearby pins" toggle without rebuilding any marker.
  const clusterGroup = L.markerClusterGroup({
    showCoverageOnHover: false,
    maxClusterRadius: 45,
    spiderfyOnMaxZoom: true,
    iconCreateFunction: (cluster) => L.divIcon({
      className: "map-cluster",
      html: `<span>${cluster.getChildCount()}</span>`,
      iconSize: [38, 38],
    }),
  });
  const plainGroup = L.layerGroup();
  let pinLayer = clusterOn ? clusterGroup : plainGroup;
  pinLayer.addTo(map);
  const accuracyLayer = L.layerGroup();
  // Circles only from street level in: zoomed out they shrink to stray
  // specks around the cluster bubbles and say nothing useful.
  const ACCURACY_MIN_ZOOM = 13;
  function syncAccuracyLayer() {
    const show = accuracyOn && map.getZoom() >= ACCURACY_MIN_ZOOM;
    if (show && !map.hasLayer(accuracyLayer)) accuracyLayer.addTo(map);
    else if (!show && map.hasLayer(accuracyLayer)) map.removeLayer(accuracyLayer);
  }
  map.on("zoomend", syncAccuracyLayer);
  syncAccuracyLayer();

  function setClustering(on) {
    if (on === clusterOn) return;
    clusterOn = on;
    savePref(CLUSTER_KEY, on);
    const from = pinLayer;
    const to = on ? clusterGroup : plainGroup;
    const markers = [];
    from.eachLayer((m) => markers.push(m));
    from.clearLayers();
    map.removeLayer(from);
    to.addTo(map);
    if (on) clusterGroup.addLayers(markers);
    else markers.forEach((m) => plainGroup.addLayer(m));
    pinLayer = to;
  }

  function setAccuracy(on) {
    accuracyOn = on;
    savePref(ACCURACY_KEY, on);
    syncAccuracyLayer();
  }

  // --- Layers menu -----------------------------------------------------------
  const layersBtn = document.getElementById("map-layers-btn");
  const layersMenu = document.getElementById("map-layers-menu");
  const layerOptions = document.getElementById("map-layer-options");
  if (layerOptions) {
    layerOptions.innerHTML = LAYER_CHOICES.map(([key, label]) => `
      <label class="map-radio"><input type="radio" name="map-layer" value="${key}" ${key === layerChoice ? "checked" : ""}> ${label}</label>
    `).join("");
    layerOptions.addEventListener("change", (e) => {
      if (e.target.name !== "map-layer") return;
      layerChoice = e.target.value;
      savePref(LAYER_KEY, layerChoice);
      applyBaseLayer();
    });
  }
  const accuracyToggle = document.getElementById("map-accuracy-toggle");
  const clusterToggle = document.getElementById("map-cluster-toggle");
  if (accuracyToggle) {
    accuracyToggle.checked = accuracyOn;
    accuracyToggle.addEventListener("change", () => setAccuracy(accuracyToggle.checked));
  }
  if (clusterToggle) {
    clusterToggle.checked = clusterOn;
    clusterToggle.addEventListener("change", () => setClustering(clusterToggle.checked));
  }
  function setLayersMenu(open) {
    if (!layersMenu) return;
    layersMenu.hidden = !open;
    layersBtn.setAttribute("aria-expanded", String(open));
  }
  layersBtn?.addEventListener("click", () => setLayersMenu(layersMenu.hidden));
  document.addEventListener("click", (e) => {
    if (layersMenu && !layersMenu.hidden && !e.target.closest(".map-layers")) setLayersMenu(false);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") setLayersMenu(false);
  });

  // --- Colors and pins -------------------------------------------------------
  // canonicId -> Map(locationIndex -> L.Marker) - a single device can report
  // more than one location at once (its own report plus a crowd-sourced
  // network estimate, older entries, etc, see decrypt_locations.py), so
  // markers are tracked per location slot rather than one-per-device. Map,
  // not a plain object, so a dynamic canonicId/index can never be read as a
  // prototype-chain key like __proto__.
  const markersByDevice = new Map();
  // Same keying, for each fix's accuracy circle.
  const circlesByDevice = new Map();

  function markerForKey(key) {
    const sep = key.lastIndexOf(":");
    const canonicId = key.slice(0, sep);
    const index = Number(key.slice(sep + 1));
    return markersByDevice.get(canonicId)?.get(index);
  }

  // Each device gets one base hue, hashed from its canonic_id alone (stable
  // across reloads, independent of how many locations it currently has).
  // Each of that device's individual locations then gets a shade of that
  // same hue, picked from SHADE_LIGHTNESS by its position among the
  // device's dots - so several open locations for one device read as "the
  // same device, different fixes" instead of unrelated colors. Mirrored
  // server-side (identical hash loop + step/shade tables) by
  // webui/colors.py's location_color, so a location's list swatch always
  // matches its map pin.
  const SHADE_LIGHTNESS = [38, 48, 58, 68, 30]; // %, cycles past 5 locations

  // The hash is quantized to a small number of evenly-spaced hues rather
  // than used as a raw mod-360 value: two devices whose IDs happen to hash
  // close together (e.g. 40° apart) would otherwise render as
  // near-identical colors. 12 steps = 30° apart, which stays visually
  // distinct at these lightness levels; devices only share a hue once
  // there are more than 12 of them.
  const HUE_STEPS = 12;

  function hueForDevice(canonicId) {
    let hash = 0;
    for (let i = 0; i < canonicId.length; i++) {
      hash = (Math.imul(hash, 31) + canonicId.charCodeAt(i)) >>> 0;
    }
    return (hash % HUE_STEPS) * (360 / HUE_STEPS);
  }

  function colorForDeviceLocation(canonicId, index) {
    const lightness = SHADE_LIGHTNESS[index % SHADE_LIGHTNESS.length];
    return `hsl(${hueForDevice(canonicId)}, 70%, ${lightness}%)`;
  }

  function escapeHtml(text) {
    return String(text ?? "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }

  // The newest fix of a device is a full pin carrying the device's initial;
  // its older fixes (only shown while "+N more pings" is open) are small
  // dots in lighter/darker shades of the same hue.
  function pinIcon(color, label, isNewest) {
    if (!isNewest) {
      return L.divIcon({
        className: "device-pin device-pin--dot",
        html: `<span style="--pin-color: ${color}"></span>`,
        iconSize: [16, 16],
        iconAnchor: [8, 8],
        popupAnchor: [0, -8],
      });
    }
    // First letter or digit, so a name like '"Lost" Umbrella' gets "L".
    const initial = escapeHtml(((label || "").match(/[\p{L}\p{N}]/u) || ["?"])[0].toUpperCase());
    return L.divIcon({
      className: "device-pin",
      html: `<svg width="32" height="42" viewBox="0 0 32 42" xmlns="http://www.w3.org/2000/svg">
        <path d="M16 1C7.7 1 1 7.6 1 15.8 1 26.6 16 41 16 41s15-14.4 15-25.2C31 7.6 24.3 1 16 1Z" fill="${color}" stroke="#fff" stroke-width="2"/>
        <circle cx="16" cy="15.5" r="9" fill="rgba(255,255,255,0.92)"/>
        <text x="16" y="19.8" text-anchor="middle" font-size="12" font-weight="700" font-family="Sora, system-ui, sans-serif" fill="${color}">${initial}</text>
      </svg>`,
      iconSize: [32, 42],
      iconAnchor: [16, 41],
      popupAnchor: [0, -36],
    });
  }

  // Mirrors webui/templating.py's ping_time formatting ("14:32 · 04 Oct
  // 2026") so a pin's popup reads the same as that same location's hover
  // title in the table - time first since that's usually the part worth a
  // glance, month name instead of numeric to sidestep DD/MM vs MM/DD.
  function formatPingTime(ts) {
    if (!ts) return "";
    const d = new Date(ts * 1000);
    const time = d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit", hour12: false });
    const date = d.toLocaleDateString(undefined, { day: "2-digit", month: "short", year: "numeric" });
    return `${time} · ${date}`;
  }

  function formatAccuracy(meters) {
    if (!meters || meters <= 0) return "";
    return meters >= 1000 ? `±${(meters / 1000).toFixed(1)} km` : `±${Math.round(meters)} m`;
  }

  function popupLabel(canonicId, index, name, alias, loc, source) {
    const tags = [];
    // A semantic reading with mapped coordinates (see
    // webui/forwarders/semantic_map.py) still carries is_own_report=true
    // (hardcoded at decode time, see decrypt_locations.py) - call out its
    // actual semantic name instead, that's the meaningful thing here.
    if (loc.is_semantic) tags.push(loc.semantic_name ? `mapped: ${loc.semantic_name}` : "semantic");
    // The phone's own answer to a status request (webui/deps.py's
    // with_phone_status), not a report Google stored.
    else if (loc.status === "PHONE") tags.push("phone's own fix");
    else if (loc.status === "APPLE") tags.push("Apple Find My");
    else if (loc.is_own_report) tags.push("own report");
    else if (loc.status) tags.push(String(loc.status).toLowerCase().replace(/_/g, " "));
    if (!loc.is_semantic && loc.accuracy) tags.push(formatAccuracy(loc.accuracy));
    if (loc.battery_pct != null) tags.push(`battery ${loc.battery_pct}%`);
    if (loc.wifi_ssid) tags.push(`Wi-Fi ${loc.wifi_ssid}`);
    if (source) tags.push(source);

    const coords = `${Number(loc.latitude).toFixed(5)}, ${Number(loc.longitude).toFixed(5)}`;
    const time = formatPingTime(loc.time);
    const ago = loc.time ? _formatElapsed(Date.now() - loc.time * 1000) : "";
    return `<div class="map-popup">
      <div class="map-popup-title">
        <span class="map-popup-dot" style="background: ${colorForDeviceLocation(canonicId, index)}"></span>
        <b>${escapeHtml(alias || name)}</b>
      </div>
      ${alias ? `<div class="map-popup-sub">${escapeHtml(name)}</div>` : ""}
      ${time ? `<div class="map-popup-time">${escapeHtml(time)}${ago ? ` <span>(${escapeHtml(ago)})</span>` : ""}</div>` : ""}
      ${tags.length ? `<div class="map-popup-tags">${tags.map((t) => `<span>${escapeHtml(t)}</span>`).join("")}</div>` : ""}
      <button type="button" class="map-popup-coords" data-copy="${coords}" title="Copy coordinates">
        <span>${coords}</span><svg class="icon icon-sm"><use href="#i-copy"/></svg>
      </button>
    </div>`;
  }

  // Copy-to-clipboard for the popup's coordinates (popups aren't htmx
  // content, so this is one delegated listener for all of them).
  document.addEventListener("click", (e) => {
    const btn = e.target.closest(".map-popup-coords[data-copy], .map-menu-copy[data-copy]");
    if (!btn) return;
    window.copyText(btn.dataset.copy).then((copied) => {
      if (!copied) return;
      btn.classList.add("copied");
      setTimeout(() => btn.classList.remove("copied"), 1200);
    });
  });

  // Hovering a location's row in the table bounces its map pin; hovering a
  // pin glows its row's text back in the table - each direction just finds
  // the other side via the shared "<canonic_id>:<index>" key and toggles a
  // CSS class, see app.css for the actual animation/glow. A pin folded into
  // a cluster bubble has no element of its own, so it just doesn't bounce.
  function bounceMarker(marker, on) {
    const el = marker.getElement()?.querySelector("svg, span");
    el?.classList.toggle("bounce", on);
  }

  function glowRows(key, on) {
    document.querySelectorAll(`[data-loc-key="${CSS.escape(key)}"]`).forEach((el) => {
      el.classList.toggle("loc-glow", on);
    });
  }

  document.addEventListener("mouseover", (e) => {
    const row = e.target.closest("[data-loc-key]");
    if (!row) return;
    const marker = markerForKey(row.dataset.locKey);
    if (marker) bounceMarker(marker, true);
  });
  document.addEventListener("mouseout", (e) => {
    const row = e.target.closest("[data-loc-key]");
    if (!row) return;
    const marker = markerForKey(row.dataset.locKey);
    if (marker) bounceMarker(marker, false);
  });

  // Adds/updates/removes markers (and accuracy circles) for one device's
  // current set of locations, keyed by position in the locations array so
  // each dot keeps its own color and identity across updates. Returns the
  // latlngs it plotted, for callers that need to fit/pan the map to them.
  function upsertDeviceMarkers(canonicId, name, alias, locations, source, newest) {
    const slots = markersByDevice.get(canonicId) || new Map();
    const circles = circlesByDevice.get(canonicId) || new Map();
    const seenIndexes = new Set();
    const latlngs = [];

    (locations || []).forEach((loc, index) => {
      // A semantic reading with mapped coordinates (see
      // webui/forwarders/semantic_map.py) gets a pin too - gated on
      // having a latitude at all, not on is_semantic.
      if (loc.latitude == null) return;
      seenIndexes.add(index);

      const latlng = [loc.latitude, loc.longitude];
      const key = `${canonicId}:${index}`;
      const color = colorForDeviceLocation(canonicId, index);
      const label = popupLabel(canonicId, index, name, alias, loc, source);

      if (slots.has(index)) {
        slots.get(index).setLatLng(latlng).setPopupContent(label).setZIndexOffset(index === newest ? 1000 : 0)
          .setIcon(pinIcon(color, alias || name, index === newest));
      } else {
        const marker = L.marker(latlng, {
          icon: pinIcon(color, alias || name, index === newest),
          zIndexOffset: index === newest ? 1000 : 0,
          // The pin's name for screen readers and the tooltip on hover
          title: index === newest ? alias || name : `${alias || name}, earlier ping`,
        }).bindPopup(label, { className: "map-popup-wrap", maxWidth: 260 });
        marker.on("mouseover", () => glowRows(key, true));
        marker.on("mouseout", () => glowRows(key, false));
        pinLayer.addLayer(marker);
        slots.set(index, marker);
      }

      // A mapped semantic place has no real accuracy, only a guess.
      const radius = !loc.is_semantic && loc.accuracy > 0 ? loc.accuracy : 0;
      if (radius) {
        if (circles.has(index)) {
          circles.get(index).setLatLng(latlng).setRadius(radius);
        } else {
          const circle = L.circle(latlng, {
            radius, color, weight: 1.5, opacity: 0.7, fillColor: color, fillOpacity: 0.12, interactive: false,
          });
          accuracyLayer.addLayer(circle);
          circles.set(index, circle);
        }
      } else if (circles.has(index)) {
        accuracyLayer.removeLayer(circles.get(index));
        circles.delete(index);
      }
      latlngs.push(latlng);
    });

    // A later update can report fewer locations than before (e.g. the
    // crowd-sourced estimate drops out) - clear any slot that's no longer
    // present instead of leaving a stale dot on the map.
    for (const idx of slots.keys()) {
      if (!seenIndexes.has(idx)) {
        pinLayer.removeLayer(slots.get(idx));
        slots.delete(idx);
      }
    }
    for (const idx of circles.keys()) {
      if (!seenIndexes.has(idx)) {
        accuracyLayer.removeLayer(circles.get(idx));
        circles.delete(idx);
      }
    }

    markersByDevice.set(canonicId, slots);
    circlesByDevice.set(canonicId, circles);
    return latlngs;
  }

  // canonicId -> {name, alias, locations, source} - every device's full location
  // list, independent of how many pins are actually on the map right now.
  // Kept around so a "+N more pings" disclosure (see devices/_locate_cell.html)
  // being opened/closed later can re-derive the visible subset without a
  // round-trip - the data's already here from the initial load/live update.
  const deviceLocationsByCanonicId = new Map();

  // canonicId of every device whose "+N more pings" disclosure is currently
  // open - only those get pins beyond their single newest one. Starts empty
  // since every .ping-overflow <details> renders closed by default.
  const expandedOverflows = new Set();

  // Devices hidden with the map panel's eye button, remembered per browser.
  const HIDDEN_KEY = "gfmt-map-hidden";
  const hiddenDevices = new Set(loadPref(HIDDEN_KEY, []));

  // Plots just the currently-visible subset for one device: its newest
  // location always, the rest only while its ping-overflow disclosure is
  // open - see the "toggle" listener below for what flips that set.
  function renderDeviceMarkers(canonicId) {
    const data = deviceLocationsByCanonicId.get(canonicId);
    if (!data) return [];
    // A place Google only knows by name has no coordinates, so the newest
    // reading that can be drawn isn't always the first one. The others keep
    // their position as an empty entry: that's what ties a pin to its row.
    const newest = newestIndex(data.locations);
    const visible = hiddenDevices.has(canonicId) ? [] : (data.locations || []).map(
      (loc, i) => (i === newest || expandedOverflows.has(canonicId) ? loc : {}));
    return upsertDeviceMarkers(canonicId, data.name, data.alias, visible, data.source, newest);
  }

  function newestIndex(locations) {
    return (locations || []).findIndex((loc) => loc.latitude != null);
  }

  function allPinLatLngs() {
    const latlngs = [];
    for (const slots of markersByDevice.values()) {
      for (const marker of slots.values()) latlngs.push(marker.getLatLng());
    }
    return latlngs;
  }

  function fitAll(animate) {
    const latlngs = allPinLatLngs();
    if (latlngs.length === 1) {
      map.setView(latlngs[0], 15, { animate });
    } else if (latlngs.length > 1) {
      map.fitBounds(L.latLngBounds(latlngs), { padding: [48, 48], maxZoom: 16, animate });
    }
  }

  // --- Device panel over the map ---------------------------------------------
  const panel = document.getElementById("map-panel");
  const panelHead = panel?.querySelector(".map-panel-head");
  const panelList = document.getElementById("map-device-list");
  const panelCount = document.getElementById("map-panel-count");
  const panelSearch = document.getElementById("map-search");
  const PANEL_KEY = "gfmt-map-panel-open";
  // Collapsed by default on a phone, where an open panel would cover most
  // of the map.
  const panelOpenDefault = !window.matchMedia("(max-width: 640px)").matches;

  function setPanelOpen(open, persist) {
    if (!panel) return;
    panel.classList.toggle("is-collapsed", !open);
    panelHead.setAttribute("aria-expanded", String(open));
    if (persist) savePref(PANEL_KEY, open);
  }
  setPanelOpen(loadPref(PANEL_KEY, panelOpenDefault) !== false, false);
  panelHead?.addEventListener("click", () => setPanelOpen(panel.classList.contains("is-collapsed"), true));

  function newestFix(locations) {
    return (locations || [])[newestIndex(locations)] || null;
  }

  function renderMapPanel() {
    if (!panelList) return;
    const filter = (panelSearch?.value || "").trim().toLowerCase();
    const entries = Array.from(deviceLocationsByCanonicId.entries())
      .map(([canonicId, data]) => ({ canonicId, ...data, label: data.alias || data.name || "" }))
      .sort((a, b) => a.label.localeCompare(b.label, undefined, { sensitivity: "base" }));
    const visible = entries.filter((e) => !filter
      || e.label.toLowerCase().includes(filter)
      || (e.name || "").toLowerCase().includes(filter));

    const onMap = entries.filter((e) => newestFix(e.locations) && !hiddenDevices.has(e.canonicId)).length;
    if (panelCount) panelCount.textContent = entries.length ? `${onMap}/${entries.length}` : "";

    panelList.innerHTML = visible.map((e) => {
      const fix = newestFix(e.locations);
      const hidden = hiddenDevices.has(e.canonicId);
      const meta = fix
        ? [fix.time ? _formatElapsed(Date.now() - fix.time * 1000) : "", fix.is_semantic ? (fix.semantic_name || "semantic") : formatAccuracy(fix.accuracy)]
          .filter(Boolean).join(" · ")
        : "No location yet";
      return `<li class="map-device${hidden ? " is-hidden" : ""}${fix ? "" : " no-fix"}" data-canonic-id="${escapeHtml(e.canonicId)}">
        <button type="button" class="map-device-go" ${fix ? "" : "disabled"} title="${fix ? "Show on map" : "No location yet"}">
          <span class="map-device-dot" style="background: ${colorForDeviceLocation(e.canonicId, Math.max(0, newestIndex(e.locations)))}"></span>
          <span class="map-device-text">
            <span class="map-device-name">${escapeHtml(e.label)}</span>
            <span class="map-device-meta" ${fix && fix.time ? `data-fix-ts="${fix.time}"` : ""}>${escapeHtml(meta)}</span>
          </span>
        </button>
        <button type="button" class="map-device-eye" title="${hidden ? "Show on map" : "Hide from map"}" aria-pressed="${hidden ? "false" : "true"}" aria-label="${hidden ? "Show" : "Hide"} ${escapeHtml(e.label)}">
          <svg class="icon icon-sm"><use href="#${hidden ? "i-eye-off" : "i-eye"}"/></svg>
        </button>
      </li>`;
    }).join("") || `<li class="map-device-empty">${entries.length ? "No match" : "No devices"}</li>`;
  }

  function focusDevice(canonicId) {
    const marker = markersByDevice.get(canonicId)?.get(newestIndex(deviceLocationsByCanonicId.get(canonicId)?.locations));
    if (!marker) return;
    const target = marker.getLatLng();
    map.flyTo(target, Math.max(map.getZoom(), 16), { duration: 0.7 });
    map.once("moveend", () => {
      if (clusterOn) clusterGroup.zoomToShowLayer(marker, () => marker.openPopup());
      else marker.openPopup();
    });
  }

  panelList?.addEventListener("click", (e) => {
    const li = e.target.closest(".map-device");
    if (!li) return;
    const canonicId = li.dataset.canonicId;
    if (e.target.closest(".map-device-eye")) {
      if (hiddenDevices.has(canonicId)) hiddenDevices.delete(canonicId);
      else hiddenDevices.add(canonicId);
      savePref(HIDDEN_KEY, Array.from(hiddenDevices));
      renderDeviceMarkers(canonicId);
      renderMapPanel();
      return;
    }
    if (e.target.closest(".map-device-go")) {
      if (hiddenDevices.has(canonicId)) {
        hiddenDevices.delete(canonicId);
        savePref(HIDDEN_KEY, Array.from(hiddenDevices));
        renderDeviceMarkers(canonicId);
        renderMapPanel();
      }
      focusDevice(canonicId);
    }
  });
  panelSearch?.addEventListener("input", renderMapPanel);

  // Keeps the panel's "5m ago" labels current without rebuilding the list.
  setInterval(() => {
    panelList?.querySelectorAll("[data-fix-ts]").forEach((el) => {
      const ts = Number(el.dataset.fixTs);
      const rest = el.textContent.includes(" · ") ? el.textContent.slice(el.textContent.indexOf(" · ")) : "";
      el.textContent = _formatElapsed(Date.now() - ts * 1000) + rest;
    });
  }, 30000);

  // --- Toolbar: fit all, my location -----------------------------------------
  document.getElementById("map-fit-btn")?.addEventListener("click", () => fitAll(true));

  const locateMeBtn = document.getElementById("map-locate-me-btn");
  let selfLayer = null;
  if (locateMeBtn && !window.isSecureContext) {
    // Browsers only hand out geolocation on HTTPS (or localhost).
    locateMeBtn.disabled = true;
    locateMeBtn.title = "Your location needs HTTPS (see HTTPS_ENABLED)";
  }
  locateMeBtn?.addEventListener("click", () => {
    locateMeBtn.classList.add("is-busy");
    map.locate({ setView: true, maxZoom: 16 });
  });
  map.on("locationfound", (e) => {
    locateMeBtn?.classList.remove("is-busy");
    if (selfLayer) map.removeLayer(selfLayer);
    selfLayer = L.layerGroup([
      L.circle(e.latlng, { radius: e.accuracy, className: "self-accuracy", interactive: false }),
      L.circleMarker(e.latlng, { radius: 7, className: "self-dot" }).bindPopup("You are here"),
    ]).addTo(map);
  });
  map.on("locationerror", (e) => {
    locateMeBtn?.classList.remove("is-busy");
    if (locateMeBtn) locateMeBtn.title = `Couldn't get your location: ${e.message}`;
  });

  // Right-click (long-press on touch) on the map: report one of your
  // trackers at that spot as an owner report (webui/routers/manage.py's
  // owner-location route) - for when you know where it is but no phone
  // has seen it.
  map.on("contextmenu", (e) => {
    const trackers = Array.from(deviceLocationsByCanonicId.entries())
      .filter(([, d]) => !d.isPhone)
      .sort((a, b) => (a[1].alias || a[1].name).localeCompare(b[1].alias || b[1].name));
    if (!trackers.length) return;
    const { lat, lng } = e.latlng;
    const options = trackers.map(([id, d]) => `<option value="${escapeHtml(id)}">${escapeHtml(d.alias || d.name)}</option>`).join("");
    L.popup({ className: "map-popup-wrap", maxWidth: 280 })
      .setLatLng(e.latlng)
      .setContent(`<form class="map-popup owner-report-form">
        <div class="map-popup-title"><b>Report a tracker here</b></div>
        <div class="map-popup-sub">${lat.toFixed(5)}, ${lng.toFixed(5)} - sent to Google as an owner report</div>
        <select name="canonic_id" aria-label="Tracker">${options}</select>
        <label class="owner-report-acc">Accuracy (m) <input type="number" name="accuracy" value="10" min="1" max="10000"></label>
        <input type="hidden" name="latitude" value="${lat}"><input type="hidden" name="longitude" value="${lng}">
        <button type="submit">Report here</button>
        <div class="owner-report-result" role="status"></div>
      </form>`)
      .openOn(map);
  });

  document.addEventListener("submit", async (e) => {
    const form = e.target.closest(".owner-report-form");
    if (!form) return;
    e.preventDefault();
    const result = form.querySelector(".owner-report-result");
    const button = form.querySelector("button");
    button.disabled = true;
    result.textContent = "Sending…";
    try {
      const data = new FormData(form);
      const resp = await fetch(`/devices/${encodeURIComponent(data.get("canonic_id"))}/owner-location`, { method: "POST", body: data });
      const body = await resp.json();
      result.textContent = body.message;
      result.className = `owner-report-result ${body.ok ? "is-ok" : "is-error"}`;
    } catch (err) {
      result.textContent = `Failed: ${err}`;
      result.className = "owner-report-result is-error";
    } finally {
      button.disabled = false;
    }
  });

  // Seeds the map with whatever locations are already on file, so pins show
  // up on page load instead of waiting for a live locate - called by
  // devices/_table.html's inline script once its htmx "load" response
  // (which carries each device's last known locations) lands. Only the
  // first seed fits the view; a later one (switching cards/table, Refresh)
  // keeps wherever the map was panned to.
  let seeded = false;
  window.seedMapMarkers = function (devices) {
    // The list is complete: whatever isn't on it was removed.
    const listed = new Set((devices || []).map((device) => device.canonic_id));
    for (const canonicId of Array.from(deviceLocationsByCanonicId.keys())) {
      if (listed.has(canonicId)) continue;
      upsertDeviceMarkers(canonicId, "", "", [], null, -1);
      for (const map of [markersByDevice, circlesByDevice, deviceLocationsByCanonicId]) map.delete(canonicId);
    }
    expandedOverflows.clear(); // the new list comes with every "+N more pings" closed
    for (const device of devices || []) {
      deviceLocationsByCanonicId.set(device.canonic_id, {
        name: device.name, alias: device.alias, locations: device.locations, source: null,
        isPhone: !!device.is_phone,
      });
      renderDeviceMarkers(device.canonic_id);
    }
    renderMapPanel();
    if (!seeded) fitAll(false);
    seeded = true;
    window.hideMapLoading();
  };

  // A device's ping-overflow disclosure opening/closing (a direct click, or
  // the "Expand/Collapse all" button in devices/list.html setting .open in
  // bulk - both dispatch this same native event) re-derives that device's
  // visible pins immediately, without waiting for the next live update.
  // "toggle" doesn't bubble, but a capturing listener on document still sees
  // it on the way down to its target.
  document.addEventListener("toggle", (e) => {
    const details = e.target;
    if (!details.matches || !details.matches(".ping-overflow")) return;
    const canonicId = details.closest("[data-canonic-id]")?.dataset.canonicId;
    if (!canonicId) return;
    if (details.open) expandedOverflows.add(canonicId);
    else expandedOverflows.delete(canonicId);
    renderDeviceMarkers(canonicId);
  }, true);

  // The tracker's own confirmation of a Play/Stop Sound (webui/push_watch.py),
  // replacing the "request sent" tick next to the sound buttons.
  const SOUND_STATES = {
    ringing: ["Ringing", "status-chip--fresh"],
    not_ringing: ["Didn't ring", "status-chip--stale"],
    stopped: ["Stopped", "status-chip--neutral"],
  };
  function showSoundStatus(canonicId, state) {
    const slot = document.getElementById(`sound-status-${canonicId}`);
    const [label, cls] = SOUND_STATES[state] || [];
    if (!slot || !label) return;
    slot.innerHTML = `<span class="status-chip ${cls}"><i></i>${label}</span>`;
  }

  function connect() {
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    const socket = new WebSocket(`${proto}//${location.host}/ws/locations`);

    socket.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      if (msg.type === "sound_status") {
        showSoundStatus(msg.canonic_id, msg.state);
        return;
      }
      // Nothing found (or a timeout) says nothing new: keep the last pin.
      if (msg.type !== "locate_result" || !msg.locations?.length) return;

      const known = deviceLocationsByCanonicId.get(msg.canonic_id);
      deviceLocationsByCanonicId.set(msg.canonic_id, {
        name: msg.name, alias: msg.alias, locations: msg.locations, source: msg.source,
        isPhone: known ? known.isPhone : false,
      });
      const latlngs = renderDeviceMarkers(msg.canonic_id);
      renderMapPanel();
      if (latlngs.length) map.panTo(latlngs[0]);

      const times = msg.locations
        .filter((loc) => !loc.is_semantic && loc.time)
        .map((loc) => loc.time);
      if (times.length) _updateStalenessRow(msg.canonic_id, Math.max(...times));
    };

    socket.onclose = () => setTimeout(connect, 3000);
  }

  connect();
});

// Live "time until next poll" under the Devices table's "Next poll" column
// (see devices/_table.html's data-next-poll-ts) - deliberately not nested
// inside the #map-guarded block above, since this has nothing to do with
// whether the map itself exists. One shared interval for every row rather
// than one per element, and called fresh (clearing any previous interval)
// each time devices/_table.html's own inline script runs, since that
// fragment - and every data-next-poll-ts element in it - gets replaced
// wholesale on every htmx load of that fragment.
let _nextPollTimer = null;

function _formatCountdown(diffMs) {
  if (diffMs <= 0) return "due now";
  const totalSeconds = Math.floor(diffMs / 1000);
  const h = Math.floor(totalSeconds / 3600);
  const m = Math.floor((totalSeconds % 3600) / 60);
  const s = totalSeconds % 60;
  if (h > 0) return `in ${h}h ${m}m`;
  if (m > 0) return `in ${m}m ${s}s`;
  return `in ${s}s`;
}

window.startNextPollCountdowns = function () {
  if (_nextPollTimer) clearInterval(_nextPollTimer);

  function tick() {
    document.querySelectorAll("[data-next-poll-ts]").forEach((el) => {
      const ts = Number(el.dataset.nextPollTs);
      if (!ts) return;
      el.textContent = _formatCountdown(ts * 1000 - Date.now());
    });
  }

  tick();
  _nextPollTimer = setInterval(tick, 1000);
};

// Each device card's Alerts disclosure: live "Xh Ym ago" under its last-fix
// line (see devices/_table.html's data-last-fix-ts) - the inverse of the
// next-poll countdown above, same one-shared-interval-per-page, re-armed-
// on-every-htmx-reload approach. _updateStalenessRow is called from
// connect()'s onmessage above (same /ws/locations socket the map already
// uses - no separate connection) - a locate_result for a device shown on
// this page bumps its card's last-fix timestamp and re-derives fresh/stale
// client-side against the threshold already embedded in that card's data
// attributes (see webui/staleness.py's compute_status, which this
// intentionally mirrors in miniature - just enough to flip a badge between
// "Fresh" and "Stale" without waiting for the next full /devices/table
// reload; the background sweep, not this, is what still actually sends the
// alert).
let _stalenessAgoTimer = null;

function _formatElapsed(diffMs) {
  if (diffMs <= 0) return "just now";
  const totalSeconds = Math.floor(diffMs / 1000);
  const days = Math.floor(totalSeconds / 86400);
  const hours = Math.floor((totalSeconds % 86400) / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  if (days > 0) return `${days}d ${hours}h ago`;
  if (hours > 0) return `${hours}h ${minutes}m ago`;
  if (minutes > 0) return `${minutes}m ago`;
  return `${totalSeconds}s ago`;
}

window.startStalenessAgoTicker = function () {
  if (_stalenessAgoTimer) clearInterval(_stalenessAgoTimer);

  function tick() {
    document.querySelectorAll("[data-last-fix-ts]").forEach((el) => {
      const ts = Number(el.dataset.lastFixTs);
      if (!ts) return;
      el.textContent = _formatElapsed(Date.now() - ts * 1000);
    });
  }

  tick();
  _stalenessAgoTimer = setInterval(tick, 1000);
};

function _updateStalenessRow(canonicId, newestFixTs) {
  if (!newestFixTs) return;
  // A card is one element; the table view splits a device over its row
  // and its detail row (devices/_rows.html), both carrying the same
  // data-* attributes - so update whichever pieces each one holds.
  document.querySelectorAll(`#device-table [data-canonic-id="${CSS.escape(canonicId)}"]`).forEach((row) => {
    const agoEl = row.querySelector("[data-last-fix-ts]");
    if (agoEl) agoEl.dataset.lastFixTs = String(newestFixTs);

    const enabled = row.dataset.enabled === "1";
    const muted = row.dataset.muted === "1";
    const thresholdS = Number(row.dataset.thresholdS || 0);
    if (!enabled || muted || !thresholdS) return; // status label for these cases doesn't depend on fix age

    const ageS = Date.now() / 1000 - newestFixTs;
    const statusCell = row.querySelector(".staleness-status");
    if (!statusCell) return;
    // Fresh isn't spelled out here at all - see devices/_sections.html's own
    // comment on this same span - that's just the header's Fresh/Stale chip
    // restated, so a live update that lands "fresh" clears this back to empty
    // instead of writing a second "Fresh" next to it.
    statusCell.innerHTML = ageS > thresholdS ? '<span class="log-error">Stale</span>' : "";
  });
}

// Devices table photo -> full-size popup (see devices/_table.html's
// .device-thumb-btn and devices/list.html's #device-image-modal) - also
// deliberately not nested inside the #map-guarded block above, same reason
// as the poll countdown just above: nothing to do with the map. Delegated
// off `document` so it keeps working across the table's own htmx reloads
// with no re-init step.
document.addEventListener("click", (event) => {
  const modal = document.getElementById("device-image-modal");
  if (!modal) return;

  const thumbBtn = event.target.closest(".device-thumb-btn");
  if (thumbBtn) {
    modal.querySelector(".image-modal-img").src = thumbBtn.dataset.imageUrl;
    modal.querySelector(".image-modal-img").alt = thumbBtn.dataset.imageLabel || "";
    modal.querySelector(".image-modal-caption").textContent = thumbBtn.dataset.imageLabel || "";
    modal.showModal();
    return;
  }

  // Closes on the x button, or on the dialog's own ::backdrop - a native
  // <dialog>'s backdrop click bubbles with the dialog element itself as
  // the target, which is what the equality check below actually detects
  // (a click landing on the image or caption instead leaves event.target
  // as that inner element, so it's excluded automatically).
  if (event.target.closest(".image-modal-close") || event.target === modal) {
    modal.close();
  }
});
