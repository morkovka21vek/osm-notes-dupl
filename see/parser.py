# parser.py
import argparse
import json
import xml.etree.ElementTree as ET

from geo import get_countries


def parse_notes(input_path, country_filter=None):
    """Потоково читает OSN и выдаёт открытые заметки на территории стран."""
    root = None
    for event, elem in ET.iterparse(input_path, events=("start", "end")):
        if event == "start":
            if root is None:
                root = elem
            continue
        if elem.tag != "note":
            continue

        if elem.attrib.get("closed_at"):
            elem.clear()
            if root is not None:
                root.clear()
            continue

        lat = elem.attrib.get("lat")
        lon = elem.attrib.get("lon")
        if not lat or not lon:
            elem.clear()
            if root is not None:
                root.clear()
            continue

        try:
            lat_f = float(lat)
            lon_f = float(lon)
        except ValueError:
            elem.clear()
            if root is not None:
                root.clear()
            continue

        countries = get_countries(lat_f, lon_f)
        if not countries or countries == ["other"]:
            elem.clear()
            if root is not None:
                root.clear()
            continue

        if country_filter:
            if country_filter not in countries:
                elem.clear()
                if root is not None:
                    root.clear()
                continue
            countries = [country_filter]

        note_id = elem.attrib.get("id")
        created_at = elem.attrib.get("created_at")
        opener = None
        note_text = ""
        note_date = created_at
        comments = []

        for comment in elem.findall("comment"):
            action = comment.attrib.get("action")
            user = comment.attrib.get("user") or "unknown"
            timestamp = comment.attrib.get("timestamp")
            text = comment.text or ""

            if action == "opened":
                opener = user
                note_text = text
                if timestamp:
                    note_date = timestamp
            elif action == "commented":
                comments.append({
                    "user": user,
                    "date": timestamp or created_at,
                    "text": text,
                })

        if opener is None:
            opener = "unknown"

        yield {
            "id": note_id,
            "lat": lat_f,
            "lon": lon_f,
            "countries": countries,
            "date": note_date,
            "opener": opener,
            "text": note_text,
            "comments": comments,
        }
        elem.clear()
        if root is not None:
            root.clear()


def _month_for_note(note):
    """Возвращает YYYY-MM; заметки с некорректной датой попадают в unknown."""
    from datetime import datetime

    value = note.get("date") or ""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.strftime("%Y-%m")
    except (TypeError, ValueError):
        return "unknown"


def generate_site(notes, output_dir, title, country_filter=None):
    """Пишет статический сайт и JSON-сегменты без накопления всех заметок в RAM."""
    from collections import defaultdict
    from pathlib import Path

    output = Path(output_dir)
    data_dir = output / "data"
    if data_dir.exists():
        import shutil
        shutil.rmtree(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)

    handles = {}
    counts = defaultdict(int)
    total = 0

    try:
        for note in notes:
            month = _month_for_note(note)
            for country in note["countries"]:
                key = (country, month)
                path = data_dir / country / f"{month}.json"
                path.parent.mkdir(parents=True, exist_ok=True)

                handle = handles.get(key)
                if handle is None:
                    handle = path.open("w", encoding="utf-8")
                    handle.write("[")
                    handles[key] = handle
                elif counts[key]:
                    handle.write(",")

                json.dump(note, handle, ensure_ascii=False, separators=(",", ":"))
                counts[key] += 1
            total += 1
    finally:
        for handle in handles.values():
            handle.write("]")
            handle.close()

    countries = defaultdict(list)
    for (country, month), count in counts.items():
        countries[country].append({"month": month, "count": count})

    index = {
        "total": total,
        "countries": [
            {
                "code": code,
                "count": sum(item["count"] for item in months),
                "months": sorted(months, key=lambda item: item["month"]),
            }
            for code, months in sorted(countries.items())
        ],
    }
    (data_dir / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    (output / "index.html").write_text(generate_html(title), encoding="utf-8")
    return total, len(countries), len(counts)


def generate_html(title):

    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
:root {{
  --bg: #f6f8fa;
  --card: #ffffff;
  --border: #d0d7de;
  --text: #24292f;
  --muted: #57606a;
  --accent: #0969da;
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  background: var(--bg);
  color: var(--text);
}}
header {{
  position: sticky;
  top: 0;
  z-index: 10;
  padding: 16px 24px;
  background: var(--card);
  border-bottom: 1px solid var(--border);
}}
h1 {{
  margin: 0 0 12px;
  font-size: 20px;
}}
.filters {{
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: flex-end;
}}
.filter {{
  display: flex;
  flex-direction: column;
  gap: 4px;
}}
.filter label {{
  font-size: 12px;
  color: var(--muted);
}}
input, select, button {{
  padding: 6px 8px;
  border: 1px solid var(--border);
  border-radius: 6px;
  font-size: 14px;
}}
input[type="text"], input[type="date"] {{
  min-width: 160px;
}}
button {{
  background: var(--accent);
  color: #fff;
  border: none;
  cursor: pointer;
}}
button:hover {{
  background: #0a5bc4;
}}
button.secondary {{
  background: #fff;
  color: var(--text);
  border: 1px solid var(--border);
}}
button.secondary:hover {{
  background: #f3f4f6;
}}
.stats {{
  margin-top: 8px;
  font-size: 13px;
  color: var(--muted);
}}
main {{
  max-width: 960px;
  margin: 0 auto;
  padding: 16px;
}}

/* ---- Chart card ---- */
.chart-card {{
  margin-bottom: 16px;
  padding: 16px;
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 8px;
  box-shadow: 0 1px 2px rgba(0,0,0,0.04);
}}
.chart-header {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 12px;
}}
.chart-header h2 {{
  margin: 0;
  font-size: 15px;
  font-weight: 600;
}}
.chart-controls {{
  display: flex;
  gap: 16px;
  align-items: center;
  font-size: 13px;
  color: var(--muted);
  flex-wrap: wrap;
}}
.chart-controls label {{
  display: flex;
  align-items: center;
  gap: 6px;
}}
.chart-controls select {{
  padding: 4px 6px;
  font-size: 13px;
}}
.chart-controls input[type="range"] {{
  width: 120px;
  vertical-align: middle;
  accent-color: var(--accent);
}}
.chart-wrap {{
  position: relative;
  height: 220px;
  margin: 0 -4px;
}}
.chart-wrap canvas {{
  width: 100%;
  height: 100%;
  display: block;
  cursor: crosshair;
}}

