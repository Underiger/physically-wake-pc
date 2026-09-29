#!/usr/bin/env python3
"""手機網頁開機按鈕：GPIO17 (Pin 11) -> 470Ω -> PC817 -> PWR_SW
GET  /                        回傳控制頁面
GET  /state                   回傳鎖定狀態 {"locked": bool}
POST /                        短按電源鍵 0.3s（開機）
POST / {"action": "force"}    長按電源鍵 6s（強制關機）
POST / {"action": "lock"}     鎖定（拒絕 power / force，重開機後仍保留）
POST / {"action": "unlock"}   解鎖"""
import json
import threading
import time
from pathlib import Path

from flask import Flask, jsonify, request
from gpiozero import OutputDevice

ACTIONS = {
    "power": (0.3, "已送出開機訊號"),
    "force": (6, "已送出強制關機訊號"),
}
COOLDOWN_SECONDS = 5
STATE_FILE = Path(__file__).with_name("state.json")

app = Flask(__name__)
btn = OutputDevice(17, active_high=True, initial_value=False)
lock = threading.Lock()
last_press = 0.0


def load_locked():
    try:
        return bool(json.loads(STATE_FILE.read_text()).get("locked", False))
    except (OSError, ValueError):
        return False


def save_locked(value):
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps({"locked": value}))
    tmp.replace(STATE_FILE)


locked = load_locked()


def press(seconds):
    try:
        btn.on()
        time.sleep(seconds)
    finally:
        btn.off()


def who():
    return request.headers.get("Tailscale-User-Login", request.remote_addr)


@app.get("/state")
def state():
    return jsonify(locked=locked)


@app.route("/", methods=["GET", "POST"])
def index():
    global last_press, locked
    if request.method == "GET":
        return PAGE
    action = (request.get_json(silent=True) or {}).get("action", "power")
    if action in ("lock", "unlock"):
        locked = action == "lock"
        save_locked(locked)
        app.logger.warning("%s from %s", action, who())
        return jsonify(ok=True, locked=locked, msg="已鎖定" if locked else "已解鎖")
    if action not in ACTIONS:
        return jsonify(ok=False, msg="未知的動作"), 400
    if locked:
        return jsonify(ok=False, locked=True, msg="已鎖定，請先解鎖"), 423
    seconds, done_msg = ACTIONS[action]
    if not lock.acquire(blocking=False):
        return jsonify(ok=False, msg="正在觸發中，請稍候"), 429
    try:
        wait = COOLDOWN_SECONDS - (time.monotonic() - last_press)
        if wait > 0:
            return jsonify(ok=False, msg=f"冷卻中，{wait:.0f} 秒後再試"), 429
        app.logger.warning("%s (%ss) from %s", action, seconds, who())
        press(seconds)
        last_press = time.monotonic()
        return jsonify(ok=True, msg=done_msg)
    finally:
        lock.release()


