/* 站内搜索：零依赖，打开时加载 search.json */
(function () {
  var root = window.__ROOT__ || "";
  var data = null, loading = false;

  var mask = document.createElement("div");
  mask.className = "search-mask";
  mask.innerHTML =
    '<div class="search-box">' +
    '<input id="q" type="search" placeholder="搜标题、栏目、标签…" autocomplete="off" spellcheck="false">' +
    '<div class="hint">ENTER 打开第一条 · ESC 关闭</div>' +
    '<div class="search-results" id="sr"></div>' +
    "</div>";
  document.body.appendChild(mask);

  var input = mask.querySelector("#q");
  var box = mask.querySelector("#sr");

  function open() {
    mask.classList.add("on");
    document.body.style.overflow = "hidden";
    setTimeout(function () { input.focus(); }, 30);
    if (!data && !loading) load();
  }
  function close() {
    mask.classList.remove("on");
    document.body.style.overflow = "";
  }
  function load() {
    loading = true;
    fetch(root + "search.json")
      .then(function (r) { return r.json(); })
      .then(function (d) { data = d; render(); })
      .catch(function () { box.innerHTML = '<p class="hint">索引加载失败</p>'; });
  }
  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
  function render() {
    var q = input.value.trim().toLowerCase();
    if (!q) { box.innerHTML = ""; return; }
    if (!data) return;
    var hits = [];
    for (var i = 0; i < data.length && hits.length < 30; i++) {
      var it = data[i];
      var hay = (it.t + " " + (it.c || "") + " " + (it.g || "")).toLowerCase();
      if (hay.indexOf(q) > -1) hits.push(it);
    }
    if (!hits.length) { box.innerHTML = '<p class="hint">没有匹配的条目</p>'; return; }
    box.innerHTML = hits.map(function (it) {
      return '<a class="sr" href="' + root + it.u + '"><div class="t">' + esc(it.t) +
        '</div><div class="m">' + esc(it.c || "") + " · " + esc(it.d || "") + "</div></a>";
    }).join("");
  }

  input.addEventListener("input", render);
  input.addEventListener("keydown", function (e) {
    if (e.key === "Enter") {
      var first = box.querySelector("a.sr");
      if (first) window.location.href = first.getAttribute("href");
    }
  });
  mask.addEventListener("click", function (e) { if (e.target === mask) close(); });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") close();
    if ((e.key === "k" || e.key === "K") && (e.metaKey || e.ctrlKey)) { e.preventDefault(); open(); }
    if (e.key === "/" && !/input|textarea/i.test(document.activeElement.tagName)) {
      e.preventDefault(); open();
    }
  });
  var btns = document.querySelectorAll("[data-search]");
  for (var i = 0; i < btns.length; i++) btns[i].addEventListener("click", open);
})();
