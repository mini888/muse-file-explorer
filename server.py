#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本機檔案總管 v2：照雲端版重新設計，功能相同，跑在本機。

- 冷灰藍底色 + 青綠主色，淺色 / 深色模式切換
- 最上方是深色終端機風格的「執行程式」面板，可輸入命令（例如 ps aux）
- 左邊「快速位置」側欄：根目錄、家目錄、工作區、這個工具、暫存目錄
- 檔案列表 / 格狀切換、彩色檔案類型標籤、目錄統計（資料夾數、檔案數、合計大小）
- 瀏覽、開檔、Markdown / HTML 預覽、圖片、下載，唯讀不修改
- 只在本機（127.0.0.1）提供服務，不對外開放

用法：
    python3 server.py            # 在 http://127.0.0.1:8765 開啟
    python3 server.py --port 8899
    python3 server.py --root /home/hatch/workspace   # 限制在某個目錄下
"""
import argparse
import json
import mimetypes
import os
import subprocess
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

BASE_DIR = Path(__file__).resolve().parent
MAX_READ = 1024 * 1024  # 預覽最多讀 1 MB
RUN_TIMEOUT = 30  # 執行命令最多 30 秒
TEXT_EXTS = {
    ".txt", ".md", ".markdown", ".html", ".htm", ".css", ".js", ".mjs",
    ".json", ".xml", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".log",
    ".py", ".sh", ".bash", ".c", ".h", ".cpp", ".java", ".go", ".rs",
    ".csv", ".tsv", ".sql", ".env",
}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".ico"}

INDEX_HTML = r"""<!DOCTYPE html>
<html lang="zh-Hant-TW" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>檔案總管</title>
<link rel="icon" href="/folder.png">
<style>
  :root {
    --bg: #e8edf2; --surface: #ffffff; --surface2: #f4f7f9; --text: #1e293b;
    --muted: #64748b; --border: #dbe2ea; --accent: #0d9488; --accent-soft: #ccfbf1;
    --term-bg: #0f172a; --term-text: #e2e8f0; --term-dim: #94a3b8;
    --shadow: 0 1px 3px rgba(15, 23, 42, .08);
  }
  html[data-theme="dark"] {
    --bg: #0f172a; --surface: #1e293b; --surface2: #16213a; --text: #e2e8f0;
    --muted: #94a3b8; --border: #334155; --accent: #2dd4bf; --accent-soft: #134e4a;
    --shadow: 0 1px 3px rgba(0, 0, 0, .4);
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: "Plus Jakarta Sans", "Noto Sans TC", system-ui, -apple-system, "PingFang TC", "Microsoft JhengHei", sans-serif; background: var(--bg); color: var(--text); }
  header { display: flex; align-items: center; gap: 12px; padding: 12px 18px; background: var(--surface); border-bottom: 1px solid var(--border); }
  header img { width: 40px; height: 40px; border-radius: 10px; }
  header h1 { font-size: 20px; margin: 0; }
  header .sub { color: var(--muted); font-size: 13px; }
  header .spacer { flex: 1; }
  button { font-size: 14px; padding: 8px 12px; border: 1px solid var(--border); border-radius: 8px; background: var(--surface); color: var(--text); cursor: pointer; }
  button:hover { filter: brightness(.97); }
  button.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
  button.on { background: var(--accent); border-color: var(--accent); color: #fff; }
  /* 終端機面板 */
  .term { margin: 14px 18px 0; background: var(--term-bg); color: var(--term-text); border-radius: 12px; overflow: hidden; box-shadow: var(--shadow); }
  .term-bar { display: flex; align-items: center; gap: 8px; padding: 10px 14px; background: rgba(255,255,255,.06); }
  .dot { width: 12px; height: 12px; border-radius: 50%; }
  .dot.r { background: #f87171; } .dot.y { background: #facc15; } .dot.g { background: #4ade80; }
  .term-bar .title { font-size: 14px; font-weight: 600; }
  .term-bar .spacer { flex: 1; }
  .term-bar button { background: transparent; border-color: rgba(255,255,255,.25); color: var(--term-text); padding: 4px 10px; font-size: 13px; }
  .term-body { padding: 12px 14px; }
  .term-body.collapsed { display: none; }
  .term-out { font-family: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 13px; line-height: 1.55; white-space: pre-wrap; word-break: break-all; max-height: 260px; overflow: auto; margin: 0 0 10px; color: var(--term-text); }
  .term-out .dim { color: var(--term-dim); }
  .term-out .ok { color: #4ade80; } .term-out .err { color: #f87171; }
  .term-in { display: flex; gap: 8px; align-items: center; }
  .term-in .prompt { font-family: "JetBrains Mono", ui-monospace, monospace; color: #4ade80; font-weight: 700; }
  .term-in input { flex: 1; background: rgba(255,255,255,.08); border: 1px solid rgba(255,255,255,.2); border-radius: 8px; color: var(--term-text); padding: 9px 12px; font-family: "JetBrains Mono", ui-monospace, monospace; font-size: 14px; outline: none; }
  .term-in input:focus { border-color: var(--accent); }
  .chips { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 10px; }
  .chips button { background: rgba(255,255,255,.08); border-color: rgba(255,255,255,.2); color: var(--term-text); padding: 4px 10px; font-size: 12px; font-family: "JetBrains Mono", ui-monospace, monospace; }
  /* 主區 */
  .layout { display: grid; grid-template-columns: 220px minmax(0, 1fr); gap: 14px; padding: 14px 18px 18px; align-items: start; }
  @media (max-width: 900px) { .layout { grid-template-columns: 1fr; } }
  .side { background: var(--surface); border-radius: 12px; padding: 12px; box-shadow: var(--shadow); position: sticky; top: 12px; }
  .side h2 { font-size: 14px; margin: 2px 4px 10px; color: var(--muted); }
  .side button { display: block; width: 100%; text-align: left; margin-bottom: 6px; border-color: transparent; background: transparent; }
  .side button:hover, .side button.on { background: var(--accent-soft); border-color: var(--accent); }
  @media (max-width: 900px) { .side { position: static; } .side .ql { display: flex; gap: 6px; overflow-x: auto; } .side button { width: auto; white-space: nowrap; } }
  .stats { margin: 12px 4px 0; font-size: 13px; color: var(--muted); line-height: 1.7; border-top: 1px solid var(--border); padding-top: 10px; }
  .toolbar { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-bottom: 12px; }
  .toolbar input[type="text"], .toolbar input[type="search"] { font-size: 14px; padding: 8px 12px; border: 1px solid var(--border); border-radius: 8px; background: var(--surface); color: var(--text); }
  #pathbar { flex: 1; min-width: 200px; font-family: "JetBrains Mono", ui-monospace, monospace; }
  #crumbs { color: var(--muted); font-size: 13px; word-break: break-all; margin-bottom: 12px; }
  #crumbs a { color: var(--accent); cursor: pointer; text-decoration: none; }
  #crumbs a:hover { text-decoration: underline; }
  .panel { background: var(--surface); border-radius: 12px; padding: 8px 0; min-height: 300px; box-shadow: var(--shadow); margin-bottom: 14px; }
  .panel h2 { font-size: 15px; margin: 6px 14px; color: var(--muted); }
  table { width: 100%; border-collapse: collapse; font-size: 14px; }
  th, td { text-align: left; padding: 8px 14px; border-bottom: 1px solid var(--border); white-space: nowrap; }
  th { color: var(--muted); font-weight: 600; }
  td.name { white-space: normal; word-break: break-all; }
  tr.row { cursor: pointer; }
  tr.row:hover { background: var(--surface2); }
  tr.selected { background: var(--accent-soft); }
  .fname { display: flex; align-items: center; gap: 8px; }
  .fname img { width: 28px; height: 28px; flex: none; border-radius: 6px; }
  .tag { display: inline-flex; align-items: center; justify-content: center; min-width: 28px; height: 28px; padding: 0 6px; flex: none; border-radius: 6px; font-size: 11px; font-weight: 700; color: #fff; }
  .tag.dir { background: #f59e0b; } .tag.md { background: #0d9488; } .tag.html { background: #ea580c; }
  .tag.code { background: #6366f1; } .tag.img { background: #db2777; } .tag.doc { background: #0284c7; }
  .tag.other { background: #64748b; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 10px; padding: 6px 14px 14px; }
  .cell { border: 1px solid var(--border); border-radius: 10px; padding: 12px 8px; text-align: center; cursor: pointer; word-break: break-all; font-size: 13px; }
  .cell:hover { background: var(--surface2); }
  .cell.selected { border-color: var(--accent); background: var(--accent-soft); }
  .cell img { width: 44px; height: 44px; display: block; margin: 0 auto 8px; border-radius: 8px; }
  .cell .tag { margin-bottom: 8px; }
  .cell .meta { color: var(--muted); font-size: 12px; margin-top: 4px; }
  #preview { padding: 14px; overflow: auto; max-height: 70vh; }
  #preview pre { background: var(--surface2); padding: 12px; border-radius: 8px; overflow: auto; font-family: "JetBrains Mono", ui-monospace, monospace; font-size: 13px; line-height: 1.5; margin: 0; }
  #preview img { max-width: 100%; }
  #preview iframe { width: 100%; height: 55vh; border: 1px solid var(--border); border-radius: 8px; background: #fff; }
  #preview .meta { color: var(--muted); font-size: 13px; margin-bottom: 10px; }
  .tabs { display: flex; gap: 6px; margin-bottom: 10px; }
  .tabs button.on { background: var(--text); color: var(--bg); border-color: var(--text); }
  #status { padding: 0 18px 18px; color: var(--muted); font-size: 13px; }
  .empty { color: var(--muted); padding: 20px 14px; }
</style>
</head>
<body>
<header>
  <img src="/folder.png" alt="檔案總管圖示">
  <div><h1>檔案總管</h1><div class="sub">本機目錄瀏覽與檔案預覽 · 唯讀</div></div>
  <div class="spacer"></div>
  <button id="themeBtn" title="切換淺色 / 深色">🌓 深色</button>
</header>

<section class="term" aria-label="執行程式">
  <div class="term-bar">
    <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>
    <span class="title">執行程式</span>
    <span class="spacer"></span>
    <button id="termClear">清除結果</button>
    <button id="termToggle">收合</button>
  </div>
  <div class="term-body" id="termBody">
    <pre class="term-out" id="termOut"><span class="dim">輸入命令後按 Enter 或「執行」，結果會顯示在這裡。例如：ps aux、df -h、ls -la。命令在本機直接執行，最多等 30 秒。</span></pre>
    <div class="term-in">
      <span class="prompt">$</span>
      <input id="cmdInput" type="text" placeholder="輸入命令，例如 ps aux" aria-label="輸入命令">
      <button class="primary" id="runBtn">執行</button>
    </div>
    <div class="chips">
      <button data-cmd="ps aux">ps aux</button>
      <button data-cmd="df -h">df -h</button>
      <button data-cmd="ls -la">ls -la</button>
      <button data-cmd="pwd">pwd</button>
      <button data-cmd="ls -l /home/hatch">ls -l /home/hatch</button>
    </div>
  </div>
</section>

<div class="layout">
  <aside class="side">
    <h2>快速位置</h2>
    <div class="ql" id="quickList"></div>
    <div class="stats" id="stats">—</div>
  </aside>
  <div>
    <div class="toolbar">
      <button id="upBtn" title="上一層">⬆ 上一層</button>
      <input id="pathbar" type="text" value="/" aria-label="路徑">
      <button id="goBtn">前往</button>
      <input id="search" type="search" placeholder="在這個目錄搜尋檔名…" aria-label="搜尋檔名">
      <label><input type="checkbox" id="showHidden"> 顯示隱藏檔</label>
      <button id="viewList" class="on">列表</button>
      <button id="viewGrid">格狀</button>
      <button id="refreshBtn">重新整理</button>
    </div>
    <div id="crumbs"></div>
    <section class="panel">
      <h2 id="listTitle">目錄內容</h2>
      <div id="listWrap"></div>
      <div id="listEmpty" class="empty" hidden>這個目錄是空的。</div>
    </section>
    <section class="panel">
      <h2>檔案內容</h2>
      <div id="preview"><p class="empty">點一下檔案，就會在這裡顯示內容。支援文字檔、HTML、Markdown、程式碼和圖片。</p></div>
    </section>
  </div>
</div>
<div id="status"></div>
<script>
let currentPath = "/";
let entries = [];
let stats = null;
let selectedPath = null;
let viewMode = "list";
let quickLocs = [];
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const fmtSize = (n) => {
  if (n == null) return "—";
  if (n < 1024) return n + " B";
  if (n < 1024 * 1024) return (n / 1024).toFixed(1) + " KB";
  if (n < 1024 * 1024 * 1024) return (n / 1024 / 1024).toFixed(1) + " MB";
  return (n / 1024 / 1024 / 1024).toFixed(2) + " GB";
};
function tagFor(e) {
  if (e.is_dir) return '<span class="tag dir">📁</span>';
  const ext = (e.ext || "").toLowerCase();
  if (ext === ".md" || ext === ".markdown") return '<span class="tag md">MD</span>';
  if (ext === ".html" || ext === ".htm") return '<span class="tag html">&lt;/&gt;</span>';
  if ([".py", ".js", ".ts", ".sh", ".css", ".json", ".go", ".rs", ".java", ".c", ".cpp", ".sql"].includes(ext)) return '<span class="tag code">' + esc(ext.replace(".", "").toUpperCase().slice(0, 4)) + "</span>";
  if ([".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".ico"].includes(ext)) return '<span class="tag img">圖</span>';
  if ([".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt"].includes(ext)) return '<span class="tag doc">' + esc(ext.replace(".", "").toUpperCase().slice(0, 4)) + "</span>";
  return '<span class="tag other">' + esc((ext || "?").replace(".", "").toUpperCase().slice(0, 4)) + "</span>";
}
async function loadMeta() {
  const res = await fetch("/api/meta");
  const data = await res.json();
  quickLocs = data.locations || [];
  $("quickList").innerHTML = quickLocs.map((l) => '<button data-p="' + esc(l.path) + '">' + esc(l.label) + "</button>").join("");
  $("quickList").querySelectorAll("button").forEach((b) => b.onclick = () => load(b.dataset.p));
}
async function load(path) {
  $("status").textContent = "讀取中…";
  const res = await fetch("/api/list?path=" + encodeURIComponent(path));
  const data = await res.json();
  if (!res.ok) { $("status").textContent = "讀取失敗：" + (data.error || res.status); return; }
  currentPath = data.path;
  entries = data.entries;
  stats = data.stats;
  $("pathbar").value = data.path;
  renderCrumbs(data.path);
  renderList();
  $("stats").innerHTML = "資料夾 " + stats.dirs + " 個<br>檔案 " + stats.files + " 個<br>合計 " + fmtSize(stats.total_size);
  $("status").textContent = data.entries.length + " 個項目 · " + data.path;
}
function renderCrumbs(path) {
  const parts = path.split("/").filter(Boolean);
  let html = '<a data-p="/">根目錄</a>';
  let acc = "";
  parts.forEach((p) => { acc += "/" + p; html += " / <a data-p=\"" + esc(acc) + "\">" + esc(p) + "</a>"; });
  $("crumbs").innerHTML = html;
  $("crumbs").querySelectorAll("a").forEach((a) => a.onclick = () => load(a.dataset.p));
}
function filtered() {
  const q = $("search").value.trim().toLowerCase();
  const showHidden = $("showHidden").checked;
  return entries.filter((e) => (showHidden || !e.name.startsWith(".")) && (!q || e.name.toLowerCase().includes(q)));
}
function renderList() {
  const rows = filtered();
  $("listTitle").textContent = "目錄內容（" + rows.length + "）";
  $("listEmpty").hidden = rows.length > 0;
  const wrap = $("listWrap");
  if (viewMode === "grid") {
    wrap.innerHTML = '<div class="grid">' + rows.map((e) => {
      const icon = e.is_dir ? '<img src="/folder.png" alt="資料夾">' : tagFor(e);
      return '<div class="cell' + (selectedPath === e.path ? " selected" : "") + '" data-path="' + esc(e.path) + '" data-dir="' + (e.is_dir ? 1 : 0) + '">' + icon + "<div>" + esc(e.name) + "</div><div class='meta'>" + fmtSize(e.size) + " · " + esc(e.mtime || "—") + "</div></div>";
    }).join("") + "</div>";
  } else {
    wrap.innerHTML = '<table><thead><tr><th>名稱</th><th>大小</th><th>修改時間</th></tr></thead><tbody>' + rows.map((e) => {
      const icon = e.is_dir ? '<img src="/folder.png" alt="資料夾" style="width:28px;height:28px;border-radius:6px">' : tagFor(e);
      return '<tr class="row' + (selectedPath === e.path ? " selected" : "") + '" data-path="' + esc(e.path) + '" data-dir="' + (e.is_dir ? 1 : 0) + '">' +
        '<td class="name"><span class="fname">' + icon + "<span>" + esc(e.name) + "</span></span></td>" +
        "<td>" + fmtSize(e.size) + "</td><td>" + esc(e.mtime || "—") + "</td></tr>";
    }).join("") + "</tbody></table>";
  }
  wrap.querySelectorAll("[data-path]").forEach((el) => {
    el.onclick = () => { selectedPath = el.dataset.path; if (el.dataset.dir === "1") load(el.dataset.path); else previewFile(el.dataset.path); renderList(); };
  });
}
function mdToHtml(src) {
  return esc(src)
    .replace(/^### (.*)$/gm, "<h3>$1</h3>").replace(/^## (.*)$/gm, "<h2>$1</h2>").replace(/^# (.*)$/gm, "<h1>$1</h1>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>").replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/^\s*[-*] (.*)$/gm, "<li>$1</li>").replace(/(<li>.*<\/li>\n?)+/g, "<ul>$&</ul>")
    .replace(/\n\n/g, "</p><p>").replace(/^/, "<p>").replace(/$/, "</p>");
}
async function previewFile(path) {
  const box = $("preview");
  box.innerHTML = "<p class='empty'>讀取中…</p>";
  const res = await fetch("/api/read?path=" + encodeURIComponent(path));
  const data = await res.json();
  if (!res.ok) { box.innerHTML = "<p>讀取失敗：" + esc(data.error || res.status) + "</p>"; return; }
  const meta = "<div class='meta'>" + esc(data.name) + " · " + fmtSize(data.size) + (data.truncated ? " · 只顯示前 1 MB" : "") + "</div>";
  if (data.is_image) {
    box.innerHTML = meta + '<img src="/api/raw?path=' + encodeURIComponent(path) + '" alt="' + esc(data.name) + '">';
    return;
  }
  if (data.is_binary) {
    box.innerHTML = meta + "<p>這是二進位檔案，無法用文字預覽。</p><p><a href='/api/raw?path=" + encodeURIComponent(path) + "' download>下載檔案</a></p>";
    return;
  }
  const text = data.content || "";
  if (data.ext === ".md" || data.ext === ".markdown") {
    box.innerHTML = meta + '<div class="tabs"><button class="on" id="tabMd">預覽</button><button id="tabSrc">原始碼</button></div><div id="pvBody">' + mdToHtml(text) + "</div>";
    $("tabMd").onclick = () => { $("pvBody").innerHTML = mdToHtml(text); $("tabMd").classList.add("on"); $("tabSrc").classList.remove("on"); };
    $("tabSrc").onclick = () => { $("pvBody").innerHTML = "<pre>" + esc(text) + "</pre>"; $("tabSrc").classList.add("on"); $("tabMd").classList.remove("on"); };
  } else if (data.ext === ".html" || data.ext === ".htm") {
    box.innerHTML = meta + '<div class="tabs"><button class="on" id="tabSrc">原始碼</button><button id="tabView">網頁預覽</button></div><div id="pvBody"><pre>' + esc(text) + "</pre></div>";
    $("tabSrc").onclick = () => { $("pvBody").innerHTML = "<pre>" + esc(text) + "</pre>"; $("tabSrc").classList.add("on"); $("tabView").classList.remove("on"); };
    $("tabView").onclick = () => { $("pvBody").innerHTML = '<iframe sandbox src="/api/raw?path=' + encodeURIComponent(path) + '"></iframe>'; $("tabView").classList.add("on"); $("tabSrc").classList.remove("on"); };
  } else {
    box.innerHTML = meta + "<pre>" + esc(text) + "</pre>";
  }
}
async function runCommand(cmd) {
  cmd = (cmd || "").trim();
  if (!cmd) return;
  const out = $("termOut");
  out.innerHTML += "\n<span class='dim'>$ " + esc(cmd) + "</span>\n";
  out.innerHTML += "<span class='dim'>執行中…</span>\n";
  out.scrollTop = out.scrollHeight;
  try {
    const res = await fetch("/api/run", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ command: cmd }) });
    const data = await res.json();
    out.innerHTML = out.innerHTML.replace("<span class='dim'>執行中…</span>\n", "");
    if (!res.ok) { out.innerHTML += "<span class='err'>執行失敗：" + esc(data.error || res.status) + "</span>\n"; return; }
    out.innerHTML += esc(data.output || "(沒有輸出)") + "\n";
    out.innerHTML += data.exit_code === 0
      ? "<span class='ok'>結束碼 0 · 耗時 " + data.duration_ms + " ms</span>\n"
      : "<span class='err'>結束碼 " + data.exit_code + " · 耗時 " + data.duration_ms + " ms</span>\n";
  } catch (e) {
    out.innerHTML += "<span class='err'>執行失敗：" + esc(String(e)) + "</span>\n";
  }
  out.scrollTop = out.scrollHeight;
}
$("runBtn").onclick = () => { runCommand($("cmdInput").value); $("cmdInput").value = ""; $("cmdInput").focus(); };
$("cmdInput").addEventListener("keydown", (e) => { if (e.key === "Enter") { runCommand($("cmdInput").value); $("cmdInput").value = ""; } });
document.querySelectorAll(".chips button").forEach((b) => b.onclick = () => runCommand(b.dataset.cmd));
$("termClear").onclick = () => { $("termOut").innerHTML = '<span class="dim">已清除。輸入命令後按 Enter 或「執行」。</span>'; };
$("termToggle").onclick = () => {
  const body = $("termBody");
  body.classList.toggle("collapsed");
  $("termToggle").textContent = body.classList.contains("collapsed") ? "展開" : "收合";
};
$("themeBtn").onclick = () => {
  const html = document.documentElement;
  const dark = html.getAttribute("data-theme") !== "dark";
  html.setAttribute("data-theme", dark ? "dark" : "light");
  $("themeBtn").textContent = dark ? "☀️ 淺色" : "🌓 深色";
};
$("goBtn").onclick = () => load($("pathbar").value);
$("pathbar").addEventListener("keydown", (e) => { if (e.key === "Enter") load($("pathbar").value); });
$("refreshBtn").onclick = () => load(currentPath);
$("upBtn").onclick = async () => {
  const res = await fetch("/api/list?path=" + encodeURIComponent(currentPath));
  const data = await res.json();
  if (data.parent) load(data.parent);
};
$("search").oninput = renderList;
$("showHidden").onchange = renderList;
$("viewList").onclick = () => { viewMode = "list"; $("viewList").classList.add("on"); $("viewGrid").classList.remove("on"); renderList(); };
$("viewGrid").onclick = () => { viewMode = "grid"; $("viewGrid").classList.add("on"); $("viewList").classList.remove("on"); renderList(); };
loadMeta();
load("/");
</script>
</body>
</html>
"""


def is_binary(data: bytes) -> bool:
    return b"\x00" in data[:8192]


def fmt_time(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def safe_path(raw: str, root: Path) -> Path:
    p = Path(unquote(raw or "/")).expanduser()
    if not p.is_absolute():
        p = root / p
    p = p.resolve()
    if root != Path("/") and (p != root and root not in p.parents):
        raise ValueError("路徑超出允許範圍")
    return p


class Handler(BaseHTTPRequestHandler):
    root = Path("/")
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def _json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _bytes(self, data: bytes, content_type: str):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/":
                self._bytes(INDEX_HTML.encode("utf-8"), "text/html; charset=utf-8")
            elif parsed.path == "/folder.png":
                self._bytes((BASE_DIR / "folder.png").read_bytes(), "image/png")
            elif parsed.path == "/api/meta":
                self._api_meta()
            elif parsed.path == "/api/list":
                self._api_list(parsed)
            elif parsed.path == "/api/read":
                self._api_read(parsed)
            elif parsed.path == "/api/raw":
                self._api_raw(parsed)
            else:
                self._json({"error": "找不到這個路徑"}, 404)
        except ValueError as e:
            self._json({"error": str(e)}, 400)
        except FileNotFoundError:
            self._json({"error": "找不到這個檔案或目錄"}, 404)
        except PermissionError:
            self._json({"error": "沒有權限讀取，請換一個目錄"}, 403)
        except Exception as e:  # noqa: BLE001
            self._json({"error": f"讀取失敗：{e}"}, 500)

    def do_POST(self):
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/api/run":
                self._api_run()
            else:
                self._json({"error": "找不到這個路徑"}, 404)
        except Exception as e:  # noqa: BLE001
            self._json({"error": f"執行失敗：{e}"}, 500)

    def _api_meta(self):
        home = Path.home()
        self._json({
            "home": str(home),
            "locations": [
                {"label": "🏠 根目錄", "path": "/"},
                {"label": "🏡 家目錄", "path": str(home)},
                {"label": "💼 工作區", "path": str(home / "workspace")},
                {"label": "🗂 這個工具", "path": str(BASE_DIR)},
                {"label": "🕐 暫存目錄", "path": "/tmp"},
            ],
        })

    def _api_list(self, parsed):
        q = parse_qs(parsed.query)
        path = safe_path(q.get("path", ["/"])[0], self.root)
        if not path.is_dir():
            raise FileNotFoundError
        entries = []
        n_dirs = 0
        n_files = 0
        total = 0
        for item in sorted(path.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
            try:
                st = item.stat()
            except OSError:
                continue
            is_dir = item.is_dir()
            if is_dir:
                n_dirs += 1
            else:
                n_files += 1
                total += st.st_size
            entries.append({
                "name": item.name,
                "path": str(item),
                "is_dir": is_dir,
                "size": st.st_size if item.is_file() else None,
                "mtime": fmt_time(st.st_mtime),
                "ext": item.suffix.lower(),
            })
        parent = str(path.parent) if str(path.parent) != str(path) else None
        self._json({
            "path": str(path), "parent": parent, "entries": entries,
            "stats": {"dirs": n_dirs, "files": n_files, "total_size": total},
        })

    def _api_read(self, parsed):
        q = parse_qs(parsed.query)
        path = safe_path(q.get("path", [""])[0], self.root)
        if not path.is_file():
            raise FileNotFoundError
        data = path.read_bytes()[: MAX_READ + 1]
        truncated = len(data) > MAX_READ
        data = data[:MAX_READ]
        binary = is_binary(data)
        ext = path.suffix.lower()
        content = None
        if not binary:
            for enc in ("utf-8", "big5", "cp950", "latin-1"):
                try:
                    content = data.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
        self._json({
            "path": str(path), "name": path.name, "size": path.stat().st_size,
            "ext": ext, "is_binary": binary, "is_image": ext in IMAGE_EXTS,
            "truncated": truncated, "content": content,
        })

    def _api_raw(self, parsed):
        q = parse_qs(parsed.query)
        path = safe_path(q.get("path", [""])[0], self.root)
        if not path.is_file():
            raise FileNotFoundError
        ctype, _ = mimetypes.guess_type(str(path))
        self._bytes(path.read_bytes(), ctype or "application/octet-stream")

    def _api_run(self):
        length = int(self.headers.get("Content-Length") or 0)
        payload = json.loads(self.rfile.read(length) or b"{}")
        command = (payload.get("command") or "").strip()
        if not command:
            self._json({"error": "請輸入命令"}, 400)
            return
        start = time.time()
        try:
            proc = subprocess.run(
                ["bash", "-c", command],
                capture_output=True, text=True, timeout=RUN_TIMEOUT,
                cwd=str(self.root) if self.root != Path("/") else None,
            )
            output = (proc.stdout or "") + (proc.stderr or "")
            self._json({
                "command": command,
                "output": output.rstrip("\n"),
                "exit_code": proc.returncode,
                "duration_ms": int((time.time() - start) * 1000),
            })
        except subprocess.TimeoutExpired:
            self._json({
                "command": command,
                "output": f"命令超過 {RUN_TIMEOUT} 秒，已停止。",
                "exit_code": 124,
                "duration_ms": int((time.time() - start) * 1000),
            })


def main():
    ap = argparse.ArgumentParser(description="本機檔案總管")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--root", default="/", help="允許瀏覽的根目錄，預設為整台主機 /")
    args = ap.parse_args()
    Handler.root = Path(args.root).resolve()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"檔案總管已啟動：http://127.0.0.1:{args.port}")
    print(f"瀏覽範圍：{Handler.root}（只限本機連線，不對外開放）")
    print("按 Ctrl+C 停止。")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")


if __name__ == "__main__":
    main()