/* ---- Notes ---- */
.note {{
  margin-bottom: 16px;
  padding: 16px;
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 8px;
  box-shadow: 0 1px 2px rgba(0,0,0,0.04);
}}
.note-header {{
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
  align-items: baseline;
  margin-bottom: 8px;
}}
.note-date {{
  color: var(--muted);
  font-size: 14px;
  cursor: help;
}}
.note-user {{
  font-weight: 600;
}}
.note-country {{
  padding: 2px 8px;
  border-radius: 999px;
  background: #ddf4ff;
  color: #0969da;
  font-size: 12px;
}}
.note-text {{
  margin: 8px 0;
  line-height: 1.5;
  white-space: pre-wrap;
}}
.note-meta {{
  margin-top: 8px;
  font-size: 12px;
  color: var(--muted);
}}
.note-meta a {{
  color: var(--accent);
  text-decoration: none;
}}
.note-meta a:hover {{
  text-decoration: underline;
}}
.comments {{
  margin-top: 12px;
  padding-top: 8px;
  border-top: 1px solid var(--border);
}}
.comments summary {{
  cursor: pointer;
  color: var(--accent);
  font-size: 14px;
}}
.comment {{
  margin-top: 8px;
  padding-left: 12px;
  border-left: 2px solid var(--border);
}}
.comment-header {{
  font-size: 13px;
  color: var(--muted);
}}
.comment-text {{
  margin-top: 2px;
  line-height: 1.4;
  white-space: pre-wrap;
}}
.empty {{
  padding: 40px;
  text-align: center;
  color: var(--muted);
}}
.show-more-wrap {{
  display: flex;
  justify-content: center;
  padding: 16px 0;
}}
#show-more {{
  padding: 10px 20px;
  font-size: 14px;
}}
</style>
</head>
<body>
<header>
  <nav style="display:flex;gap:16px;flex-wrap:wrap;margin-bottom:12px;font-size:13px;">
    <a href="../" style="color:var(--accent);text-decoration:none;">OSM Notes</a>
    <a href="../dupl/" style="color:var(--accent);text-decoration:none;">Дубликаты</a>
  </nav>
  <h1>{title}</h1>
  <div class="filters">
    <div class="filter">
      <label for="regex">Regex по тексту заметки</label>
      <input type="text" id="regex" placeholder="например, дорога|тротуар">
      <label style="font-size:12px;color:var(--muted);">
        <input type="checkbox" id="case-insensitive" checked> Без учёта регистра
      </label>
      <span id="regex-error" style="color:#cf222e;font-size:12px;"></span>
    </div>
    <div class="filter">
      <label for="exclude-users">Исключить пользователей (через запятую)</label>
      <input type="text" id="exclude-users" placeholder="user1, user2">
    </div>
    <div class="filter">
      <label for="date-from">Дата с</label>
      <input type="date" id="date-from">
    </div>
    <div class="filter">
      <label for="date-to">Дата по</label>
      <input type="date" id="date-to">
    </div>
    <div class="filter">
      <label for="country">Страна</label>
      <select id="country"><option value="">Выберите страну</option></select>
    </div>
    <button id="search" type="button">Найти</button>
    <button id="reset" type="button" class="secondary">Сбросить</button>
  </div>
  <div class="stats" id="stats"></div>
