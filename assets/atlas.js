// Atlas map and comparison table.
// Loads (all paths relative, so the site works on any host):
//   data/derived/sites.geojson    study sites, built from config/sites.yaml
//   data/derived/atlas_counts.csv OpenStreetMap counts per point and ring (scripts/osm_atlas.py)
//   data/derived/atlas_meta.json  pull dates and sources
//   data/derived/tier2_<CC>.csv   institutions from Wikidata, one file per country (scripts/tier2_wikidata.py)
//   data/derived/change_over_time.csv  built-up area and night lights per ring and year (scripts/change_over_time.py)
(function () {
  const mapEl = document.getElementById("atlas-map");
  if (!mapEl || typeof L === "undefined") return;
  const base = mapEl.dataset.base || "../data/derived/";
  const RINGS = [500, 1000, 2000];
  const COLORS = { 1: "#2563eb", 2: "#64748b", inst: "#0f766e" };
  const CATS = [
    ["student_housing", "Housing", "PGs, hostels and student housing"],
    ["eateries", "Food", "Eateries and cafés"],
    ["stationery_photocopy", "Print", "Stationery and photocopy shops"],
    ["libraries_reading_rooms", "Library", "Libraries and reading rooms"],
    ["coaching", "Coaching", "Coaching centres"],
    ["transit_stops", "Transit", "Transit stops"],
    ["landuse_residential_pct", "Resid. %", "Share of ring mapped as residential land use"],
    ["landuse_commercial_pct", "Comm. %", "Share of ring mapped as commercial or retail land use"],
  ];
  const MAX_ROWS = 300;

  const map = L.map(mapEl, { worldCopyJump: true }).setView([22.5, 79], 4);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);
  const canvas = L.canvas({ padding: 0.3 });
  const ringLayer = L.layerGroup().addTo(map);
  const layers = { 1: L.layerGroup().addTo(map), 2: L.layerGroup().addTo(map), inst: L.layerGroup() };
  const layerControl = L.control
    .layers(null, {
      "Tier 1 case-study sites": layers[1],
      "Tier 2 sites from sites.yaml": layers[2],
      "Tier 2: Indian institutions (Wikidata, AISHE-coded)": layers.inst,
    }, { collapsed: window.innerWidth < 700 })
    .addTo(map);
  L.control.scale({ metric: true, imperial: false }).addTo(map);

  const esc = (s) =>
    String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  // Small CSV parser that handles quoted fields.
  function parseCSV(text) {
    const rows = [];
    let row = [], f = "", q = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (q) {
        if (c === '"' && text[i + 1] === '"') { f += '"'; i++; }
        else if (c === '"') q = false;
        else f += c;
      } else if (c === '"') q = true;
      else if (c === ",") { row.push(f); f = ""; }
      else if (c === "\n" || c === "\r") {
        if (c === "\r" && text[i + 1] === "\n") i++;
        row.push(f); f = "";
        if (row.length > 1 || row[0] !== "") rows.push(row);
        row = [];
      } else f += c;
    }
    if (f !== "" || row.length) { row.push(f); rows.push(row); }
    const head = rows.shift() || [];
    return rows.map((r) => Object.fromEntries(head.map((h, i) => [h, r[i] ?? ""])));
  }
  const getText = (u) => fetch(u).then((r) => (r.ok ? r.text() : Promise.reject(new Error(r.status + " " + u))));
  const optional = (p) => p.catch(() => null);

  function showRings(latlng) {
    ringLayer.clearLayers();
    RINGS.forEach((r, i) =>
      L.circle(latlng, { radius: r, weight: 1.5, color: "#b45309", fillOpacity: 0.04 + i * 0.01, dashArray: i ? "4 4" : null, interactive: false })
        .addTo(ringLayer)
    );
  }

  // counts[point_id][radius] = row
  function indexCounts(rows) {
    const idx = {};
    (rows || []).forEach((r) => ((idx[r.point_id] ||= {})[r.radius_m] = r));
    return idx;
  }

  // change[point_id][source][radius][year] = value
  function indexChange(rows) {
    const idx = {};
    (rows || []).forEach((r) => {
      if (r.value === "") return;
      ((((idx[r.point_id] ||= {})[r.measure] ||= {})[r.radius_m] ||= {})[r.year] = +r.value);
    });
    return idx;
  }

  // One line per measure: first and last year in the 1 km ring.
  function changeLine(ch) {
    if (!ch) return "";
    const part = (key, label, unit, digits) => {
      const s = ch[key]?.["1000"];
      if (!s) return "";
      const ys = Object.keys(s).map(Number).filter((y) => !(key === "built_pct" && y > 2020)).sort((a, b) => a - b);
      if (ys.length < 2) return "";
      const a = ys[0], b = ys[ys.length - 1];
      return `<br><small>${label}, 1 km: ${s[a].toFixed(digits)}${unit} in ${a}, ${s[b].toFixed(digits)}${unit} in ${b}</small>`;
    };
    return part("built_pct", "Built-up share", "%", 1) + part("light_mean", "Night light (0–63 scale)", "", 1);
  }

  function countsTable(byRing) {
    if (!byRing) return "<br><small>No OpenStreetMap counts for this point yet.</small>";
    let h = '<table class="atlas-pop"><tr><th></th>' + RINGS.map((r) => `<th>${r >= 1000 ? r / 1000 + " km" : r + " m"}</th>`).join("") + "</tr>";
    CATS.forEach(([k, short, long]) => {
      h += `<tr><td title="${esc(long)}">${esc(short)}</td>` + RINGS.map((r) => `<td>${esc(byRing[r]?.[k] ?? "")}</td>`).join("") + "</tr>";
    });
    return h + "</table><small>OpenStreetMap features inside each ring. Low numbers can mean unmapped, not absent.</small>";
  }

  // Tier 2 files are listed in atlas_meta.json, one per country.
  const metaP = optional(fetch(base + "atlas_meta.json").then((r) => (r.ok ? r.json() : null)));
  const tier2P = metaP.then((meta) =>
    Promise.all(Object.keys(meta?.tier2 || { IN: 1 }).map((cc) => optional(getText(base + `tier2_${cc}.csv`).then(parseCSV))))
      .then((lists) => lists.flatMap((l) => l || []))
  );
  Promise.all([
    fetch(base + "sites.geojson").then((r) => r.json()),
    optional(getText(base + "atlas_counts.csv").then(parseCSV)),
    metaP,
    tier2P,
    optional(getText(base + "change_over_time.csv").then(parseCSV)),
  ])
    .then(([gj, counts, meta, tier2, change]) => {
      const C = indexCounts(counts);
      const CH = indexChange(change);
      const rows = [];
      const bySite = new Map();
      gj.features.forEach((f) => {
        const p = f.properties;
        const [lon, lat] = f.geometry.coordinates;
        const ll = [lat, lon];
        const pid = `${p.site_id}/${p.anchor_id}`;
        const caseLink = p.case_page ? `<br><a href="../${esc(p.case_page)}">Case study page</a>` : "";
        const m = L.circleMarker(ll, { radius: 7, color: "#fff", weight: 1.5, fillColor: COLORS[p.tier] || COLORS[2], fillOpacity: 0.95 })
          .bindPopup(
            `<strong>${esc(p.site_name)}</strong><br>${esc(p.anchor_name)}<br>` +
              `${esc(p.city)}, ${esc(p.country)} · ${esc(p.kind)} · Tier ${esc(p.tier)}` +
              (p.coords_checked
                ? (p.coords_source ? `<br><small>Location checked: ${esc(p.coords_source)}</small>` : "")
                : "<br><em>Location approximate, not yet checked</em>") +
              caseLink + countsTable(C[pid]) + changeLine(CH[pid]),
            { maxWidth: 320 }
          );
        m.on("click", () => showRings(ll));
        (layers[p.tier] || layers[2]).addLayer(m);
        if (!bySite.has(p.site_id)) {
          // The table uses the site's first anchor point for its counts.
          const row = { ...p, name: p.site_name, type: p.institution_types, founded: p.earliest_founded, lat, lon, pid, source: "sites.yaml" };
          bySite.set(p.site_id, row);
          rows.push(row);
        }
      });

      (tier2 || []).forEach((t) => {
        const lat = +t.lat, lon = +t.lon;
        const usable = t.usable === "yes";
        rows.push({
          name: t.name, tier: 2, city: t.admin_area, country: t.country, kind: "institution (Wikidata)",
          type: t.aishe_kind, founded: t.inception, lat, lon, pid: t.id, source: "Wikidata", aishe: t.aishe_code, note: t.note, usable,
        });
        if (!usable || !isFinite(lat)) return;
        L.circleMarker([lat, lon], { renderer: canvas, radius: 3.5, weight: 0.5, color: "#fff", fillColor: COLORS.inst, fillOpacity: 0.8 })
          .bindPopup(
            () =>
              `<strong>${esc(t.name)}</strong><br>${esc(t.aishe_kind || "institution")}` + (t.aishe_code ? ` · AISHE ${esc(t.aishe_code)}` : "") +
              (t.inception ? ` · founded ${esc(t.inception)} (Wikidata)` : "") +
              `<br>${esc(t.admin_area)}<br><a href="https://www.wikidata.org/wiki/${esc(t.id)}" rel="noopener">Wikidata ${esc(t.id)}</a>` +
              countsTable(C[t.id]) + changeLine(CH[t.id]),
            { maxWidth: 320 }
          )
          .on("click", () => showRings([lat, lon]))
          .addTo(layers.inst);
      });

      // Hide the sites.yaml Tier 2 entry while no site in the file is Tier 2.
      if (layers[2].getLayers().length === 0) layerControl.removeLayer(layers[2]);
      showMeta(meta);
      buildTable(rows, C);
      window.__atlasFocus = (lat, lon) => {
        map.setView([lat, lon], 14);
        showRings([lat, lon]);
        mapEl.scrollIntoView({ behavior: "smooth", block: "center" });
      };
    })
    .catch((e) => {
      mapEl.innerHTML = '<p style="padding:1rem">Could not load the atlas data: ' + esc(e.message) + "</p>";
    });

  function showMeta(meta) {
    const el = document.getElementById("atlas-meta");
    if (!el) return;
    const parts = [];
    Object.entries(meta?.osm || {}).forEach(([cc, m]) =>
      parts.push(`<li><strong>OpenStreetMap (${esc(cc)}):</strong> data as of ${esc(m.osm_snapshot || "unknown")}, counted ${esc(m.processed_at)}, ` +
        `${esc(m.points?.anchors)} site points and ${esc(m.points?.tier2)} institutions.</li>`)
    );
    Object.entries(meta?.tier2 || {}).forEach(([cc, m]) =>
      parts.push(`<li><strong>Wikidata institutions (${esc(cc)}):</strong> pulled ${esc(m.pulled_at)}, ${esc(m.institutions)} ` +
        (cc === "IN" ? "with an AISHE code" : "near the Tier 1 sites") +
        `, ${esc(m.usable_for_counts)} with a location precise enough to count around.</li>`)
    );
    if (!parts.length) parts.push("<li>Counts have not been pulled yet.</li>");
    el.innerHTML = "<ul>" + parts.join("") + "</ul>";
  }

  // ---------- comparison table ----------
  function buildTable(rows, C) {
    const wrap = document.getElementById("atlas-table-wrap");
    if (!wrap) return;
    const DETAIL = [["name", "Name"], ["tier", "Tier"], ["city", "City or area"], ["country", "Country"], ["kind", "Kind"], ["type", "Institution type"], ["founded", "Founded"]];
    const COUNT = [["name", "Name"], ["tier", "Tier"], ...CATS.map(([k, s]) => [k, s])];
    const filters = {
      country: document.getElementById("f-country"),
      city: document.getElementById("f-city"),
      kind: document.getElementById("f-kind"),
      type: document.getElementById("f-type"),
      tier: document.getElementById("f-tier"),
    };
    const search = document.getElementById("f-search");
    const viewSel = document.getElementById("f-view");
    const ringSel = document.getElementById("f-ring");
    const splitVals = (v) => String(v ?? "").split(/[,;]\s*/);
    const fill = (sel, key, split) => {
      if (!sel) return;
      const vals = new Set();
      rows.forEach((r) => (split ? splitVals(r[key]) : [r[key]]).forEach((v) => v !== "" && v != null && !/^Q\d+$/.test(v) && vals.add(String(v))));
      [...vals].sort().forEach((v) => sel.add(new Option(v, v)));
    };
    fill(filters.country, "country");
    fill(filters.city, "city", true);
    fill(filters.kind, "kind");
    fill(filters.type, "type", true);
    fill(filters.tier, "tier");

    const table = document.createElement("table");
    table.className = "table table-sm table-hover sortable atlas-table";
    wrap.appendChild(table);
    const thead = table.createTHead();
    const tbody = table.createTBody();
    const count = document.getElementById("atlas-count");
    let sortKey = "name", sortDir = 1;
    const isCat = (k) => CATS.some(([c]) => c === k);
    const val = (r, k) => (isCat(k) ? C[r.pid]?.[ringSel?.value || 1000]?.[k] ?? "" : r[k] ?? "");

    function header(cols) {
      thead.innerHTML = "";
      const tr = thead.insertRow();
      cols.forEach(([k, label]) => {
        const th = document.createElement("th");
        th.textContent = label;
        th.tabIndex = 0;
        const cat = CATS.find(([c]) => c === k);
        if (cat) th.title = cat[2];
        th.setAttribute("aria-sort", k === sortKey ? (sortDir > 0 ? "ascending" : "descending") : "none");
        th.onclick = th.onkeydown = (ev) => {
          if (ev.type === "keydown" && ev.key !== "Enter") return;
          sortDir = sortKey === k ? -sortDir : cat ? -1 : 1;
          sortKey = k;
          render();
        };
        tr.appendChild(th);
      });
    }

    function render() {
      const cols = viewSel?.value === "counts" ? COUNT : DETAIL;
      if (!cols.some(([k]) => k === sortKey)) { sortKey = "name"; sortDir = 1; }
      header(cols);
      const q = (search?.value || "").toLowerCase();
      const shown = rows
        .filter((r) => Object.entries(filters).every(([k, sel]) => !sel || !sel.value || String(r[k] ?? "") === sel.value || splitVals(r[k]).includes(sel.value)))
        .filter((r) => !q || [r.name, r.city, r.country, r.kind, r.type, r.aishe].some((v) => String(v ?? "").toLowerCase().includes(q)))
        .sort((a, b) => {
          const x = val(a, sortKey), y = val(b, sortKey);
          if (x === "" && y !== "") return 1;
          if (y === "" && x !== "") return -1;
          return String(x).localeCompare(String(y), undefined, { numeric: true }) * sortDir;
        });
      tbody.innerHTML = "";
      shown.slice(0, MAX_ROWS).forEach((r) => {
        const tr = tbody.insertRow();
        cols.forEach(([k]) => {
          const td = tr.insertCell();
          if (k === "name") {
            const a = document.createElement("a");
            a.href = "#atlas-map";
            a.textContent = r.name;
            a.onclick = (e) => {
              e.preventDefault();
              if (r.source === "Wikidata" && !map.hasLayer(layers.inst)) map.addLayer(layers.inst);
              window.__atlasFocus && window.__atlasFocus(r.lat, r.lon);
            };
            td.appendChild(a);
            if (r.case_page) {
              td.append(" · ");
              const c = document.createElement("a");
              c.href = "../" + r.case_page;
              c.textContent = "case";
              td.appendChild(c);
            }
            if (r.source === "Wikidata" && !r.usable) {
              const s = document.createElement("small");
              s.className = "text-muted";
              s.textContent = " (location too rough to count)";
              s.title = r.note || "";
              td.appendChild(s);
            }
          } else td.textContent = val(r, k);
        });
      });
      if (count) {
        const rv = +(ringSel?.value || 1000);
        const ring = viewSel?.value === "counts" ? ` · counts inside ${rv >= 1000 ? rv / 1000 + " km" : rv + " m"}` : "";
        count.textContent = `${shown.length} of ${rows.length} rows` + (shown.length > MAX_ROWS ? ` (first ${MAX_ROWS} shown; filter or search to narrow)` : "") + ring;
      }
    }
    Object.values(filters).forEach((s) => s && (s.onchange = render));
    if (search) search.oninput = render;
    if (viewSel) viewSel.onchange = render;
    if (ringSel) ringSel.onchange = render;
    render();
  }
})();
