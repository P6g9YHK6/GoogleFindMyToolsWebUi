// The easter egg: seven quick taps on the version (any element with data-egg) turn the page into
// a night radar, "Find My... everything", that finds what people really lose. It pings once by
// itself to show what to do; Esc, Close or a few seconds untouched put the page back.
// Changes nothing: no request, no storage, hidden from screen readers. The website loads this
// same file (scripts/media/compose.mjs copies it).
(function () {
  "use strict";
  var TAPS = 7, GAP_MS = 600, IDLE_MS = 6000;
  var ITEMS = [
    ["Keys", "in yesterday\u2019s jacket", 28, 40],
    ["TV remote", "between the cushions", 70, 30],
    ["Wallet", "in the fridge?", 58, 74],
    ["Your phone", "in your hand", 20, 78],
    ["Rubber duck", "debugging something", 80, 60],
    ["Left sock", "the right one is still out there", 45, 22],
  ];
  var CSS = "" +
    ".gfmt-egg{position:fixed;inset:0;z-index:2147483000;background:#12142a;color:#e8e6f6;overflow:hidden;" +
    "font:15px/1.4 Figtree,system-ui,sans-serif;cursor:crosshair;animation:gfmt-egg-in .6s ease-out;" +
    "background-image:linear-gradient(rgba(140,120,220,.09) 1px,transparent 1px),linear-gradient(90deg,rgba(140,120,220,.09) 1px,transparent 1px);" +
    "background-size:40px 40px;transition:opacity .5s}" +
    ".gfmt-egg.gfmt-egg-out{opacity:0}" +
    ".gfmt-egg-sweep,.gfmt-egg-rings{position:absolute;left:50%;top:50%;width:150vmax;height:150vmax;margin:-75vmax 0 0 -75vmax;border-radius:50%;pointer-events:none}" +
    ".gfmt-egg-sweep{background:conic-gradient(from 0deg,rgba(124,79,214,.38),rgba(124,79,214,0) 22%);animation:gfmt-egg-sweep 4s linear infinite}" +
    ".gfmt-egg-rings{width:90vmin;height:90vmin;margin:-45vmin 0 0 -45vmin;background:repeating-radial-gradient(circle,transparent 0 calc(15vmin - 1px),rgba(160,140,240,.2) calc(15vmin - 1px) 15vmin);" +
    "-webkit-mask:radial-gradient(circle,#000 calc(45vmin - 1px),transparent 45vmin);mask:radial-gradient(circle,#000 calc(45vmin - 1px),transparent 45vmin)}" +
    ".gfmt-egg-ring{position:absolute;width:44vmin;height:44vmin;border:2px solid #b79cff;border-radius:50%;pointer-events:none;transform:translate(-50%,-50%) scale(1);opacity:0;animation:gfmt-egg-ring 1.3s ease-out}" +
    ".gfmt-egg-pin{position:absolute;transform:translate(-50%,-100%);display:flex;flex-direction:column;align-items:center;gap:4px;pointer-events:none;animation:gfmt-egg-pop .35s cubic-bezier(.3,1.6,.6,1)}" +
    ".gfmt-egg-pin span{background:#fff;color:#262736;border-radius:999px;padding:5px 11px;font-weight:600;font-size:13px;white-space:nowrap;box-shadow:0 4px 10px rgba(0,0,0,.35)}" +
    ".gfmt-egg-pin i{font-style:normal;font-weight:500;color:#5b5f86}" +
    ".gfmt-egg-head{position:absolute;left:24px;right:24px;top:20px;display:flex;justify-content:space-between;align-items:flex-start;gap:16px;pointer-events:none}" +
    ".gfmt-egg-head b{display:block;font:700 22px Sora,system-ui,sans-serif}" +
    ".gfmt-egg-head small{color:#b9b4dc;font-size:14px}" +
    ".gfmt-egg-close{pointer-events:auto;font:600 13px Figtree,system-ui,sans-serif;color:#e8e6f6;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.25);border-radius:999px;padding:0 16px;min-height:36px;cursor:pointer}" +
    "@keyframes gfmt-egg-in{from{opacity:0}}" +
    "@keyframes gfmt-egg-sweep{to{transform:rotate(360deg)}}" +
    "@keyframes gfmt-egg-ring{from{transform:translate(-50%,-50%) scale(.05);opacity:1}to{transform:translate(-50%,-50%) scale(1);opacity:0}}" +
    "@keyframes gfmt-egg-pop{from{transform:translate(-50%,-100%) scale(.4);opacity:0}}" +
    "@media (prefers-reduced-motion:reduce){.gfmt-egg,.gfmt-egg-sweep,.gfmt-egg-pin{animation:none}.gfmt-egg{transition:none}.gfmt-egg-ring{display:none}}";

  var taps = 0, last = 0, open = null;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  }

  function start() {
    if (open) return;
    if (!document.getElementById("gfmt-egg-style")) {
      var style = el("style");
      style.id = "gfmt-egg-style";
      style.textContent = CSS;
      document.head.appendChild(style);
    }
    var root = el("div", "gfmt-egg");
    root.setAttribute("aria-hidden", "true");
    root.appendChild(el("div", "gfmt-egg-rings"));
    root.appendChild(el("div", "gfmt-egg-sweep"));
    var head = el("div", "gfmt-egg-head");
    var title = el("div");
    title.appendChild(el("b", null, "Find My\u2026 everything"));
    var status = el("small", null, "Tap anywhere to ping");
    title.appendChild(status);
    var close = el("button", "gfmt-egg-close", "Close \u00b7 Esc");
    close.type = "button";
    close.tabIndex = -1;
    head.appendChild(title);
    head.appendChild(close);
    root.appendChild(head);

    var found = {}, idle = null, timers = [];
    function later(fn, ms) { timers.push(setTimeout(fn, ms)); }
    function wait(ms) { clearTimeout(idle); idle = setTimeout(stop, ms); }
    function ping(x, y) {
      var ring = el("div", "gfmt-egg-ring");
      ring.style.left = x + "px";
      ring.style.top = y + "px";
      root.appendChild(ring);
      later(function () { ring.remove(); }, 1400);
      var reach = Math.min(innerWidth, innerHeight) * 0.22;
      ITEMS.forEach(function (it, i) {
        var ix = it[2] / 100 * innerWidth, iy = it[3] / 100 * innerHeight;
        if (found[i] || Math.hypot(ix - x, iy - y) > reach) return;
        found[i] = true;
        var pin = el("div", "gfmt-egg-pin");
        pin.style.left = it[2] + "%";
        pin.style.top = it[3] + "%";
        var label = el("span", null, it[0] + " ");
        label.appendChild(el("i", null, "\u00b7 " + it[1]));
        pin.appendChild(label);
        pin.insertAdjacentHTML("beforeend", '<svg width="22" height="26" viewBox="0 0 24 28"><path d="M12 27s-9-8-9-15a9 9 0 0 1 18 0c0 7-9 15-9 15z" fill="#7c4fd6" stroke="#fff" stroke-width="2"/><circle cx="12" cy="12" r="3.2" fill="#fff"/></svg>');
        root.appendChild(pin);
      });
      var n = Object.keys(found).length;
      status.textContent = n === ITEMS.length ? "Everything found. Except the other sock."
        : n + " of " + ITEMS.length + " found \u00b7 keep pinging";
      wait(IDLE_MS);
    }
    function onKey(e) { if (e.key === "Escape") stop(); }
    function stop() {
      if (open !== root) return;
      open = null;
      clearTimeout(idle);
      timers.forEach(clearTimeout);
      document.removeEventListener("keydown", onKey);
      root.classList.add("gfmt-egg-out");
      setTimeout(function () { root.remove(); }, matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 500);
    }
    root.addEventListener("click", function (e) {
      if (e.target === close) return stop();
      ping(e.clientX, e.clientY);
    });
    document.addEventListener("keydown", onKey);
    document.body.appendChild(root);
    open = root;
    // One ping by itself, on the keys, so people see what to do
    later(function () { ping(ITEMS[0][2] / 100 * innerWidth, ITEMS[0][3] / 100 * innerHeight); }, 900);
    wait(IDLE_MS * 2);
  }

  // A tap counts on any [data-egg] element. Once a run of taps has started, a link inside
  // (the commit link on the version) doesn't open on every tap.
  document.addEventListener("click", function (e) {
    var spot = e.target.closest && e.target.closest("[data-egg]");
    if (!spot) return;
    var now = Date.now();
    var running = now - last < GAP_MS;
    taps = running ? taps + 1 : 1;
    last = now;
    if (running && e.target.closest("a")) e.preventDefault();
    if (taps >= TAPS) {
      taps = 0;
      start();
    }
  });
})();