</header>
<main>
  <section class="chart-card">
    <div class="chart-header">
      <h2>Динамика открытия заметок</h2>
      <div class="chart-controls">
        <label>Гранулярность
          <select id="chart-granularity">
            <option value="auto" selected>Авто</option>
            <option value="1">День</option>
            <option value="7">Неделя</option>
            <option value="30">Месяц</option>
          </select>
        </label>
        <label>Сглаживание
          <input type="range" id="smooth-window" min="1" max="31" step="2" value="3">
          <span id="smooth-label">3</span>
        </label>
      </div>
    </div>
    <div class="chart-wrap">
      <canvas id="chart" aria-label="График количества заметок по дате открытия"></canvas>
    </div>
  </section>
  <div id="notes-list"></div>
</main>


<script>
(function () {{
  "use strict";

  var PAGE_SIZE = 50;

  var notes = [];
  var indexData = null;
  var segmentCache = new Map();
  var searchGeneration = 0;

  // ---- Утилиты форматирования ----
  var rtf = (typeof Intl !== "undefined" && Intl.RelativeTimeFormat)
    ? new Intl.RelativeTimeFormat("ru", {{ numeric: "auto" }})
    : null;

  function relativeTimeFromMs(ms) {{
    if (!rtf) return new Date(ms).toLocaleString("ru-RU");
    var diff = ms - Date.now();
    var seconds = Math.round(diff / 1000);
    var minutes = Math.round(seconds / 60);
    var hours = Math.round(minutes / 60);
    var days = Math.round(hours / 24);
    var months = Math.round(days / 30.44);
    var years = Math.round(days / 365.25);
    if (Math.abs(years) >= 1) return rtf.format(years, "year");
    if (Math.abs(months) >= 1) return rtf.format(months, "month");
    if (Math.abs(days) >= 1) return rtf.format(days, "day");
    if (Math.abs(hours) >= 1) return rtf.format(hours, "hour");
    if (Math.abs(minutes) >= 1) return rtf.format(minutes, "minute");
    return rtf.format(seconds, "second");
  }}

  function absoluteTimeFromMs(ms) {{
    try {{
      return new Date(ms).toLocaleString("ru-RU", {{ dateStyle: "long", timeStyle: "short" }});
    }} catch (e) {{
      return new Date(ms).toLocaleString("ru-RU");
    }}
  }}

  function plural(n, forms) {{
    var n10 = n % 10, n100 = n % 100;
    if (n10 === 1 && n100 !== 11) return forms[0];
    if (n10 >= 2 && n10 <= 4 && (n100 < 10 || n100 >= 20)) return forms[1];
    return forms[2];
  }}

  // ---- Предвычисление полей после загрузки очередного набора ----
  function prepareNotes(items) {{
    for (var i = 0; i < items.length; i++) {{
      var n = items[i];
      var ms = Date.parse(n.date);
      if (isNaN(ms)) ms = 0;
      n._dateMs = ms;
      n._relDate = relativeTimeFromMs(ms);
      n._absDate = absoluteTimeFromMs(ms);

      var users = [n.opener];
      var comments = n.comments || [];
      for (var j = 0; j < comments.length; j++) {{
        var c = comments[j];
        var cms = Date.parse(c.date);
        if (isNaN(cms)) cms = ms;
        c._dateMs = cms;
        c._relDate = relativeTimeFromMs(cms);
        c._absDate = absoluteTimeFromMs(cms);
        users.push(c.user);
      }}
      for (var k = 0; k < users.length; k++) {{
        users[k] = String(users[k]).toLowerCase();
      }}
      n._usersLower = users;
    }}
  }}

  // ---- Элементы управления ----
  var list = document.getElementById("notes-list");
  var stats = document.getElementById("stats");
  var regexInput = document.getElementById("regex");
  var caseInsensitive = document.getElementById("case-insensitive");
  var excludeInput = document.getElementById("exclude-users");
  var dateFrom = document.getElementById("date-from");
  var dateTo = document.getElementById("date-to");
  var countrySelect = document.getElementById("country");
  var searchBtn = document.getElementById("search");
  var resetBtn = document.getElementById("reset");
  var regexError = document.getElementById("regex-error");

  // ---- Модуль графика ----
  var Chart = (function () {{
    var PAD = {{ top: 20, right: 16, bottom: 32, left: 48 }};
    var canvas = null, ctx = null;
    var state = null;
    var hover = null;
    var rafPending = false;

    var _notes = null;
    var _granSetting = "auto";
    var _granMs = 7 * 86400000;
    var _smoothWin = 3;

    function init(el) {{
      canvas = el;
      ctx = canvas.getContext("2d");
      canvas.addEventListener("mousemove", onMove);
      canvas.addEventListener("mouseleave", onLeave);
      if (window.ResizeObserver) {{
        new ResizeObserver(requestDraw).observe(canvas);
      }} else {{
        window.addEventListener("resize", requestDraw);
      }}
    }}

    function computeAutoGranMs() {{
      if (!_notes || !_notes.length) return 7 * 86400000;
      var minMs = Infinity, maxMs = -Infinity;
      for (var i = 0; i < _notes.length; i++) {{
        var m = _notes[i]._dateMs;
        if (m < minMs) minMs = m;
        if (m > maxMs) maxMs = m;
      }}
      var spanDays = (maxMs - minMs) / 86400000;
      if (spanDays <= 120) return 86400000;
      if (spanDays <= 3 * 365) return 7 * 86400000;
      return 30 * 86400000;
    }}

    function getGranMs() {{
      if (_granSetting === "auto") return computeAutoGranMs();
      return parseInt(_granSetting, 10) * 86400000;
    }}

    function rebin() {{
      if (!_notes || !_notes.length) {{
        state = null;
        hover = null;
        requestDraw();
        return;
      }}
      _granMs = getGranMs();
      var binMs = _granMs;
      var minMs = Infinity, maxMs = -Infinity;
      for (var i = 0; i < _notes.length; i++) {{
        var m = _notes[i]._dateMs;
        if (m < minMs) minMs = m;
        if (m > maxMs) maxMs = m;
      }}
      var startMs = Math.floor(minMs / binMs) * binMs;
      var endMs = Math.ceil((maxMs + 1) / binMs) * binMs;
      var n = Math.max(1, Math.round((endMs - startMs) / binMs));

      // Оптимизация: типизированный массив вместо обычного
      var raw = new Uint32Array(n);
      for (var i = 0; i < _notes.length; i++) {{
        var idx = Math.floor((_notes[i]._dateMs - startMs) / binMs);
        if (idx >= 0 && idx < n) raw[idx]++;
      }}

      state = {{ raw: raw, smooth: raw, startMs: startMs, binMs: binMs, n: n }};
      applySmoothing();
      requestDraw();
    }}

    // O(n) сглаживание через префиксные суммы
    function applySmoothing() {{
      if (!state) return;
      var n = state.n;
      var win = Math.max(1, Math.min(_smoothWin, n));
      if (win <= 1) {{
        state.smooth = state.raw;
        return;
      }}
      var half = Math.floor(win / 2);
      var prefix = new Float64Array(n + 1);
      for (var i = 0; i < n; i++) prefix[i + 1] = prefix[i] + state.raw[i];
      var out = new Float32Array(n);
      for (var i = 0; i < n; i++) {{
        var lo = Math.max(0, i - half);
        var hi = Math.min(n, i + half + 1);
        out[i] = (prefix[hi] - prefix[lo]) / (hi - lo);
      }}
      state.smooth = out;
    }}

    function setNotes(ns) {{
      _notes = ns;
      rebin();
    }}

    function setGranularity(setting) {{
      _granSetting = setting;
      rebin();
    }}

    function setSmoothing(win) {{
      _smoothWin = win;
      applySmoothing();
      requestDraw();
    }}

    function requestDraw() {{
      if (rafPending) return;
      rafPending = true;
      requestAnimationFrame(function () {{
        rafPending = false;
        draw();
      }});
    }}

    function niceMax(maxVal, ticks) {{
      if (maxVal <= 0) return ticks;
      var rough = maxVal / ticks;
      var exp = Math.pow(10, Math.floor(Math.log10(rough)));
      var f = rough / exp;
      var nf;
      if (f <= 1) nf = 1;
      else if (f <= 2) nf = 2;
      else if (f <= 5) nf = 5;
      else nf = 10;
      return nf * exp * ticks;
    }}

    function fmtY(v, step) {{
      if (step >= 1) return String(Math.round(v));
      return v.toFixed(1);
    }}

    function fmtDate(ms, spanDays) {{
      var d = new Date(ms);
      if (spanDays > 730) {{
        return String(d.getFullYear());
      }} else if (spanDays > 120) {{
        var m = ["янв","фев","мар","апр","май","июн","июл","авг","сен","окт","ноя","дек"];
        return m[d.getMonth()] + " " + String(d.getFullYear()).slice(2);
      }} else {{
        return String(d.getDate()).padStart(2, "0") + "." +
               String(d.getMonth() + 1).padStart(2, "0");
      }}
    }}

    function fmtDateFull(ms) {{
      var d = new Date(ms);
      var m = ["января","февраля","марта","апреля","мая","июня","июля",
               "августа","сентября","октября","ноября","декабря"];
      return d.getDate() + " " + m[d.getMonth()] + " " + d.getFullYear();
    }}

    function roundRect(c, x, y, w, h, r) {{
      c.beginPath();
      c.moveTo(x + r, y);
      c.arcTo(x + w, y, x + w, y + h, r);
      c.arcTo(x + w, y + h, x, y + h, r);
      c.arcTo(x, y + h, x, y, r);
      c.arcTo(x, y, x + w, y, r);
      c.closePath();
    }}

    function draw() {{
      if (!canvas) return;
      var W = canvas.clientWidth;
      var H = canvas.clientHeight;
      if (!W || !H) return;

      var dpr = window.devicePixelRatio || 1;
      var cw = Math.round(W * dpr);
      var ch = Math.round(H * dpr);
      if (canvas.width !== cw || canvas.height !== ch) {{
        canvas.width = cw;
        canvas.height = ch;
      }}
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, W, H);

      var plotL = PAD.left, plotT = PAD.top;
      var plotW = W - PAD.left - PAD.right;
      var plotH = H - PAD.top - PAD.bottom;
      if (plotW <= 0 || plotH <= 0) return;

      ctx.font = "11px -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif";

      if (!state) {{
        ctx.fillStyle = "#57606a";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText("Нет данных для отображения", W / 2, H / 2);
        return;
      }}

      var raw = state.raw, smooth = state.smooth;
      var startMs = state.startMs, binMs = state.binMs, n = state.n;

      var maxVal = 0;
      for (var i = 0; i < n; i++) {{
        if (raw[i] > maxVal) maxVal = raw[i];
        if (smooth[i] > maxVal) maxVal = smooth[i];
      }}
      var yTicks = 4;
      var yMax = niceMax(maxVal, yTicks) || 1;
      var yStep = yMax / yTicks;

      function xFor(i) {{
        if (n === 1) return plotL + plotW / 2;
        return plotL + (i / (n - 1)) * plotW;
      }}
      function yFor(v) {{
        return plotT + plotH - (v / yMax) * plotH;
      }}

      // ---- Сетка ----
      ctx.strokeStyle = "#eaeef2";
      ctx.lineWidth = 1;
      ctx.fillStyle = "#57606a";
      ctx.textAlign = "right";
      ctx.textBaseline = "middle";
      for (var t = 0; t <= yTicks; t++) {{
        var v = yStep * t;
        var y = Math.round(yFor(v)) + 0.5;
        ctx.beginPath();
        ctx.moveTo(plotL, y);
        ctx.lineTo(plotL + plotW, y);
        ctx.stroke();
        ctx.fillText(fmtY(v, yStep), plotL - 6, yFor(v));
      }}

      // ---- Ось X ----
      var spanDays = (n * binMs) / 86400000;
      ctx.textAlign = "center";
      ctx.textBaseline = "top";

      if (n === 1) {{
        var midMs = startMs + binMs / 2;
        ctx.fillText(fmtDateFull(midMs), plotL + plotW / 2, plotT + plotH + 6);
      }} else {{
        var xTickCount = Math.min(8, Math.max(2, Math.floor(plotW / 100)));
        for (var t = 0; t <= xTickCount; t++) {{
          var frac = t / xTickCount;
          var i = Math.round(frac * (n - 1));
          var ms = startMs + i * binMs;
          ctx.fillText(fmtDate(ms, spanDays), plotL + frac * plotW, plotT + plotH + 6);
        }}
      }}

      // ---- Сырые данные (заливка) ----
      if (n > 1) {{
        ctx.fillStyle = "rgba(9, 105, 218, 0.12)";
        ctx.beginPath();
        ctx.moveTo(xFor(0), yFor(0));
        for (var i = 0; i < n; i++) ctx.lineTo(xFor(i), yFor(raw[i]));
        ctx.lineTo(xFor(n - 1), yFor(0));
        ctx.closePath();
        ctx.fill();
      }}

      // ---- Сглаженная линия ----
      ctx.strokeStyle = "#0969da";
      ctx.lineWidth = 2;
      ctx.lineJoin = "round";
      ctx.lineCap = "round";
      if (n === 1) {{
        ctx.fillStyle = "#0969da";
        ctx.beginPath();
        ctx.arc(xFor(0), yFor(smooth[0]), 3.5, 0, Math.PI * 2);
        ctx.fill();
      }} else {{
        ctx.beginPath();
        for (var i = 0; i < n; i++) {{
          var x = xFor(i), y = yFor(smooth[i]);
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }}
        ctx.stroke();
      }}

      // ---- Hover ----
      if (hover !== null && hover >= 0 && hover < n) {{
        var x = xFor(hover);
        ctx.strokeStyle = "rgba(87, 96, 106, 0.35)";
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(x + 0.5, plotT);
        ctx.lineTo(x + 0.5, plotT + plotH);
        ctx.stroke();

        ctx.fillStyle = "#0969da";
        ctx.beginPath();
        ctx.arc(x, yFor(smooth[hover]), 3.5, 0, Math.PI * 2);
        ctx.fill();

        var ms = startMs + hover * binMs + binMs / 2;
        var rawVal = raw[hover];
        var text = fmtDateFull(ms) + " — " + rawVal + " " +
                   plural(rawVal, ["заметка", "заметки", "заметок"]);
        if (_smoothWin > 1 && n > 1) {{
          var smoothVal = smooth[hover];
          text += " (сглаж. " + (smoothVal < 10 ? smoothVal.toFixed(1) : Math.round(smoothVal)) + ")";
        }}

        ctx.font = "12px -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif";
        var tw = ctx.measureText(text).width;
        var boxW = tw + 12;
        var boxH = 22;
        var tx = x - boxW / 2;
        if (tx < 4) tx = 4;
        if (tx + boxW > W - 4) tx = W - 4 - boxW;
        var ty = plotT + 4;

        ctx.fillStyle = "rgba(36, 41, 47, 0.92)";
        roundRect(ctx, tx, ty, boxW, boxH, 4);
        ctx.fill();
        ctx.fillStyle = "#fff";
        ctx.textAlign = "left";
        ctx.textBaseline = "middle";
        ctx.fillText(text, tx + 6, ty + boxH / 2);
      }}
    }}

    function onMove(e) {{
      if (!state) return;
      var rect = canvas.getBoundingClientRect();
      var x = e.clientX - rect.left;
      var plotW = rect.width - PAD.left - PAD.right;
      if (x < PAD.left || x > PAD.left + plotW) {{
        if (hover !== null) {{ hover = null; requestDraw(); }}
        return;
      }}
      var frac = (x - PAD.left) / plotW;
      var idx = state.n === 1 ? 0 : Math.round(frac * (state.n - 1));
      if (idx < 0) idx = 0;
      if (idx >= state.n) idx = state.n - 1;
      if (hover !== idx) {{
        hover = idx;
        requestDraw();
      }}
    }}

    function onLeave() {{
      if (hover !== null) {{ hover = null; requestDraw(); }}
    }}

    return {{
      init: init,
      setNotes: setNotes,
      setGranularity: setGranularity,
      setSmoothing: setSmoothing,
      getGranularityMs: getGranMs
    }};
  }})();

  // ---- Кэш DOM-узлов заметок ----
  var elementCache = new Map();

  function buildNoteElement(n) {{
    var article = document.createElement("article");
    article.className = "note";

    var header = document.createElement("div");
    header.className = "note-header";

    var dateSpan = document.createElement("span");
    dateSpan.className = "note-date";
    dateSpan.title = n._absDate;
    dateSpan.textContent = n._relDate;
    header.appendChild(dateSpan);

    var userSpan = document.createElement("span");
    userSpan.className = "note-user";
    userSpan.textContent = n.opener;
    header.appendChild(userSpan);

    for (var ci = 0; ci < n.countries.length; ci++) {{
      var badge = document.createElement("span");
      badge.className = "note-country";
      badge.textContent = n.countries[ci];
      header.appendChild(badge);
    }}
    article.appendChild(header);

    var text = document.createElement("div");
    text.className = "note-text";
    text.textContent = n.text;
    article.appendChild(text);

    var meta = document.createElement("div");
    meta.className = "note-meta";

    var linkNote = document.createElement("a");
    linkNote.href = "https://www.openstreetmap.org/note/" + encodeURIComponent(n.id);
    linkNote.target = "_blank";
    linkNote.rel = "noopener";
    linkNote.textContent = "Заметка #" + n.id;
    meta.appendChild(linkNote);

    meta.appendChild(document.createTextNode(" · "));

    var linkGeo = document.createElement("a");
    linkGeo.href = "https://www.openstreetmap.org/?mlat=" + n.lat +
                   "&mlon=" + n.lon +
                   "#map=19/" + n.lat + "/" + n.lon;
    linkGeo.target = "_blank";
    linkGeo.rel = "noopener";
    linkGeo.textContent = n.lat.toFixed(5) + ", " + n.lon.toFixed(5);
    meta.appendChild(linkGeo);

    article.appendChild(meta);

    if (n.comments && n.comments.length) {{
      var details = document.createElement("details");
      details.className = "comments";

      var summary = document.createElement("summary");
      summary.textContent = "Комментарии (" + n.comments.length + ")";
      details.appendChild(summary);

      var frag = document.createDocumentFragment();
      for (var j = 0; j < n.comments.length; j++) {{
        var c = n.comments[j];
        var cdiv = document.createElement("div");
        cdiv.className = "comment";

        var ch = document.createElement("div");
        ch.className = "comment-header";

        var cu = document.createElement("span");
        cu.className = "comment-user";
        cu.textContent = c.user;
        ch.appendChild(cu);

        ch.appendChild(document.createTextNode(" "));

        var cd = document.createElement("span");
        cd.className = "comment-date";
        cd.title = c._absDate;
        cd.textContent = c._relDate;
        ch.appendChild(cd);

        cdiv.appendChild(ch);

        var ct = document.createElement("div");
        ct.className = "comment-text";
        ct.textContent = c.text;
        cdiv.appendChild(ct);

        frag.appendChild(cdiv);
      }}
      details.appendChild(frag);
      article.appendChild(details);
    }}

    return article;
  }}

  function getNoteElement(n) {{
    var el = elementCache.get(n.id);
    if (!el) {{
      el = buildNoteElement(n);
      elementCache.set(n.id, el);
    }}
    return el;
  }}

  // ---- Состояние ----
  var currentFiltered = [];
  var renderedCount = 0;
  var showMoreWrap = null;
  var showMoreBtn = null;

  function appendMore() {{
    if (showMoreWrap && showMoreWrap.parentNode) {{
      showMoreWrap.parentNode.removeChild(showMoreWrap);
    }}

    var end = Math.min(renderedCount + PAGE_SIZE, currentFiltered.length);
    var frag = document.createDocumentFragment();
    for (var i = renderedCount; i < end; i++) {{
      frag.appendChild(getNoteElement(currentFiltered[i]));
    }}
    list.appendChild(frag);
    renderedCount = end;

    if (renderedCount < currentFiltered.length) {{
      if (!showMoreWrap) {{
        showMoreWrap = document.createElement("div");
        showMoreWrap.className = "show-more-wrap";
        showMoreBtn = document.createElement("button");
        showMoreBtn.type = "button";
        showMoreBtn.id = "show-more";
        showMoreBtn.addEventListener("click", appendMore);
        showMoreWrap.appendChild(showMoreBtn);
      }}
      var remaining = currentFiltered.length - renderedCount;
      showMoreBtn.textContent = "Показать ещё " +
        Math.min(PAGE_SIZE, remaining) + " из " + remaining;
      list.appendChild(showMoreWrap);
    }}
  }}

  function renderResults() {{
    renderedCount = 0;
    if (list.replaceChildren) {{
      list.replaceChildren();
    }} else {{
      while (list.firstChild) list.removeChild(list.firstChild);
    }}

    stats.textContent = "Показано заметок: " + currentFiltered.length +
                       " из " + notes.length;

    if (currentFiltered.length === 0) {{
      var empty = document.createElement("div");
      empty.className = "empty";
      empty.textContent = "Нет заметок, соответствующих фильтрам.";
      list.appendChild(empty);
      return;
    }}

    appendMore();
  }}

  async function loadSelectedNotes(country, fromMs, toMs) {{
    if (!indexData) throw new Error("Индекс данных ещё не загружен");
    if (!country) return [];

    var selectedCountries = country === "*"
      ? indexData.countries
      : indexData.countries.filter(function (item) {{ return item.code === country; }});
    var requests = [];

    selectedCountries.forEach(function (item) {{
      item.months.forEach(function (segment) {{
        if (segment.month !== "unknown") {{
          var first = Date.parse(segment.month + "-01T00:00:00Z");
          var last = Date.parse(segment.month + "-31T23:59:59Z");
          if (fromMs !== null && last < fromMs) return;
          if (toMs !== null && first > toMs) return;
        }}
        var key = item.code + "/" + segment.month;
        if (!segmentCache.has(key)) {{
          var promise = fetch("data/" + key + ".json").then(function (response) {{
            if (!response.ok) throw new Error("Не удалось загрузить " + key + ": HTTP " + response.status);
            return response.json();
          }});
          segmentCache.set(key, promise);
        }}
        requests.push(segmentCache.get(key));
      }});
    }});

    var chunks = await Promise.all(requests);
    if (country !== "*") return chunks.reduce(function (all, chunk) {{ return all.concat(chunk); }}, []);

    var unique = new Map();
    chunks.forEach(function (chunk) {{
      chunk.forEach(function (note) {{ unique.set(String(note.id), note); }});
    }});
    return Array.from(unique.values());
  }}

  async function runSearch() {{
    var generation = ++searchGeneration;
    regexError.textContent = "";

    var regexStr = regexInput.value.trim();
    var excludeUsers = excludeInput.value
      .split(",")
      .map(function (s) {{ return s.trim().toLowerCase(); }})
      .filter(Boolean);

    var fromMs = dateFrom.value ? Date.parse(dateFrom.value + "T00:00:00") : null;
    var toMs = dateTo.value ? Date.parse(dateTo.value + "T23:59:59") : null;
    var country = countrySelect.value;

    var regex = null;
    if (regexStr) {{
      try {{
        regex = new RegExp(regexStr, caseInsensitive.checked ? "i" : "");
      }} catch (e) {{
        regexError.textContent = "Некорректное регулярное выражение";
        return;
      }}
    }}

    if (!country) {{
      stats.textContent = "Выберите страну или режим «Все страны».";
      list.textContent = "";
      Chart.setNotes([]);
      return;
    }}

    searchBtn.disabled = true;
    stats.textContent = "Загрузка данных...";
    try {{
      var loadedNotes = await loadSelectedNotes(country, fromMs, toMs);
      if (generation !== searchGeneration) return;
      notes = loadedNotes;
      prepareNotes(notes);
    }} catch (error) {{
      if (generation !== searchGeneration) return;
      stats.textContent = error.message;
      searchBtn.disabled = false;
      return;
    }}
    if (generation !== searchGeneration) return;
    searchBtn.disabled = false;

    var excludeSet = new Set(excludeUsers);
    var filtered = [];

    for (var i = 0; i < notes.length; i++) {{
      var n = notes[i];

      if (country !== "*" && n.countries.indexOf(country) === -1) continue;

      if (fromMs !== null && n._dateMs < fromMs) continue;
      if (toMs !== null && n._dateMs > toMs) continue;

      if (excludeSet.size) {{
        var hit = false;
        for (var u = 0; u < n._usersLower.length; u++) {{
          if (excludeSet.has(n._usersLower[u])) {{ hit = true; break; }}
        }}
        if (hit) continue;
      }}

      if (regex && !regex.test(n.text)) continue;

      filtered.push(n);
    }}

    filtered.sort(function (a, b) {{ return b._dateMs - a._dateMs; }});

    currentFiltered = filtered;
    renderResults();
    Chart.setNotes(filtered);
  }}

  // ---- Индекс стран загружается отдельно от заметок ----
  async function populateCountries() {{
    var response = await fetch("data/index.json");
    if (!response.ok) throw new Error("Не удалось загрузить индекс данных");
    indexData = await response.json();

    var all = document.createElement("option");
    all.value = "*";
    all.textContent = "Все страны";
    countrySelect.appendChild(all);

    indexData.countries.forEach(function (item) {{
      var option = document.createElement("option");
      option.value = item.code;
      option.textContent = item.code + " (" + item.count.toLocaleString("ru-RU") + ")";
      countrySelect.appendChild(option);
    }});
    stats.textContent = "Доступно стран: " + indexData.countries.length +
      ". Выберите регион для загрузки заметок.";
  }}

  // ---- Инициализация графика ----
  var chartGranularityEl = document.getElementById("chart-granularity");
  var smoothWindowEl = document.getElementById("smooth-window");
  var smoothLabelEl = document.getElementById("smooth-label");

  Chart.init(document.getElementById("chart"));

  chartGranularityEl.addEventListener("change", function () {{
    // Сохраняем абсолютное окно сглаживания при смене гранулярности
    var oldGranMs = Chart.getGranularityMs();
    var oldWin = parseInt(smoothWindowEl.value, 10);

    Chart.setGranularity(chartGranularityEl.value);

    var newGranMs = Chart.getGranularityMs();
    var newWin = Math.max(1, Math.round(oldWin * oldGranMs / newGranMs));
    if (newWin % 2 === 0) newWin++;
    newWin = Math.min(31, newWin);

    smoothWindowEl.value = newWin;
    smoothLabelEl.textContent = newWin;
    Chart.setSmoothing(newWin);
  }});

  smoothWindowEl.addEventListener("input", function () {{
    var v = parseInt(smoothWindowEl.value, 10);
    smoothLabelEl.textContent = v;
    Chart.setSmoothing(v);
  }});

  // ---- События ----
  searchBtn.addEventListener("click", runSearch);

  resetBtn.addEventListener("click", function () {{
    regexInput.value = "";
    caseInsensitive.checked = true;
    excludeInput.value = "";
    dateFrom.value = "";
    dateTo.value = "";
    runSearch();
  }});

  [regexInput, excludeInput, dateFrom, dateTo].forEach(function (input) {{
    input.addEventListener("keydown", function (e) {{
      if (e.key === "Enter") {{
        e.preventDefault();
        runSearch();
      }}
    }});
  }});

  caseInsensitive.addEventListener("change", runSearch);
  countrySelect.addEventListener("change", runSearch);

  // ---- Первичная загрузка только небольшого индекса ----
  populateCountries().catch(function (error) {{
    stats.textContent = error.message;
  }});
  renderResults();
  Chart.setNotes([]);
}})();
</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(
        description="Генерирует статический сайт по открытым заметкам OSM."
    )
    parser.add_argument(
        "--input",
        default="planet-notes-latest.osn",
        help="Путь к planet-notes-latest.osn",
    )
    parser.add_argument(
        "--output",
        default="site",
        help="Каталог выходного статического сайта (по умолчанию site)",
    )
    parser.add_argument(
        "--country",
        help="Ограничить генерацию одной страной, например DE",
    )
    args = parser.parse_args()

    title = "Открытые заметки OSM"
    if args.country:
        title += f" в стране {args.country}"
    else:
        title += " на территории стран"

    total, country_count, segment_count = generate_site(
        parse_notes(args.input, args.country),
        args.output,
        title,
        args.country,
    )
    print(
        f"Готово: {total} заметок, {country_count} стран, "
        f"{segment_count} месячных сегментов. Сайт: {args.output}/"
    )


if __name__ == "__main__":
    main()

