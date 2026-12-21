// Loaded first on every page of the website's demo (scripts/media/demo.mjs builds it): the web UI as
// static files, answered from requests saved while the app ran in demo mode. Reads come from those
// files; anything that would change something, or talk to Google, says it's not in the demo.
(function () {
  "use strict";
  var SAVED = {{SAVED}};
  var PAGES = {{PAGES}};
  var BUILT = {{BUILT}};
  // The demo's folder: where this script is
  var root = document.currentScript.src.replace(/[^/]*$/, "");

  // The clock stands still at the moment the demo was built, so "9m ago" and the dates agree
  var shift = BUILT - Date.now();
  var RealDate = Date;
  function DemoDate() {
    var args = Array.prototype.slice.call(arguments);
    if (!(this instanceof DemoDate)) return new RealDate(RealDate.now() + shift).toString();
    return args.length ? new (Function.prototype.bind.apply(RealDate, [null].concat(args)))() : new RealDate(RealDate.now() + shift);
  }
  DemoDate.prototype = RealDate.prototype;
  DemoDate.now = function () { return RealDate.now() + shift; };
  DemoDate.parse = RealDate.parse;
  DemoDate.UTC = RealDate.UTC;
  window.Date = DemoDate;

  // The "no admin password" banner is true of a demo, not of the product
  try { localStorage.setItem("gfmt-auth-banner-dismissed", "1"); } catch (e) { /* private mode */ }

  function saved(url) {
    var u = new URL(url, location.origin);
    var hit = SAVED[u.pathname + u.search] || SAVED[u.pathname];
    if (hit && typeof hit === "object") {
      // A fragment the server renders by a cookie, like Cards or Table on Devices
      var m = document.cookie.match(new RegExp("(?:^|; )" + hit.cookie + "=([^;]*)"));
      hit = hit[(m && m[1]) || hit.fallback];
    }
    return hit ? root + hit : null;
  }
  function own(url) {
    return typeof url === "string" && url.charAt(0) === "/" && url.charAt(1) !== "/" && url.indexOf("/static/") !== 0;
  }

  // Only what the visitor just did gets an answer; what pages ask for by themselves stops quietly
  var lastAct = 0;
  ["pointerdown", "keydown"].forEach(function (type) {
    addEventListener(type, function () { lastAct = RealDate.now(); }, true);
  });
  var toastEl = null, toastTimer = null;
  function toast() {
    if (!document.body || RealDate.now() - lastAct > 1500) return;
    if (!toastEl) {
      toastEl = document.createElement("div");
      toastEl.setAttribute("role", "status");
      toastEl.style.cssText = "position:fixed;left:50%;bottom:72px;transform:translateX(-50%);z-index:2147483001;max-width:calc(100% - 32px);" +
        "background:#262736;color:#fff;border-radius:12px;padding:12px 18px;font:500 15px/1.4 Figtree,system-ui,sans-serif;box-shadow:0 8px 24px rgba(0,0,0,.3);transition:opacity .3s";
      document.body.appendChild(toastEl);
    }
    toastEl.textContent = "Not in the demo: this would talk to Google or change something. Install it to try it for real.";
    toastEl.style.opacity = "1";
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.style.opacity = "0"; }, 3500);
  }

  // htmx: saved reads go to their file, everything else stops here
  document.addEventListener("htmx:configRequest", function (e) {
    var d = e.detail, file = d.verb === "get" && saved(d.path);
    if (file) d.path = file;
    else d.headers["X-Demo-Blocked"] = "1";
  });
  document.addEventListener("htmx:beforeRequest", function (e) {
    var config = e.detail.requestConfig;
    if (!config || !config.headers || !config.headers["X-Demo-Blocked"]) return;
    e.preventDefault();
    toast();
  });

  var realFetch = window.fetch;
  window.fetch = function (input, init) {
    var url = typeof input === "string" ? input : input && input.url;
    if (!own(url)) return realFetch.apply(this, arguments);
    var method = ((init && init.method) || (input && input.method) || "GET").toUpperCase();
    var file = method === "GET" && saved(url);
    if (file) return realFetch(file);
    toast();
    return Promise.resolve(new Response(JSON.stringify({detail: "Not in the demo"}), {status: 403, headers: {"Content-Type": "application/json"}}));
  };

  // Links to the app's pages go to their copy; links to anything else the server would answer stop
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a[href]");
    if (!a || a.target === "_blank") return;
    var href = a.getAttribute("href");
    if (!own(href)) return;
    e.preventDefault();
    var u = new URL(href, location.origin);
    if (u.pathname in PAGES) location.href = root + PAGES[u.pathname] + u.hash;
    else toast();
  }, true);
  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (form.hasAttribute("hx-post") || form.hasAttribute("hx-get") || form.hasAttribute("hx-put")) return;
    e.preventDefault();
    toast();
  }, true);

  // A way back, and a word on what this is
  document.addEventListener("DOMContentLoaded", function () {
    var note = document.createElement("a");
    note.href = root + "../";
    note.textContent = "Demo \u00b7 back to the website";
    note.title = "Made-up devices; nothing here talks to Google or is saved";
    note.style.cssText = "position:fixed;right:16px;bottom:16px;z-index:2147483000;background:#7c4fd6;color:#fff;border-radius:999px;" +
      "padding:10px 16px;font:600 14px Figtree,system-ui,sans-serif;text-decoration:none;box-shadow:0 6px 18px rgba(60,30,120,.35)";
    document.body.appendChild(note);
  });
})();
