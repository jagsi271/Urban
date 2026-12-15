/* "Add a work": DOI -> citation, BibTeX, RIS and reading list. Runs in the browser only.
   Crossref first, OpenAlex as fallback. History in localStorage "cc-lookups". */
(function () {
  const $ = id => document.getElementById(id);
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const get = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch (e) { return d; } };
  const put = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} };
  const cleanDoi = s => { const m = String(s).trim().match(/10\.\d{4,9}\/\S+/); return m ? m[0].replace(/[.,;)\]]+$/, "") : null; };

  async function fromCrossref(doi) {
    const r = await fetch("https://api.crossref.org/works/" + encodeURIComponent(doi));
    if (!r.ok) return null;
    const m = (await r.json()).message;
    const year = ((m.issued || m.published || m["published-print"] || m["published-online"] || {})["date-parts"] || [[]])[0][0];
    return {
      doi: m.DOI || doi, title: (m.title || [""])[0], year: year || "",
      authors: (m.author || []).map(a => ({ family: a.family || a.name || "", given: a.given || "" })),
      venue: (m["container-title"] || [""])[0], publisher: m.publisher || "", type: m.type || "",
      volume: m.volume || "", issue: m.issue || "", pages: m.page || "", source: "Crossref",
    };
  }
  async function fromOpenAlex(doi) {
    const r = await fetch("https://api.openalex.org/works/doi:" + encodeURIComponent(doi));
    if (!r.ok) return null;
    const w = await r.json(), b = w.biblio || {};
    return {
      doi, title: w.title || w.display_name || "", year: w.publication_year || "",
      authors: (w.authorships || []).map(a => { const p = (a.author?.display_name || "").split(" "); return { family: p.pop() || "", given: p.join(" ") }; }),
      venue: w.primary_location?.source?.display_name || "", publisher: w.primary_location?.source?.host_organization_name || "",
      type: w.type || "", volume: b.volume || "", issue: b.issue || "", pages: b.first_page ? b.first_page + (b.last_page ? "–" + b.last_page : "") : "",
      source: "OpenAlex",
    };
  }

  const names = a => a.length === 0 ? "Anon." : a.length === 1 ? a[0].family : a.length === 2 ? `${a[0].family} and ${a[1].family}` : `${a[0].family} et al.`;
  const fullNames = a => a.map(x => [x.family, x.given].filter(Boolean).join(", ")).join("; ");
  const isBook = w => /book|monograph/.test(w.type) && !/chapter/.test(w.type);
  function citation(w) {
    const t = isBook(w) ? `<i>${esc(w.title)}</i>` : `“${esc(w.title)}”`;
    const where = isBook(w) ? esc(w.publisher) : `<i>${esc(w.venue)}</i>${w.volume ? " " + esc(w.volume) : ""}${w.issue ? "(" + esc(w.issue) + ")" : ""}${w.pages ? ": " + esc(w.pages) : ""}`;
    return `${esc(fullNames(w.authors) || "Anon.")} (${esc(w.year)}). ${t}. ${where}. https://doi.org/${esc(w.doi)}`;
  }
  const key = w => ((w.authors[0]?.family || "anon").toLowerCase().normalize("NFD").replace(/[^a-z]/g, "") + w.year +
    ((w.title.toLowerCase().match(/[a-z]{4,}/g) || ["work"]).find(x => !["with", "from", "that", "this", "their", "between"].includes(x)) || "work"));
  function bibtex(w) {
    const f = { title: w.title, author: w.authors.map(a => [a.family, a.given].filter(Boolean).join(", ")).join(" and "), year: w.year,
      [isBook(w) ? "publisher" : "journal"]: isBook(w) ? w.publisher : w.venue, volume: w.volume, number: w.issue, pages: w.pages, doi: w.doi };
    return `@${isBook(w) ? "book" : "article"}{${key(w)},\n` + Object.entries(f).filter(([, v]) => v).map(([k, v]) => `  ${k} = {${String(v).replace(/[{}]/g, "")}}`).join(",\n") + "\n}";
  }
  function ris(w) {
    const L = [`TY  - ${isBook(w) ? "BOOK" : "JOUR"}`, ...w.authors.map(a => `AU  - ${[a.family, a.given].filter(Boolean).join(", ")}`),
      `TI  - ${w.title}`, w.year && `PY  - ${w.year}`, w.venue && !isBook(w) && `T2  - ${w.venue}`, w.publisher && `PB  - ${w.publisher}`,
      w.volume && `VL  - ${w.volume}`, w.issue && `IS  - ${w.issue}`, w.pages && `SP  - ${w.pages}`, `DO  - ${w.doi}`, `UR  - https://doi.org/${w.doi}`, "ER  - "];
    return L.filter(Boolean).join("\r\n") + "\r\n";
  }
  const download = (name, text, type) => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name; a.click(); };
  const copy = (text, btn) => navigator.clipboard?.writeText(text).then(() => { const o = btn.textContent; btn.textContent = "Copied"; setTimeout(() => btn.textContent = o, 1200); });

  function show(w) {
    const url = "https://doi.org/" + w.doi;
    const onList = () => !!(get("cc-reading", {})[url]);
    $("aw-out").innerHTML = `<div class="ws-card aw-card">
      <p class="aw-cite">${citation(w)}</p>
      <p class="aw-meta">From ${w.source}. Check the details against the publisher's page before citing.</p>
      <div class="ws-row aw-actions">
        <button type="button" data-a="list"></button>
        <button type="button" data-a="cite">Copy citation</button>
        <button type="button" data-a="bib">Copy BibTeX</button>
        <button type="button" data-a="ris">Download RIS</button>
        <button type="button" data-a="yaml">Copy line for readings.yaml</button>
        <a href="${esc(url)}" target="_blank" rel="noopener">Open</a>
      </div>
      <pre class="aw-bib">${esc(bibtex(w))}</pre></div>`;
    const lb = $("aw-out").querySelector('[data-a="list"]');
    const draw = () => lb.textContent = onList() ? "On your reading list ✓" : "+ Add to my reading list";
    draw();
    $("aw-out").querySelectorAll("button").forEach(b => b.addEventListener("click", () => {
      const a = b.dataset.a;
      if (a === "list") {
        const all = get("cc-reading", {});
        if (all[url]) delete all[url];
        else all[url] = { s: "to-read", t: `${names(w.authors)} (${w.year}). “${w.title}”`.slice(0, 160), u: url, d: Date.now() };
        put("cc-reading", all); draw();
      }
      if (a === "cite") copy($("aw-out").querySelector(".aw-cite").textContent, b);
      if (a === "bib") copy(bibtex(w), b);
      if (a === "yaml") copy(`  - {key: ${key(w)}, au: ${(w.authors[0]?.family || "Anon").replace(/[:{},]/g, "")}, year: ${w.year}, title: "${w.title.replace(/"/g, "'")}", doi: ${w.doi}}`, b);
      if (a === "ris") download(key(w) + ".ris", ris(w), "application/x-research-info-systems");
    }));
  }

  function history() {
    const h = get("cc-lookups", []);
    if (!h.length) return;
    $("aw-hist").innerHTML = '<ul class="ws-list">' + h.map((x, i) =>
      `<li><a href="#" data-i="${i}">${esc(x.t)}</a><span class="ws-meta">${esc(x.y)}</span></li>`).join("") + "</ul>";
    $("aw-hist").querySelectorAll("a").forEach(a => a.addEventListener("click", e => { e.preventDefault(); $("aw-doi").value = h[+a.dataset.i].doi; go(); }));
  }

  async function go() {
    const doi = cleanDoi($("aw-doi").value);
    if (!doi) { $("aw-out").innerHTML = '<p class="ws-empty">That does not look like a DOI. A DOI starts with 10. followed by a slash.</p>'; return; }
    $("aw-out").innerHTML = '<p class="ws-empty">Looking up…</p>';
    let w = null;
    try { w = await fromCrossref(doi); } catch (e) {}
    if (!w || !w.title) { try { w = await fromOpenAlex(doi); } catch (e) {} }
    if (!w || !w.title) { $("aw-out").innerHTML = '<p class="ws-empty">Neither Crossref nor OpenAlex has a record for that DOI. Check it on doi.org.</p>'; return; }
    show(w);
    const h = get("cc-lookups", []).filter(x => x.doi.toLowerCase() !== w.doi.toLowerCase());
    h.unshift({ doi: w.doi, t: `${names(w.authors)}, ${w.title}`.slice(0, 120), y: w.year });
    put("cc-lookups", h.slice(0, 20)); history();
  }

  $("aw-go").addEventListener("click", go);
  $("aw-doi").addEventListener("keydown", e => { if (e.key === "Enter") go(); });
  const q = new URLSearchParams(location.search).get("doi"); if (q) { $("aw-doi").value = q; go(); }
  history();
})();
