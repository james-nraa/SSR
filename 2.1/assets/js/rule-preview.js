/* Rule preview: hovering (or tapping) a rule reference shows the rule it points to.
   A reference is any link the build adds with class "rule-ref" (tools/linkrefs.py).
   The preview shows the rule and its sub-rules; for a section heading (e.g. 4.7) it shows
   the start of the section. "Open" goes to the rule itself. */
(function () {
  "use strict";
  var pages = {};          // page URL -> Promise<Document>
  var panel, current, showTimer, hideTimer;
  var MAX_BLOCKS = 8;

  function pageDoc(url) {
    var key = url.split("#")[0];
    if (key === location.href.split("#")[0]) return Promise.resolve(document);
    if (!pages[key]) {
      pages[key] = fetch(key).then(function (r) {
        if (!r.ok) throw new Error(r.status);
        return r.text();
      }).then(function (t) {
        return new DOMParser().parseFromString(t, "text/html");
      });
    }
    return pages[key];
  }

  function ruleNumOf(el) {
    var a = el && el.querySelector && el.querySelector(":scope > a.rule-num");
    return a ? a.id : null;
  }

  /* Collect the blocks that make up a rule: its paragraph and the sub-rules that follow. */
  function extract(doc, id) {
    var target = doc.getElementById(id);
    if (!target) return null;
    var blocks = [];
    var heading = /^H[1-6]$/.test(target.tagName) ? target : null;
    if (heading) {
      var level = +heading.tagName[1];
      blocks.push(heading);
      for (var n = heading.nextElementSibling; n && blocks.length < MAX_BLOCKS; n = n.nextElementSibling) {
        if (/^H[1-6]$/.test(n.tagName) && +n.tagName[1] <= level) break;
        blocks.push(n);
      }
      return { blocks: blocks, more: true };
    }
    var start = target.closest("p, li, td, div.admonition") || target.parentElement;
    blocks.push(start);
    var prefix = id + ".";
    for (var m = start.nextElementSibling; m; m = m.nextElementSibling) {
      var num = ruleNumOf(m);
      if (num && num.indexOf(prefix) === 0) { blocks.push(m); continue; }
      if (!num && (m.tagName === "TABLE" || m.tagName === "UL" || m.tagName === "OL" || m.classList.contains("admonition") || m.classList.contains("md-typeset__scrollwrap"))) { blocks.push(m); continue; }
      break;
    }
    var more = blocks.length > MAX_BLOCKS;
    return { blocks: blocks.slice(0, MAX_BLOCKS), more: more };
  }

  function absolutise(node, base) {
    node.querySelectorAll("a[href]").forEach(function (a) {
      a.href = new URL(a.getAttribute("href"), base).href;
    });
    node.querySelectorAll("img[src]").forEach(function (i) {
      i.src = new URL(i.getAttribute("src"), base).href;
    });
    node.querySelectorAll("[id]").forEach(function (e) { e.removeAttribute("id"); });
    node.querySelectorAll(".headerlink").forEach(function (e) { e.remove(); });
  }

  function ensurePanel() {
    if (panel) return panel;
    panel = document.createElement("div");
    panel.className = "rule-preview md-typeset";
    panel.setAttribute("role", "dialog");
    panel.hidden = true;
    panel.addEventListener("mouseenter", function () { clearTimeout(hideTimer); });
    panel.addEventListener("mouseleave", scheduleHide);
    document.body.appendChild(panel);
    return panel;
  }

  function place(link) {
    var r = link.getBoundingClientRect();
    var p = panel, gap = 8;
    p.style.left = "0px"; p.style.top = "0px";
    var w = p.offsetWidth, h = p.offsetHeight;
    var left = Math.min(Math.max(8, r.left + window.scrollX - 24), window.scrollX + document.documentElement.clientWidth - w - 8);
    var below = r.bottom + gap + h <= window.innerHeight;
    var top = below ? r.bottom + window.scrollY + gap : r.top + window.scrollY - h - gap;
    p.style.left = left + "px";
    p.style.top = Math.max(window.scrollY + 8, top) + "px";
  }

  function show(link) {
    current = link;
    var url = link.href, id = decodeURIComponent((url.split("#")[1] || ""));
    var label = link.getAttribute("title") || link.textContent.trim();
    ensurePanel();
    panel.innerHTML = '<div class="rule-preview__head"><span>' + escapeHtml(label) + '</span>' +
      '<a class="rule-preview__open" href="' + url + '">Open ›</a></div><div class="rule-preview__body">Loading…</div>';
    panel.hidden = false;
    place(link);
    pageDoc(url).then(function (doc) {
      if (current !== link) return;
      var body = panel.querySelector(".rule-preview__body");
      var title = doc.querySelector("article h1");
      var where = title && doc !== document ? title.textContent.replace("¶", "").trim() : "";
      var frag = document.createElement("div");
      if (!id) {
        // a chapter or appendix: show its opening section
        var first = doc.querySelector("article h2");
        var got = first && first.id ? extract(doc, first.id) : null;
        if (got) got.blocks.forEach(function (b) { frag.appendChild(b.cloneNode(true)); });
      } else {
        var res = extract(doc, id);
        if (!res) { body.textContent = "Rule not found."; return; }
        res.blocks.forEach(function (b) { frag.appendChild(b.cloneNode(true)); });
        if (res.more) frag.insertAdjacentHTML("beforeend", '<p class="rule-preview__more"><a href="' + url + '">Continue reading ›</a></p>');
      }
      absolutise(frag, url);
      body.innerHTML = "";
      if (where) body.insertAdjacentHTML("beforeend", '<div class="rule-preview__where">' + escapeHtml(where) + "</div>");
      body.appendChild(frag);
      place(link);
    }).catch(function () {
      if (current === link) panel.querySelector(".rule-preview__body").textContent = "Preview unavailable — click to open the rule.";
    });
  }

  function hide() { if (panel) panel.hidden = true; current = null; }
  function scheduleHide() { clearTimeout(showTimer); clearTimeout(hideTimer); hideTimer = setTimeout(hide, 250); }
  function escapeHtml(s) { return s.replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

  var lastPointer = window.matchMedia && matchMedia("(hover: none)").matches ? "touch" : "mouse";

  function refFrom(e) { return e.target.closest && e.target.closest("a.rule-ref"); }

  document.addEventListener("mouseover", function (e) {
    if (lastPointer === "touch") return;  // touch screens preview on tap instead
    var a = refFrom(e);
    if (!a || a.closest(".rule-preview")) return;
    clearTimeout(hideTimer); clearTimeout(showTimer);
    showTimer = setTimeout(function () { show(a); }, 300);
  });
  document.addEventListener("mouseout", function (e) {
    if (lastPointer === "touch") return;
    var a = refFrom(e);
    if (a && !(e.relatedTarget && panel && panel.contains(e.relatedTarget))) scheduleHide();
  });
  document.addEventListener("focusin", function (e) { if (lastPointer === "touch" || e.target.matches(":hover")) return; var a = refFrom(e); if (a) show(a); });  // keyboard (Tab) users
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") hide(); });

  /* Touch: first tap previews, a second tap (or "Open") follows the link. */
  document.addEventListener("pointerdown", function (e) { if (e.pointerType) lastPointer = e.pointerType; }, true);
  document.addEventListener("mousemove", function (e) { if (!e.sourceCapabilities || !e.sourceCapabilities.firesTouchEvents) { if (lastPointer === "touch" && !matchMedia("(hover: none)").matches) lastPointer = "mouse"; } }, true);
  var shownAtTap = null;  // the reference whose preview was already open when this tap began
  function noteTap(e) {
    var a = refFrom(e);
    shownAtTap = a && panel && !panel.hidden && current === a ? a : null;
  }
  document.addEventListener("touchstart", function (e) { lastPointer = "touch"; noteTap(e); }, { capture: true, passive: true });
  document.addEventListener("pointerdown", function (e) { if (e.pointerType === "touch") noteTap(e); }, true);
  document.addEventListener("click", function (e) {
    var a = refFrom(e);
    if (a && !a.closest(".rule-preview") && lastPointer === "touch" && shownAtTap !== a) {
      e.preventDefault(); show(a); return;
    }
    if (panel && !panel.hidden && !panel.contains(e.target) && !a) hide();
  });
  window.addEventListener("resize", function () { if (lastPointer !== "touch") hide(); });
})();
