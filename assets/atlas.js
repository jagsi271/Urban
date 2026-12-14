// Atlas map and comparison table. Loads data/derived/sites.geojson (built from config/sites.yaml).
// Paths are relative, so the site works on any host.
(function () {
  const mapEl = document.getElementById("atlas-map");
  if (!mapEl || typeof L === "undefined") return;
  const dataUrl = mapEl.dataset.src;
  const RINGS = [500, 1000, 2000];
  const COLORS = { 1: "#2563eb", 2: "#64748b" };

  const map = L.map(mapEl, { worldCopyJump: true }).setView([22.5, 79], 4);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);

  const ringLayer = L.layerGroup().addTo(map);
  const layers = { 1: L.layerGroup().addTo(map), 2: L.layerGroup() };
  L.control.layers(null, { "Tier 1 case-study sites": layers[1], "Tier 2 atlas sites": layers[2] }, { collapsed: false }).addTo(map);
  L.control.scale({ metric: true, imperial: false }).addTo(map);

  function esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function showRings(latlng) {
    ringLayer.clearLayers();
    RINGS.forEach((r, i) =>
      L.circle(latlng, { radius: r, weight: 1.5, color: "#b45309", fillOpacity: 0.04 + i * 0.01, dashArray: i ? "4 4" : null })
        .bindTooltip(r >= 1000 ? r / 1000 + " km" : r + " m")
        .addTo(ringLayer)
    );
  }

  fetch(dataUrl)
    .then((r) => r.json())
    .then((gj) => {
      const bounds = [];
      gj.features.forEach((f) => {
        const p = f.properties;
        const [lon, lat] = f.geometry.coordinates;
        const ll = [lat, lon];
        bounds.push(ll);
        const caseLink = p.case_page ? `<br><a href="../${esc(p.case_page)}">Case study page</a>` : "";
        const m = L.circleMarker(ll, { radius: 7, color: "#fff", weight: 1.5, fillColor: COLORS[p.tier] || "#64748b", fillOpacity: 0.95 })
          .bindPopup(
            `<strong>${esc(p.site_name)}</strong><br>${esc(p.anchor_name)}<br>` +
              `${esc(p.city)}, ${esc(p.country)} · ${esc(p.kind)}` +
              (p.coords_checked ? "" : '<br><em>Location approximate, not yet checked</em>') +
              caseLink +
              "<br><small>Rings: 500 m, 1 km, 2 km</small>"
          );
        m.on("click", () => showRings(ll));
        (layers[p.tier] || layers[2]).addLayer(m);
      });
      buildTable(gj.features);
      window.__atlasFocus = (lat, lon) => {
        map.setView([lat, lon], 14);
        showRings([lat, lon]);
        mapEl.scrollIntoView({ behavior: "smooth", block: "center" });
      };
    })
    .catch((e) => {
      mapEl.innerHTML = '<p style="padding:1rem">Could not load the site list: ' + esc(e.message) + "</p>";
    });

  // ---------- comparison table: one row per site ----------
  function buildTable(features) {
    const wrap = document.getElementById("atlas-table-wrap");
    if (!wrap) return;
    const table = document.createElement("table");
    table.className = "table table-sm table-hover sortable";
    wrap.appendChild(table);
    const bySite = new Map();
    features.forEach((f) => {
      const p = f.properties;
      if (!bySite.has(p.site_id)) bySite.set(p.site_id, { ...p, anchors: [] });
      bySite.get(p.site_id).anchors.push(f.geometry.coordinates);
    });
    const rows = [...bySite.values()];
    const cols = [
      ["site_name", "Site"],
      ["city", "City"],
      ["country", "Country"],
      ["world_region", "Region"],
      ["kind", "Kind"],
      ["institution_types", "Institution types"],
      ["earliest_founded", "Earliest founded"],
      ["tier", "Tier"],
    ];
    const filters = {
      country: document.getElementById("f-country"),
      city: document.getElementById("f-city"),
      kind: document.getElementById("f-kind"),
      institution_types: document.getElementById("f-type"),
      tier: document.getElementById("f-tier"),
    };
    const search = document.getElementById("f-search");
    const fill = (sel, key, split) => {
      if (!sel) return;
      const vals = new Set();
      rows.forEach((r) => (split ? String(r[key]).split(/,\s*/) : [r[key]]).forEach((v) => v !== "" && vals.add(String(v))));
      [...vals].sort().forEach((v) => sel.add(new Option(v, v)));
    };
    fill(filters.country, "country");
    fill(filters.city, "city");
    fill(filters.kind, "kind");
    fill(filters.institution_types, "institution_types", true);
    fill(filters.tier, "tier");

    let sortKey = "site_name", sortDir = 1;
    const thead = table.createTHead().insertRow();
    cols.forEach(([k, label]) => {
      const th = document.createElement("th");
      th.textContent = label;
      th.tabIndex = 0;
      th.onclick = th.onkeydown = (ev) => {
        if (ev.type === "keydown" && ev.key !== "Enter") return;
        sortDir = sortKey === k ? -sortDir : 1;
        sortKey = k;
        render();
      };
      thead.appendChild(th);
    });
    const tbody = table.createTBody();
    const count = document.getElementById("atlas-count");

    function render() {
      [...thead.children].forEach((th, i) => th.setAttribute("aria-sort", cols[i][0] === sortKey ? (sortDir > 0 ? "ascending" : "descending") : "none"));
      const q = (search?.value || "").toLowerCase();
      const shown = rows
        .filter((r) =>
          Object.entries(filters).every(([k, sel]) => !sel || !sel.value || String(r[k]).split(/,\s*/).includes(sel.value) || String(r[k]) === sel.value)
        )
        .filter((r) => !q || cols.some(([k]) => String(r[k]).toLowerCase().includes(q)))
        .sort((a, b) => String(a[sortKey]).localeCompare(String(b[sortKey]), undefined, { numeric: true }) * sortDir);
      tbody.innerHTML = "";
      shown.forEach((r) => {
        const tr = tbody.insertRow();
        cols.forEach(([k]) => {
          const td = tr.insertCell();
          if (k === "site_name") {
            const a = document.createElement("a");
            a.href = "#atlas-map";
            a.textContent = r.site_name;
            a.onclick = (e) => {
              e.preventDefault();
              const [lon, lat] = r.anchors[0];
              window.__atlasFocus && window.__atlasFocus(lat, lon);
            };
            td.appendChild(a);
            if (r.case_page) {
              td.append(" · ");
              const c = document.createElement("a");
              c.href = "../" + r.case_page;
              c.textContent = "case";
              td.appendChild(c);
            }
          } else td.textContent = r[k] ?? "";
        });
      });
      if (count) count.textContent = `${shown.length} of ${rows.length} sites`;
    }
    Object.values(filters).forEach((s) => s && (s.onchange = render));
    if (search) search.oninput = render;
    render();
  }
})();
