// Comparison page: all Tier 1 sites on the same indicators. Reads data/derived/case_data.json.
(function () {
  const tbl = document.getElementById("cmp-table");
  if (!tbl) return;
  const base = tbl.dataset.base || "../data/derived/";
  const CATS = [
    ["student_housing", "Housing"], ["eateries", "Food"], ["stationery_photocopy", "Print"],
    ["libraries_reading_rooms", "Library"], ["coaching", "Coaching"], ["transit_stops", "Transit"],
    ["landuse_residential_pct", "Resid. %"], ["landuse_commercial_pct", "Comm. %"],
  ];
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const $ = (id) => document.getElementById(id);
  let sites = [], sortKey = "name", sortDir = 1;

  function founded(s) {
    const checked = s.institutions.filter((i) => i.founded).map((i) => +String(i.founded).slice(0, 4)).filter(Boolean);
    if (checked.length) return { year: Math.min(...checked), checked: true };
    const wd = s.institutions.filter((i) => i.wikidata_inception).map((i) => +i.wikidata_inception).filter(Boolean);
    return wd.length ? { year: Math.min(...wd), checked: false } : { year: null, checked: false };
  }
  function avg(s, r, k) {
    const v = s.anchors.map((a) => ((a.counts || {})[r] || {})[k]).filter((x) => x !== null && x !== undefined);
    if (!v.length) return null;
    const m = v.reduce((p, c) => p + c, 0) / v.length;
    return k.endsWith("_pct") ? Math.round(m * 10) / 10 : Math.round(m);
  }
  // Change over time (from scripts/change_over_time.py): [key, measure, year]
  const CHG = [["b1990", "built_pct", 1990], ["b2020", "built_pct", 2020], ["l2000", "light_mean", 2000], ["l2024", "light_mean", 2024]];
  function chg(s, r, measure, year) {
    const rr = measure === "light_mean" && +r < 1000 ? "1000" : String(r);
    const v = s.anchors.map((a) => (((a.change || {})[measure] || {})[rr] || {})[year]).filter((x) => x !== null && x !== undefined);
    if (!v.length) return null;
    return Math.round((v.reduce((p, c) => p + c, 0) / v.length) * 10) / 10;
  }
  function val(s, k) {
    const r = $("cmp-radius").value;
    if (k === "founded") return founded(s).year ?? 9999;
    if (k === "points") return s.anchors.filter((a) => a.checked).length;
    if (CATS.some((c) => c[0] === k)) { const v = avg(s, r, k); return v === null ? -1 : v; }
    const ch = CHG.find((c) => c[0] === k);
    if (ch) { const v = chg(s, r, ch[1], ch[2]); return v === null ? -1 : v; }
    return String(s[k] || "").toLowerCase();
  }
  function render() {
    const r = $("cmp-radius").value, c = $("cmp-country").value, kind = $("cmp-kind").value;
    const city = $("cmp-city").value, itype = $("cmp-itype").value;
    const from = parseInt($("cmp-from").value, 10), to = parseInt($("cmp-to").value, 10);
    const q = $("cmp-search").value.trim().toLowerCase();
    const rows = sites.filter((s) => {
      if (c && s.country !== c) return false;
      if (city && s.city !== city) return false;
      if (kind && s.kind !== kind) return false;
      if (itype && !s.institutions.some((i) => i.type === itype)) return false;
      if (q && !(s.name + " " + s.city + " " + s.institutions.map((i) => i.institution).join(" ")).toLowerCase().includes(q)) return false;
      if (!isNaN(from) || !isNaN(to)) {
        const y = founded(s).year;
        if (!y || (!isNaN(from) && y < from) || (!isNaN(to) && y > to)) return false;
      }
      return true;
    });
    rows.sort((a, b) => { const x = val(a, sortKey), y = val(b, sortKey); return x < y ? -sortDir : x > y ? sortDir : 0; });
    tbl.querySelector("tbody").innerHTML = rows.map((s) => {
      const f = founded(s);
      const name = s.case_page ? `<a href="../${esc(s.case_page)}">${esc(s.name)}</a>` : esc(s.name);
      const nChecked = s.anchors.filter((a) => a.checked).length;
      const cells = CATS.map(([k]) => { const v = avg(s, r, k); return `<td>${v === null ? "–" : v}</td>`; }).join("") +
        CHG.map(([, m, y]) => { const v = chg(s, r, m, y); return `<td>${v === null ? "–" : v}</td>`; }).join("");
      return `<tr><td>${name}</td><td>${esc(s.city)}</td><td>${esc(s.country)}</td><td>${esc(s.kind)}</td>` +
        `<td>${f.year ? esc(f.year) + (f.checked ? "" : '<sup title="From Wikidata, unchecked">*</sup>') : "–"}</td>` +
        `<td>${nChecked}/${s.anchors.length}</td>${cells}</tr>`;
    }).join("") || '<tr><td colspan="18">Nothing matches these filters.</td></tr>';
    $("cmp-count").textContent = `${rows.length} of ${sites.length} sites`;
    tbl.querySelectorAll("th").forEach((th) => th.setAttribute("aria-sort", th.dataset.k === sortKey ? (sortDir > 0 ? "ascending" : "descending") : "none"));
  }
  function fill(sel, vals) { [...new Set(vals)].sort().forEach((v) => { const o = document.createElement("option"); o.value = v; o.textContent = v; sel.appendChild(o); }); }

  fetch(base + "case_data.json", { cache: "no-store" }).then((r) => r.json()).then((d) => {
    sites = d.sites || [];
    const osm = d.osm || {};
    $("cmp-dates").textContent = Object.keys(osm).length
      ? "OpenStreetMap data: " + Object.entries(osm).map(([c, m]) => `${c} as of ${String(m.osm_snapshot).slice(0, 10)}`).join("; ") + "."
      : "";
    fill($("cmp-country"), sites.map((s) => s.country));
    fill($("cmp-kind"), sites.map((s) => s.kind));
    fill($("cmp-city"), sites.map((s) => s.city));
    fill($("cmp-itype"), sites.flatMap((s) => s.institutions.map((i) => i.type)).filter(Boolean));
    ["cmp-radius", "cmp-country", "cmp-city", "cmp-kind", "cmp-itype", "cmp-from", "cmp-to", "cmp-search"].forEach((id) => $(id).addEventListener("input", render));
    tbl.querySelectorAll("th").forEach((th) => th.addEventListener("click", () => {
      if (sortKey === th.dataset.k) sortDir = -sortDir; else { sortKey = th.dataset.k; sortDir = ["name", "city", "country", "kind", "founded"].includes(sortKey) ? 1 : -1; }
      render();
    }));
    render();
  }).catch(() => { tbl.querySelector("tbody").innerHTML = '<tr><td colspan="18">The site data could not be loaded.</td></tr>'; });
})();
