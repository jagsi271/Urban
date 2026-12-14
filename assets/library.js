// Library table: reads data/derived/literature.json and the two meta files. No build step.
(function () {
  const base = "../data/derived/";
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const safeUrl = (u) => (/^https:\/\//i.test(u || "") ? u : "");
  const getJSON = (f) => fetch(base + f, { cache: "no-store" }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
  const when = (iso) => { try { return new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }); } catch (e) { return iso; } };

  let items = [], sortKey = "year", sortDir = -1;

  function authorsText(i) {
    const a = i.authors || [];
    return a.length > 3 ? a.slice(0, 3).join("; ") + " et al." : a.join("; ");
  }
  function row(i) {
    const doi = i.doi || i.doi_found;
    const link = safeUrl(doi ? "https://doi.org/" + doi : i.url);
    const title = link ? `<a href="${esc(link)}" target="_blank" rel="noopener">${esc(i.title)}</a>` : esc(i.title);
    const check = i.verified
      ? `<span title="${esc(i.verify_note || "")}">✓ ${esc(i.verified_by || "")}</span>`
      : `<span class="badge-unverified" title="${esc(i.verify_note || "")}">unverified</span> <small>${esc(i.verify_note || "")}</small>`;
    const note = i.has_note ? `<a href="notes/${encodeURIComponent(i.key)}.html">note</a>` : "";
    return `<tr><td>${esc(i.year || "")}</td><td>${title}<br><small>${esc((i.tags || []).join(", "))}</small></td><td>${esc(authorsText(i))}</td><td>${esc(i.container || "")}</td><td>${check}</td><td>${note}</td></tr>`;
  }
  function val(i, k) {
    if (k === "authors") return authorsText(i).toLowerCase();
    if (k === "check") return i.verified ? 1 : 0;
    if (k === "note") return i.has_note ? 1 : 0;
    if (k === "year") return i.year || 0;
    return String(i[k] || "").toLowerCase();
  }
  function render() {
    const q = $("l-search").value.trim().toLowerCase();
    const tag = $("l-tag").value, type = $("l-type").value, chk = $("l-check").value;
    const rows = items.filter((i) =>
      (!q || [i.title, authorsText(i), i.container].join(" ").toLowerCase().includes(q)) &&
      (!tag || (i.tags || []).includes(tag)) &&
      (!type || i.item_type === type) &&
      (!chk || (chk === "yes") === !!i.verified));
    rows.sort((a, b) => { const x = val(a, sortKey), y = val(b, sortKey); return x < y ? -sortDir : x > y ? sortDir : 0; });
    $("lib-table").querySelector("tbody").innerHTML = rows.map(row).join("") ||
      `<tr><td colspan="6">${items.length ? "Nothing matches these filters." : "No entries yet."}</td></tr>`;
    document.querySelectorAll("#lib-table th").forEach((th) => th.setAttribute("aria-sort", th.dataset.k === sortKey ? (sortDir > 0 ? "ascending" : "descending") : "none"));
  }
  function fill(sel, values) {
    [...new Set(values)].filter(Boolean).sort((a, b) => a.localeCompare(b)).forEach((v) => {
      const o = document.createElement("option"); o.value = v; o.textContent = v; sel.appendChild(o);
    });
  }

  Promise.all([getJSON("literature.json"), getJSON("literature_meta.json"), getJSON("seed_meta.json")]).then(([lib, meta, seed]) => {
    items = Array.isArray(lib) ? lib : [];
    const st = $("lib-status");
    if (!meta || meta.status !== "synced") {
      st.innerHTML = "<strong>Zotero is not connected yet.</strong> Add the repository secrets <code>ZOTERO_API_KEY</code> and " +
        "<code>ZOTERO_USER_ID</code> (README, “Connecting Zotero”), and the library appears here after the next daily run." +
        (meta && meta.last_run ? ` Last checked ${esc(when(meta.last_run))}.` : "");
    } else {
      const unv = items.filter((i) => !i.verified).length;
      st.innerHTML = `${items.length} entries, last synced ${esc(when(meta.last_run))}. ` +
        (unv ? `<span class="badge-unverified">${unv} unverified</span>` : "All verified.");
    }
    fill($("l-tag"), items.flatMap((i) => i.tags || []));
    fill($("l-type"), items.map((i) => i.item_type));
    ["l-search", "l-tag", "l-type", "l-check"].forEach((id) => $(id).addEventListener("input", render));
    document.querySelectorAll("#lib-table th").forEach((th) => th.addEventListener("click", () => {
      if (sortKey === th.dataset.k) sortDir = -sortDir; else { sortKey = th.dataset.k; sortDir = th.dataset.k === "year" ? -1 : 1; }
      render();
    }));
    render();
    const ss = $("seed-status");
    ss.innerHTML = seed && seed.verified
      ? `<strong>${seed.verified} works</strong> passed the check out of ${seed.candidates} candidates (checked ${esc(when(seed.checked))}).`
      : "The seed list has not been built yet.";
  });
})();
