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
    const CM = data.change_meta || {};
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
      html += '<p class="case-note">No OpenStreetMap counts for this site yet. Run the Atlas data Action for its country (see the README).</p>';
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
    // Change over time, drawn into <div id="case-change"> (Timeline section).
    const cb = document.getElementById("case-change");
    const hasChange = s.anchors.some((a) => Object.keys(a.change || {}).length);
    if (cb && hasChange) {
      const opts = s.anchors.map((a, i) => `<option value="${i}">${esc(a.name)}</option>`).join("");
      cb.innerHTML =
        `<p class="case-note">Measured from satellite data and filled in automatically. Vertical lines mark founding years.</p>` +
        (s.anchors.length > 1 ? `<p class="case-pick"><label>Point <select id="case-anchor2">${opts}</select></label></p>` : "") +
        '<div id="case-chart-built"></div><div id="case-chart-light"></div><details class="case-numbers"><summary>Show the numbers</summary><div id="case-change-table"></div></details>' +
        `<p class="case-note">Built-up share: GHSL GHS-BUILT-S R2023A (European Commission JRC, ` +
        `<a href="https://doi.org/${esc(CM.ghsl_doi || "10.2905/9F06F36F-4B11-47EC-ABB0-4F8B7B1D72EA")}">doi</a>), about 90 m cells, every 5 years; ` +
        `${esc(CM.ghsl_projected_from || 2025)} is a projection. Night light: harmonized DMSP and VIIRS series on a 0 to 63 scale ` +
        `(Li et al. 2020, <a href="https://doi.org/${esc(CM.lights_doi || "10.1038/s41597-020-0510-y")}">doi</a>), about 1 km cells, so read the 2 km ring; ` +
        `from ${esc(CM.lights_viirs_from || 2014)} the values are VIIRS data converted to the older scale. ` +
        `Founding years marked * come from Wikidata and are unchecked. Computed ${esc(when(CM.computed_at))}.</p>`;
    } else if (cb) {
      cb.innerHTML = '<p class="case-note">Built-up area and night-light figures appear here once the Change over time Action has run.</p>';
    }

    const COLORS = { "500": "#d97706", "1000": "#2563eb", "2000": "#7c3aed" };
    const ringName = (r) => (+r >= 1000 ? +r / 1000 + " km" : r + " m");
    function foundings() {
      const out = [];
      (s.institutions || []).forEach((i) => {
        const y = parseInt(i.founded, 10) || parseInt(i.wikidata_inception, 10);
        if (y) out.push({ y, checked: !!parseInt(i.founded, 10), name: i.institution });
      });
      return out;
    }
    function chart(el, title, series, unit, opts = {}) {
      // series: {radius: {year: value}}
      const radii = Object.keys(series).sort((a, b) => a - b);
      const years = [...new Set(radii.flatMap((r) => Object.keys(series[r]).map(Number)))].sort((a, b) => a - b);
      if (!years.length) { el.innerHTML = ""; return; }
      const vals = radii.flatMap((r) => Object.values(series[r]));
      const W = 600, H = 230, L0 = 44, R0 = 12, T0 = 26, B0 = 30;
      const x0 = years[0], x1 = years[years.length - 1];
      const ymax = opts.ymax || Math.max(1, ...vals) * 1.1;
      const X = (y) => L0 + ((y - x0) / Math.max(1, x1 - x0)) * (W - L0 - R0);
      const Y = (v) => H - B0 - (v / ymax) * (H - T0 - B0);
      let g = `<text x="${L0}" y="16" class="cc-title">${esc(title)}</text>`;
      for (let k = 0; k <= 4; k++) {
        const v = (ymax / 4) * k;
        g += `<line x1="${L0}" x2="${W - R0}" y1="${Y(v)}" y2="${Y(v)}" class="cc-grid"/><text x="${L0 - 6}" y="${Y(v) + 4}" text-anchor="end" class="cc-axis">${v.toFixed(v < 10 ? 1 : 0)}</text>`;
      }
      const step = x1 - x0 > 30 ? 10 : 5;
      for (let y = Math.ceil(x0 / step) * step; y <= x1; y += step) g += `<text x="${X(y)}" y="${H - 10}" text-anchor="middle" class="cc-axis">${y}</text>`;
      if (opts.marker && opts.marker > x0 && opts.marker <= x1) {
        g += `<line x1="${X(opts.marker - 0.5)}" x2="${X(opts.marker - 0.5)}" y1="${T0}" y2="${H - B0}" class="cc-sensor"/><text x="${X(opts.marker - 0.5) + 4}" y="${T0 + 10}" class="cc-axis">${esc(opts.markerLabel)}</text>`;
      }
      if (opts.projectedFrom && opts.projectedFrom <= x1) {
        g += `<rect x="${X(opts.projectedFrom - 2.5)}" y="${T0}" width="${X(x1) - X(opts.projectedFrom - 2.5)}" height="${H - T0 - B0}" class="cc-proj"/><text x="${X(x1) - 2}" y="${T0 + 10}" text-anchor="end" class="cc-axis">projected</text>`;
      }
      foundings().forEach((f, k) => {
        if (f.y < x0 - 0.5 || f.y > x1) return;
        g += `<line x1="${X(f.y)}" x2="${X(f.y)}" y1="${T0}" y2="${H - B0}" class="cc-found"><title>${esc(f.name)}: ${f.y}${f.checked ? "" : " (Wikidata, unchecked)"}</title></line>` +
          `<text x="${X(f.y) + 3}" y="${T0 + 22 + 12 * (k % 3)}" class="cc-axis">${f.y}${f.checked ? "" : "*"}</text>`;
      });
      radii.forEach((r) => {
        const pts = Object.entries(series[r]).map(([y, v]) => [+y, v]).sort((a, b) => a[0] - b[0]);
        g += `<polyline fill="none" stroke="${COLORS[r] || "#555"}" stroke-width="2" points="${pts.map(([y, v]) => `${X(y).toFixed(1)},${Y(v).toFixed(1)}`).join(" ")}"/>`;
        pts.forEach(([y, v]) => (g += `<circle cx="${X(y).toFixed(1)}" cy="${Y(v).toFixed(1)}" r="2.2" fill="${COLORS[r] || "#555"}"><title>${ringName(r)}, ${y}: ${v}${unit}</title></circle>`));
      });
      const legend = radii.map((r) => `<span class="cc-key"><span style="background:${COLORS[r] || "#555"}"></span>${ringName(r)}</span>`).join("");
      el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" class="case-chart" role="img" aria-label="${esc(title)}">${g}</svg><p class="cc-legend">${legend}</p>` +
        (opts.note && opts.note(vals) ? `<p class="case-note">${esc(opts.note(vals))}</p>` : "");
    }
    function drawChange(i) {
      if (!cb || !hasChange) return;
      const ch = s.anchors[i].change || {};
      chart(document.getElementById("case-chart-built"), "Built-up share of the ring (%)", ch.built_pct || {}, "%", { projectedFrom: CM.ghsl_projected_from });
      chart(document.getElementById("case-chart-light"), "Night light (0 to 63)", ch.light_mean || {}, "",
        { marker: CM.lights_viirs_from, markerLabel: "VIIRS", ymax: 66,
          note: (v) => (v.length && v.filter((x) => x >= 60).length / v.length > 0.5
            ? "Most values here are at or near 63, the top of the scale, so this area was already as bright as the series can record. The chart cannot show growth here; the built-up chart is the better guide."
            : "") });
      const rows = [];
      [["built_pct", "Built-up %"], ["light_mean", "Night light"]].forEach(([k, label]) => {
        const ser = ch[k] || {};
        Object.keys(ser).sort((a, b) => a - b).forEach((r) => {
          rows.push(`<tr><th>${label}, ${ringName(r)}</th>${Object.entries(ser[r]).sort((a, b) => a[0] - b[0]).map(([y, v]) => `<td><small>${y}</small><br>${v}</td>`).join("")}</tr>`);
        });
      });
      document.getElementById("case-change-table").innerHTML = `<div class="table-wrap"><table class="table table-sm"><tbody>${rows.join("")}</tbody></table></div>`;
    }

    function setPoint(i) {
      if (hasCounts) fill(i);
      drawChange(i);
      ["case-anchor", "case-anchor2"].forEach((id) => { const e = document.getElementById(id); if (e) e.value = String(i); });
    }
    setPoint(0);
    ["case-anchor", "case-anchor2"].forEach((id) => {
      const e = document.getElementById(id);
      if (e) e.addEventListener("input", () => setPoint(+e.value));
    });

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
