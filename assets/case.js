// Case-study page widgets: map with rings, atlas counts and institutions for one site.
// Reads data/derived/case_data.json (built by scripts/build_sites.py). Relative paths only.
(function () {
  const box = document.getElementById("case-atlas");
  if (!box) return;
  const site = box.dataset.site, base = box.dataset.base || "../data/derived/";
  const RINGS = [500, 1000, 2000];
  const CATS = [
    ["student_housing", "PGs, hostels and student housing"],
    ["eateries", "Eateries and cafés"],
    ["stationery_photocopy", "Stationery and photocopy shops"],
    ["libraries_reading_rooms", "Libraries and reading rooms"],
    ["coaching", "Coaching centres"],
    ["transit_stops", "Transit stops"],
    ["landuse_residential_pct", "Residential land use (% of ring)"],
    ["landuse_commercial_pct", "Commercial land use (% of ring)"],
  ];
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmt = (v, k) => (v === null || v === undefined || v === "" ? "–" : k.endsWith("_pct") ? Number(v).toFixed(1) : String(v));
  const when = (iso) => { const d = new Date(iso); return isNaN(d) ? iso : d.toLocaleDateString(undefined, { dateStyle: "medium" }); };

  fetch(base + "case_data.json", { cache: "no-store" }).then((r) => r.json()).then((data) => {
    const s = (data.sites || []).find((x) => x.id === site);
    if (!s) { box.innerHTML = "<p>This site is not in <code>config/sites.yaml</code> as Tier 1.</p>"; return; }
    const osm = (data.osm || {})[s.country];
    const hasCounts = s.anchors.some((a) => Object.keys(a.counts || {}).length);

    // Map
    let html = '<div id="case-map" class="case-map" style="height:48vh;min-height:320px"></div>';
    // Counts
    if (hasCounts) {
      const opts = s.anchors.map((a, i) => `<option value="${i}">${esc(a.name)}</option>`).join("");
      html += `<p class="case-pick">${s.anchors.length > 1 ? `<label>Point <select id="case-anchor">${opts}</select></label>` : ""}</p>` +
        '<div class="table-wrap"><table class="case-counts table table-sm"><thead><tr><th>Within</th><th>500 m</th><th>1 km</th><th>2 km</th></tr></thead><tbody id="case-tbody"></tbody></table></div>' +
        `<p class="case-note" id="case-note"></p>` +
        `<p class="case-note">OpenStreetMap data as of ${esc(when(osm && osm.osm_snapshot))}. A low number can mean "not mapped" rather than "not there"; see the <a href="../atlas/index.html#data-and-coverage">atlas notes</a>.</p>`;
    } else {
      html += '<p class="case-note">OpenStreetMap counts for sites outside India are added in Phase 5 (international atlas).</p>';
    }
    box.innerHTML = html;

    if (typeof L !== "undefined") try {
      const map = L.map("case-map", { scrollWheelZoom: false });
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      }).addTo(map);
      // Fit the view first (circles need a map view before they can be drawn).
      const b = L.latLngBounds(s.anchors.map((a) => L.latLng(a.lat, a.lon).toBounds(2 * RINGS[RINGS.length - 1])).flatMap((x) => [x.getSouthWest(), x.getNorthEast()]));
      map.fitBounds(b, { padding: [10, 10] });
      const g = L.featureGroup().addTo(map);
      s.anchors.forEach((a) => {
        RINGS.forEach((r) => L.circle([a.lat, a.lon], { radius: r, color: "#2563eb", weight: 1, fill: false, dashArray: r === 2000 ? "4 4" : null }).addTo(g));
        L.circleMarker([a.lat, a.lon], { radius: 7, color: a.checked ? "#1d4ed8" : "#d97706", fillOpacity: 0.9 })
          .bindPopup(`<strong>${esc(a.name)}</strong><br>${a.checked ? esc(a.source || "Point checked") : "Approximate point, not yet checked against a map"}`)
          .addTo(g);
      });
      L.control.scale({ metric: true, imperial: false }).addTo(map);
    } catch (e) {
      const m = document.getElementById("case-map");
      if (m) m.outerHTML = `<p class="case-note">The map could not be drawn (${esc(e.message)}).</p>`;
    }

    function fill(i) {
      const a = s.anchors[i];
      document.getElementById("case-tbody").innerHTML = CATS.map(([k, label]) =>
        `<tr><td>${esc(label)}</td>${RINGS.map((r) => `<td>${fmt(((a.counts || {})[String(r)] || {})[k], k)}</td>`).join("")}</tr>`).join("");
      document.getElementById("case-note").textContent = a.checked
        ? `Point: ${a.name}. ${a.source || ""}`
        : `Point: ${a.name}. This point is approximate (not yet checked against a map), so the counts are too.`;
    }
    if (hasCounts) {
      fill(0);
      const sel = document.getElementById("case-anchor");
      if (sel) sel.addEventListener("input", () => fill(+sel.value));
    }

    // Institutions
    const ib = document.getElementById("case-institutions");
    if (ib) {
      const rows = (s.institutions || []).map((i) => {
        const checked = i.founded
          ? `${esc(i.founded)}${/^https?:\/\//.test(i.founded_source) ? ` (<a href="${esc(i.founded_source)}" target="_blank" rel="noopener">source</a>)` : i.founded_source ? ` (${esc(i.founded_source)})` : ""}`
          : "–";
        const wd = i.wikidata
          ? `${i.wikidata_inception ? esc(i.wikidata_inception) : "no date"} <a href="https://www.wikidata.org/wiki/${esc(i.wikidata)}" target="_blank" rel="noopener">${esc(i.wikidata)}</a> <span class="badge-unverified">unchecked</span>${i.wikidata_note ? `<br><small>${esc(i.wikidata_note)}</small>` : ""}`
          : i.type === "coaching" ? "–" : "<small>not found yet</small>";
        return `<tr><td>${esc(i.institution)}</td><td>${esc(i.type)}</td><td>${checked}</td><td>${wd}</td></tr>`;
      }).join("");
      ib.innerHTML = rows
        ? `<div class="table-wrap"><table class="case-inst table table-sm"><thead><tr><th>Institution</th><th>Type</th><th>Founded (checked)</th><th>Wikidata year</th></tr></thead><tbody>${rows}</tbody></table></div>`
        : "<p>No institutions listed in <code>config/sites.yaml</code> yet.</p>";
    }
  }).catch((e) => { box.innerHTML = `<p>The site data could not be loaded (${esc(e && e.message)}).</p>`; });
})();