PAGE = """<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover, user-scalable=no">
<meta name="theme-color" content="#0d1117">
<meta name="color-scheme" content="dark">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="PC 開機">
<title>PC 開機</title>
<style>
  :root { --bg:#0d1117; --fg:#e6edf3; --muted:#8b949e; --accent:#2ea043; --err:#f85149; --warn:#d29922; }
  * { box-sizing:border-box; -webkit-tap-highlight-color:transparent; }
  html, body { margin:0; height:100%; background:var(--bg); color:var(--fg);
    font-family:-apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans TC", sans-serif; }
  body { display:flex; flex-direction:column; align-items:center; justify-content:center; gap:2rem;
    min-height:100dvh; padding:env(safe-area-inset-top) 16px env(safe-area-inset-bottom);
    user-select:none; -webkit-user-select:none; }
  h1 { margin:0; font-size:1.1rem; font-weight:500; color:var(--muted); letter-spacing:.1em; }
  .row { display:grid; grid-template-columns:1fr auto 1fr; align-items:center; gap:14px; width:100%; }
  button { width:min(62vw, 62vh, 280px); aspect-ratio:1; border-radius:50%; border:4px solid var(--accent);
    background:radial-gradient(circle at 50% 40%, #1c2a22, #10161d); color:var(--fg);
    display:flex; flex-direction:column; align-items:center; justify-content:center; gap:.5rem;
    font-size:clamp(1.5rem, 7vw, 2.2rem); font-weight:700; cursor:pointer; touch-action:manipulation;
    box-shadow:0 0 40px rgba(46,160,67,.25); transition:transform .1s, opacity .2s, box-shadow .2s; }
  #btn { grid-column:2; }
  button svg { width:32%; height:auto; stroke:var(--accent); }
  button:active:not(:disabled) { transform:scale(.95); box-shadow:0 0 70px rgba(46,160,67,.5); }
  button:disabled { opacity:.45; cursor:not-allowed; box-shadow:none; }
  #lock { grid-column:3; justify-self:start; width:56px; border-width:2px; border-color:var(--muted);
    background:transparent; box-shadow:none; font-size:.7rem; font-weight:600; gap:2px; color:var(--muted); }
  #lock svg { width:22px; stroke:currentColor; }
  #lock:active { transform:scale(.92); box-shadow:none; }
  #lock[aria-pressed="true"] { border-color:var(--warn); color:var(--warn); background:rgba(210,153,34,.12); }
  #lock .shackle { transition:transform .2s; }
  #lock[aria-pressed="false"] .shackle { transform:translate(4px, -2px); }
  body.locked #btn { border-color:#30363d; }
  body.locked #btn svg { stroke:var(--muted); }
  #force { width:auto; aspect-ratio:auto; border-radius:999px; border:2px solid var(--err); background:transparent;
    flex-direction:row; padding:.8rem 1.6rem; min-height:48px; font-size:1rem; font-weight:600; color:var(--err); box-shadow:none; }
  #force:active:not(:disabled) { transform:scale(.97); background:rgba(248,81,73,.12); box-shadow:none; }
  #status { min-height:1.5em; font-size:1.05rem; text-align:center; color:var(--muted); }
  #status.ok { color:var(--accent); } #status.err { color:var(--err); } #status.busy { color:var(--warn); }
</style>
</head>
<body class="locked">
  <h1>TOMORI · 遠端開機</h1>
  <div class="row">
    <button id="btn" type="button" aria-label="開機" disabled>
      <svg viewBox="0 0 24 24" fill="none" stroke-width="2.2" stroke-linecap="round"><path d="M12 3v9"/><path d="M6.3 6.3a8 8 0 1 0 11.4 0"/></svg>
      <span id="label">開機</span>
    </button>
    <button id="lock" type="button" aria-pressed="true" aria-label="鎖定">
      <svg viewBox="0 0 24 24" fill="none" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="11" width="14" height="10" rx="2"/><path class="shackle" d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>
      <span id="lockLabel">已鎖</span>
    </button>
  </div>
  <div id="status" role="status" aria-live="polite">讀取狀態中…</div>
  <button id="force" type="button" disabled>強制關機（長按 6 秒）</button>
<script>
const $ = id => document.getElementById(id);
const btn = $('btn'), force = $('force'), lockBtn = $('lock'), st = $('status'), label = $('label'), lockLabel = $('lockLabel');
const COOLDOWN = 5;
let locked = true, busy = false, cooling = 0;
function show(msg, cls) { st.textContent = msg; st.className = cls || ''; }
function render() {
  btn.disabled = force.disabled = locked || busy || cooling > 0;
  label.textContent = cooling > 0 ? cooling + 's' : '開機';
  lockBtn.setAttribute('aria-pressed', locked);
  lockBtn.setAttribute('aria-label', locked ? '解鎖' : '鎖定');
  lockLabel.textContent = locked ? '已鎖' : '鎖定';
  document.body.classList.toggle('locked', locked);
}
function cooldown(sec) {
  cooling = sec; render();
  const tick = () => { if (--cooling > 0) setTimeout(tick, 1000); render(); };
  setTimeout(tick, 1000);
}
async function post(action) {
  const r = await fetch('/', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({action}) });
  const j = await r.json();
  if (typeof j.locked === 'boolean') locked = j.locked;
  return j;
}
async function refresh() {
  try {
    locked = (await (await fetch('/state')).json()).locked;
    render();
    if (!busy) show(locked ? '已鎖定，點右側鎖頭解鎖' : '準備就緒');
  } catch (e) { show('連線失敗：' + e.message, 'err'); }
}
async function send(action, busyMsg) {
  busy = true; render();
  show(busyMsg, 'busy');
  try {
    const j = await post(action);
    show(j.msg, j.ok ? 'ok' : 'err');
    if (navigator.vibrate && j.ok) navigator.vibrate(80);
  } catch (e) {
    show('連線失敗：' + e.message, 'err');
  }
  busy = false;
  cooldown(COOLDOWN);
}
btn.addEventListener('click', () => { if (!btn.disabled) send('power', '傳送中…'); });
force.addEventListener('click', () => {
  if (force.disabled) return;
  if (!confirm('確定要強制關機？\\n未儲存的工作將會遺失。')) return;
  send('force', '按住電源鍵中（6 秒）…');
});
lockBtn.addEventListener('click', async () => {
  try {
    await post(locked ? 'unlock' : 'lock');
    render();
    if (!busy) show(locked ? '已鎖定，點右側鎖頭解鎖' : '已解鎖', locked ? '' : 'ok');
  } catch (e) { show('連線失敗：' + e.message, 'err'); }
});
document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
refresh();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    try:
        app.run(host="127.0.0.1", port=5000, threaded=True)
    finally:
        btn.off()
        btn.close()
