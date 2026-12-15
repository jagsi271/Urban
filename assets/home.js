/* Home dashboard. Reads data/derived/dashboard.json (built on publish) and this browser's
   localStorage (pins, recently opened, notes, reading list). */
(function () {
  const $ = id => document.getElementById(id);
  const get = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch (e) { return d; } };
  const put = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} };
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const ago = t => { const m = Math.round((Date.now() - t) / 60000); if (m < 60) return m <= 1 ? "just now" : m + " min ago";
    const h = Math.round(m / 60); if (h < 24) return h + " h ago"; const d = Math.round(h / 24); return d === 1 ? "yesterday" : d + " days ago"; };
  const nice = d => { const x = new Date(d + "T00:00:00"); return isNaN(x) ? d : x.toLocaleDateString(undefined, { day: "numeric", month: "short" }); };

  // Search button opens Quarto's search overlay
  $("ws-search")?.addEventListener("click", () => {
    const b = document.querySelector(".aa-DetachedSearchButton, #quarto-search button, #quarto-search .aa-Autocomplete");
    if (b) b.click(); else window.dispatchEvent(new KeyboardEvent("keydown", { key: "/" }));
  });

  // Pins and recently opened
  function list(el, rows, removable, key) {
    if (!el) return;
    if (el.dataset.empty == null) el.dataset.empty = el.innerHTML;
    if (!rows.length) { el.innerHTML = el.dataset.empty; return; }
    el.innerHTML = '<ul class="ws-list">' + rows.map((r, i) =>
      `<li><a href="${esc(r.u)}">${esc(r.t)}</a>${r.s ? `<span class="ws-tag">${esc(r.s)}</span>` : ""}` +
      `<span class="ws-meta">${r.d ? ago(r.d) : ""}</span>` +
      (removable ? `<button type="button" title="Remove" data-i="${i}">✕</button>` : "") + "</li>").join("") + "</ul>";
    if (removable) el.querySelectorAll("button").forEach(b => b.addEventListener("click", () => {
      const all = get(key, []); all.splice(+b.dataset.i, 1); put(key, all); renderLocal();
    }));
  }

  // Quick notes
  const notes = $("ws-notes"), state = $("ws-notes-state");
  if (notes) {
    let t;
    notes.addEventListener("input", () => { state.textContent = "Saving…"; clearTimeout(t);
      t = setTimeout(() => { localStorage.setItem("cc-notes", notes.value); localStorage.setItem("cc-notes-at", Date.now()); state.textContent = "Saved"; }, 400); });
    $("ws-notes-dl").addEventListener("click", () => {
      const blob = new Blob([`# Quick notes, ${new Date().toISOString().slice(0, 10)}\n\n${notes.value}\n`], { type: "text/markdown" });
      const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "quick-notes.md"; a.click();
    });
    const lbl = $("ws-notes-where");
    if (lbl && localStorage.getItem("cc-sync-token")) lbl.textContent = "synced, public";
    const pl = $("ws-pins-where");
    if (pl && localStorage.getItem("cc-sync-token")) pl.textContent = "synced";
  }

  // Everything kept in this browser; drawn again when another device's changes arrive
  function renderLocal() {
    list($("ws-pins"), get("cc-pins", []), true, "cc-pins");
    list($("ws-recent"), get("cc-recent", []).slice(0, 8), false);
    if (notes && document.activeElement !== notes) {
      notes.value = localStorage.getItem("cc-notes") || "";
      const at = +localStorage.getItem("cc-notes-at"); if (at) state.textContent = "Saved " + ago(at);
    }
    const box = $("ws-reading"); if (!box) return;
    if (box.dataset.empty == null) box.dataset.empty = box.innerHTML;
    const rl = Object.values(get("cc-reading", {}));
    if (!rl.length) { box.innerHTML = box.dataset.empty; return; }
    const n = s => rl.filter(x => x.s === s).length;
    const total = rl.length, done = n("read");
    const now = rl.filter(x => x.s === "reading").concat(rl.filter(x => x.s === "to-read")).slice(0, 5);
    box.innerHTML =
      `<div style="font-size:.9rem">${n("to-read")} to read · ${n("reading")} reading · ${done} read</div>` +
      `<div class="ws-bar"><i style="width:${Math.round(100 * done / total)}%"></i></div>` +
      (now.length ? '<ul class="ws-list">' + now.map(x => `<li><a href="${esc(x.u)}">${esc(x.t.slice(0, 90))}${x.t.length > 90 ? "…" : ""}</a><span class="ws-tag">${x.s === "reading" ? "Reading" : "To read"}</span></li>`).join("") + "</ul>" : "") +
      '<p style="margin:.4rem 0 0;font-size:.85rem"><a href="literature/readings.html">Open the readings page</a></p>';
  }
  renderLocal();
  window.addEventListener("cc-sync-pulled", renderLocal);

  // Data built on publish
  fetch("data/derived/dashboard.json", { cache: "no-cache" }).then(r => r.json()).then(d => {
    const c = d.counts || {};
    const stats = [
      [c.sites, "study sites", "atlas/index.html"], [c.cases, "case pages", "cases/index.html"],
      [(c.seed_verified || 0) + (c.readings_added || 0), "checked works", "literature/readings.html"],
      [c.documents, "policy docs and theses", "literature/readings.html#policy-law-theses-and-reports"],
      [c.datasets, "datasets", "data-catalogue/index.html"], [c.glossary, "glossary terms", "glossary/index.html"],
      [c.methods, "field instruments", "methods/index.html"]];
    $("ws-stats").innerHTML = stats.filter(s => s[0] != null).map(([n, l, u]) =>
      `<a class="ws-stat" href="${u}"><b>${n}</b><span>${l}</span></a>`).join("");

    const r = d.radar || {};
    $("ws-radar-date").textContent = r.date ? nice(r.date) + (r.description ? " · " + r.description : "") : "";
    $("ws-radar").innerHTML = (r.items || []).length ? '<ul class="ws-list">' + r.items.slice(0, 6).map(x =>
      `<li><a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.title)}</a><span class="ws-tag">${esc(x.search)}</span></li>`).join("") +
      `</ul><p style="margin:.4rem 0 0;font-size:.85rem"><a href="${esc(r.page)}">Whole digest</a> · not yet read or checked</p>` : '<p class="ws-empty">No digest yet.</p>';

    $("ws-updated").innerHTML = (d.recent || []).length ? '<ul class="ws-list">' + d.recent.slice(0, 8).map(x =>
      `<li><a href="${esc(x.url)}">${esc(x.title)}</a><span class="ws-tag">${esc(x.section)}</span><span class="ws-meta">${nice(x.date)}</span></li>`).join("") + "</ul>" : '<p class="ws-empty">Nothing yet.</p>';

    $("ws-review").innerHTML = (d.review || []).length ? '<ul class="ws-list">' + d.review.map(x =>
      `<li><a href="${esc(x.url)}">${esc(x.title)}</a><span class="ws-meta">${x.count} page${x.count === 1 ? "" : "s"}</span></li>`).join("") +
      '</ul><p style="margin:.4rem 0 0;font-size:.8rem;opacity:.7">Drafts written for you to check, marked “needs your review”.</p>' : '<p class="ws-empty">Nothing waiting.</p>';
    $("ws-built").textContent = "Data built " + (d.built || "");
  }).catch(() => { ["ws-radar", "ws-updated", "ws-review"].forEach(id => { $(id).innerHTML = '<p class="ws-empty">Could not load.</p>'; }); });
})();
