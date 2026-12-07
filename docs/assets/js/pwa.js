/* Install as an app, and offline use (see tools/pwa_hook.py).
   Registers the service worker for this version and tells the reader:
   - "Saved for offline use" the first time the rules are saved on the device;
   - "Rules updated" when a newer copy of this version has been downloaded;
   - "Offline" (with the date of the saved copy) while there is no connection. */
(function () {
  "use strict";
  if (!("serviceWorker" in navigator)) return;
  var manifest = document.querySelector('link[rel="manifest"]');
  if (!manifest) return;
  var root = new URL(".", manifest.href);
  var built = null;

  function fmt(iso) {
    try {
      return new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
    } catch (e) { return iso; }
  }

  function note(text, action) {
    var el = document.querySelector(".ssr-pwa-note");
    if (!el) {
      el = document.createElement("div");
      el.className = "ssr-pwa-note";
      el.setAttribute("role", "status");
      document.body.appendChild(el);
    }
    el.innerHTML = "";
    var span = document.createElement("span");
    span.textContent = text;
    el.appendChild(span);
    if (action) {
      var b = document.createElement("button");
      b.textContent = action.label;
      b.addEventListener("click", action.run);
      el.appendChild(b);
    }
    var close = document.createElement("button");
    close.className = "ssr-pwa-note__close";
    close.setAttribute("aria-label", "Dismiss");
    close.textContent = "×";
    close.addEventListener("click", function () { el.remove(); });
    el.appendChild(close);
    return el;
  }

  function offlineState() {
    var bar = document.querySelector(".ssr-offline");
    if (navigator.onLine) { if (bar) bar.remove(); return; }
    if (!bar) {
      bar = document.createElement("div");
      bar.className = "ssr-offline";
      var header = document.querySelector(".md-header");
      (header ? header.parentNode : document.body).insertBefore(bar, header ? header.nextSibling : document.body.firstChild);
    }
    bar.textContent = "Offline — showing the rules saved on this device" + (built ? " (saved " + fmt(built) + ")" : "") + ".";
  }

  navigator.serviceWorker.addEventListener("message", function (e) {
    var d = e.data || {};
    if (d.built) built = d.built;
    if (d.type === "saved") {
      var n = note("Saved for offline use: these rules will open without a signal.");
      setTimeout(function () { n.remove(); }, 6000);
    } else if (d.type === "updated") {
      note("Rules updated.", { label: "Reload", run: function () { location.reload(); } });
    }
    offlineState();
  });

  window.addEventListener("load", function () {
    navigator.serviceWorker.register(new URL("sw.js", root).href, { scope: root.href }).then(function (reg) {
      if (reg.active) reg.active.postMessage("status");
    }).catch(function () { /* not served over https, or blocked: the site still works online */ });
  });
  window.addEventListener("online", offlineState);
  window.addEventListener("offline", offlineState);
  offlineState();
})();
