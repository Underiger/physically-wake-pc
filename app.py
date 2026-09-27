#!/usr/bin/env python3
"""手機網頁開機按鈕：GPIO17 (Pin 11) -> 470Ω -> PC817 -> PWR_SW
GET  /                        回傳控制頁面
POST /                        短按電源鍵 0.3s（開機）
POST / {"action": "force"}    長按電源鍵 6s（強制關機）"""
import threading
import time

from flask import Flask, jsonify, request
from gpiozero import OutputDevice

ACTIONS = {
    "power": (0.3, "已送出開機訊號"),
    "force": (6, "已送出強制關機訊號"),
}
COOLDOWN_SECONDS = 5

app = Flask(__name__)
btn = OutputDevice(17, active_high=True, initial_value=False)
lock = threading.Lock()
last_press = 0.0


def press(seconds):
    try:
        btn.on()
        time.sleep(seconds)
    finally:
        btn.off()


@app.route("/", methods=["GET", "POST"])
def index():
    global last_press
    if request.method == "GET":
        return PAGE
    action = (request.get_json(silent=True) or {}).get("action", "power")
    if action not in ACTIONS:
        return jsonify(ok=False, msg="未知的動作"), 400
    seconds, done_msg = ACTIONS[action]
    if not lock.acquire(blocking=False):
        return jsonify(ok=False, msg="正在觸發中，請稍候"), 429
    try:
        wait = COOLDOWN_SECONDS - (time.monotonic() - last_press)
        if wait > 0:
            return jsonify(ok=False, msg=f"冷卻中，{wait:.0f} 秒後再試"), 429
        app.logger.warning("%s (%ss) from %s", action, seconds, request.headers.get("Tailscale-User-Login", request.remote_addr))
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
  button { width:min(62vw, 62vh, 280px); aspect-ratio:1; border-radius:50%; border:4px solid var(--accent);
    background:radial-gradient(circle at 50% 40%, #1c2a22, #10161d); color:var(--fg);
    display:flex; flex-direction:column; align-items:center; justify-content:center; gap:.5rem;
    font-size:clamp(1.5rem, 7vw, 2.2rem); font-weight:700; cursor:pointer; touch-action:manipulation;
    box-shadow:0 0 40px rgba(46,160,67,.25); transition:transform .1s, opacity .2s, box-shadow .2s; }
  button svg { width:32%; height:auto; stroke:var(--accent); }
  button:active:not(:disabled) { transform:scale(.95); box-shadow:0 0 70px rgba(46,160,67,.5); }
  button:disabled { opacity:.45; cursor:not-allowed; box-shadow:none; }
  #force { width:auto; aspect-ratio:auto; border-radius:999px; border:2px solid var(--err); background:transparent;
    flex-direction:row; padding:.8rem 1.6rem; min-height:48px; font-size:1rem; font-weight:600; color:var(--err); box-shadow:none; }
  #force:active:not(:disabled) { transform:scale(.97); background:rgba(248,81,73,.12); box-shadow:none; }
  #status { min-height:1.5em; font-size:1.05rem; text-align:center; color:var(--muted); }
  #status.ok { color:var(--accent); } #status.err { color:var(--err); } #status.busy { color:var(--warn); }
</style>
</head>
<body>
  <h1>TOMORI · 遠端開機</h1>
  <button id="btn" type="button" aria-label="開機">
    <svg viewBox="0 0 24 24" fill="none" stroke-width="2.2" stroke-linecap="round"><path d="M12 3v9"/><path d="M6.3 6.3a8 8 0 1 0 11.4 0"/></svg>
    開機
  </button>
  <div id="status" role="status" aria-live="polite">準備就緒</div>
  <button id="force" type="button">強制關機（長按 6 秒）</button>
<script>
const btn = document.getElementById('btn'), force = document.getElementById('force'), st = document.getElementById('status');
const COOLDOWN = 5;
function show(msg, cls) { st.textContent = msg; st.className = cls || ''; }
function lockAll(on) { btn.disabled = force.disabled = on; }
function cooldown(sec) {
  lockAll(true);
  const tick = () => {
    if (sec <= 0) { btn.lastChild.textContent = ' 開機'; lockAll(false); return; }
    btn.lastChild.textContent = ' ' + sec + 's'; sec--; setTimeout(tick, 1000);
  };
  tick();
}
async function send(action, busyMsg) {
  lockAll(true);
  show(busyMsg, 'busy');
  try {
    const r = await fetch('/', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({action}) });
    const j = await r.json();
    show(j.msg, j.ok ? 'ok' : 'err');
    if (navigator.vibrate && j.ok) navigator.vibrate(80);
  } catch (e) {
    show('連線失敗：' + e.message, 'err');
  }
  cooldown(COOLDOWN);
}
btn.addEventListener('click', () => { if (!btn.disabled) send('power', '傳送中…'); });
force.addEventListener('click', () => {
  if (force.disabled) return;
  if (!confirm('確定要強制關機？\\n未儲存的工作將會遺失。')) return;
  send('force', '按住電源鍵中（6 秒）…');
});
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
