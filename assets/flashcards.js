// Glossary flashcards: reads data/derived/glossary.json (written by scripts/dashboard.py).
(function () {
  var KEY = "cc-flashcards";
  var root = document.getElementById("fc");
  if (!root) return;
  var $ = function (id) { return document.getElementById(id); };
  var cards = [], order = [], i = 0, flipped = false, defFirst = false;
  var state = load();

  function load() {
    try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; }
  }
  function save() { localStorage.setItem(KEY, JSON.stringify(state)); }
  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
  function shuffle(a) {
    for (var k = a.length - 1; k > 0; k--) {
      var j = Math.floor(Math.random() * (k + 1)); var t = a[k]; a[k] = a[j]; a[j] = t;
    }
    return a;
  }
  function known() { return cards.filter(function (c) { return state[c.term] === "knew"; }).length; }
  function deck() {
    // Cards you have not marked "knew it" come first.
    var rest = cards.filter(function (c) { return state[c.term] !== "knew"; });
    order = shuffle(rest.length ? rest : cards.slice());
    i = 0;
  }
  function show() {
    flipped = false;
    $("fc-count").textContent = known() + " of " + cards.length + " known";
    if (i >= order.length) {
      $("fc-card").hidden = true;
      root.querySelector(".fc-actions").hidden = true;
      $("fc-done").hidden = false;
      $("fc-done").innerHTML = "<p><strong>Round done.</strong> You know " + known() + " of " +
        cards.length + ". Press Shuffle for another round of the ones left.</p>";
      return;
    }
    $("fc-card").hidden = false;
    root.querySelector(".fc-actions").hidden = false;
    $("fc-done").hidden = true;
    var c = order[i];
    var term = '<div class="fc-term">' + esc(c.term) + "</div>";
    var def = '<div class="fc-def">' + esc(c.plain) + "</div>";
    var link = '<a class="fc-link" href="../' + esc(c.url) + '">Open the full entry</a>';
    $("fc-front").innerHTML = (defFirst ? def : term) + '<div class="fc-hint">Tap to flip</div>';
    $("fc-back").innerHTML = (defFirst ? term : def) + link;
    $("fc-front").hidden = false;
    $("fc-back").hidden = true;
  }
  function flip() {
    flipped = !flipped;
    $("fc-front").hidden = flipped;
    $("fc-back").hidden = !flipped;
  }
  function mark(v) {
    if (i >= order.length) return;
    state[order[i].term] = v; save(); i++; show();
  }

  $("fc-card").addEventListener("click", function (e) { if (!e.target.closest("a")) flip(); });
  $("fc-knew").addEventListener("click", function () { mark("knew"); });
  $("fc-again").addEventListener("click", function () { mark("again"); });
  $("fc-shuffle").addEventListener("click", function () { deck(); show(); });
  $("fc-reset").addEventListener("click", function () { state = {}; save(); deck(); show(); });
  $("fc-mode").addEventListener("click", function () {
    defFirst = !defFirst;
    this.textContent = defFirst ? "Show term first" : "Show definition first";
    show();
  });
  document.addEventListener("keydown", function (e) {
    if (/INPUT|TEXTAREA/.test((e.target.tagName || ""))) return;
    if (e.key === " ") { e.preventDefault(); flip(); }
    else if (e.key === "ArrowRight") mark("knew");
    else if (e.key === "ArrowLeft") mark("again");
  });

  fetch("../data/derived/glossary.json?v=" + Date.now())
    .then(function (r) { return r.json(); })
    .then(function (d) { cards = d; deck(); show(); })
    .catch(function () { $("fc-count").textContent = "Could not load the glossary."; });
})();
