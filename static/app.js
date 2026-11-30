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

/* 日历：点右上角日期，按天翻旧报 */
(function () {
  var btn = document.querySelector("[data-cal]");
  var pop = document.getElementById("cal-pop");
  if (!btn || !pop) return;

  var root = window.__ROOT__ || "";
  var pageDate = btn.getAttribute("data-date") || "";
  var data = null, loading = false;
  var view = pageDate ? new Date(pageDate + "T00:00:00") : new Date();
  var CACHE = null;

  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function ymd(d) { return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()); }
  function urlOf(s) {
    var p = s.split("-");
    return root + p[0] + "/" + p[1] + "/" + p[2] + "/index.html";
  }

  function open() {
    pop.hidden = false;
    btn.setAttribute("aria-expanded", "true");
    if (!data && !loading) load();
    else render();
  }
  function close() {
    pop.hidden = true;
    btn.setAttribute("aria-expanded", "false");
  }
  function toggle() {
    if (pop.hidden) open(); else close();
  }

  function load() {
    loading = true;
    pop.innerHTML = '<div class="cal-empty">正在取旧报…</div>';
    fetch(root + "calendar.json")
      .then(function (r) { return r.json(); })
      .then(function (d) { data = d; loading = false; render(); })
      .catch(function () {
        loading = false;
        pop.innerHTML = '<div class="cal-empty">日历加载失败</div>';
      });
  }

  function render() {
    if (!data) return;
    var dates = data.dates || {};
    var y = view.getFullYear(), m = view.getMonth();
    var first = new Date(y, m, 1);
    var offset = (first.getDay() + 6) % 7;          // 周一开头
    var days = new Date(y, m + 1, 0).getDate();
    var today = ymd(new Date());

    var head = '<div class="cal-head"><b>' + y + " 年 " + (m + 1) + " 月</b>" +
      '<span class="cal-nav"><button data-m="-1" aria-label="上一月">‹</button>' +
      '<button data-m="1" aria-label="下一月">›</button></span></div>';
    var wk = '<div class="cal-wd-row">' +
      ["一", "二", "三", "四", "五", "六", "日"].map(function (w) { return "<div>" + w + "</div>"; }).join("") + "</div>";

    var cells = "";
    for (var i = 0; i < offset; i++) cells += '<span class="cal-d"></span>';
    for (var d = 1; d <= days; d++) {
      var key = y + "-" + pad(m + 1) + "-" + pad(d);
      var cls = "cal-d";
      if (dates[key]) cls += " has";
      if (key === pageDate) cls += " on";
      if (key === today) cls += " today";
      if (dates[key]) {
        cells += '<a class="' + cls + '" href="' + urlOf(key) + '" title="' + dates[key] + ' 条深读">' + d + "</a>";
      } else {
        cells += '<span class="' + cls + '">' + d + "</span>";
      }
    }

    var foot = '<div class="cal-foot"><a href="' + root + 'archive/index.html">全部归档</a>' +
      (data.latest ? '<a href="' + urlOf(data.latest) + '">最新一期 →</a>' : "") + "</div>";

    pop.innerHTML = head + wk + '<div class="cal-grid">' + cells + "</div>" + foot;
    pop.querySelectorAll("[data-m]").forEach(function (b) {
      b.addEventListener("click", function () {
        view = new Date(y, m + parseInt(b.getAttribute("data-m"), 10), 1);
        render();
      });
    });
  }

  btn.addEventListener("click", function (e) { e.stopPropagation(); toggle(); });
  pop.addEventListener("click", function (e) { e.stopPropagation(); });
  document.addEventListener("click", function () { if (!pop.hidden) close(); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !pop.hidden) close(); });
})();
