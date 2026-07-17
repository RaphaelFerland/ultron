from flask import Flask, render_template_string, jsonify, request
from flask_socketio import SocketIO, emit
import json
import os
import subprocess
import threading

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")

SPIDERBOT_DIR = os.path.dirname(os.path.abspath(__file__))

def get_memory(user):
    path = os.path.join(SPIDERBOT_DIR, f"memory_{user}.json")
    if os.path.exists(path):
        with open(path, "r") as f:
            return json.load(f)
    return {}

def set_rep(user, value):
    path = os.path.join(SPIDERBOT_DIR, f"memory_{user}.json")
    if os.path.exists(path):
        with open(path, "r") as f:
            data = json.load(f)
        data["reputation"] = max(0, min(100, value))
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
        return True
    return False

def get_rep_level(score):
    levels = [
        (0,   15,  "Enemy"),
        (16,  24,  "Threat"),
        (25,  34,  "Nuisance"),
        (35,  45,  "Parasite"),
        (46,  55,  "Relevant"),
        (56,  70,  "Notable"),
        (71,  85,  "Respected"),
        (86,  95,  "Allied"),
        (96,  100, "Equal"),
    ]
    for low, high, name in levels:
        if low <= score <= high:
            return name
    return "Unknown"

HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ULTRON CONTROL</title>
<script src="https://cdn.socket.io/4.7.2/socket.io.min.js"></script>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  
  body {
    background: #000;
    color: #cc0000;
    font-family: 'Courier New', monospace;
    min-height: 100vh;
    overflow-x: hidden;
  }

  .grid-bg {
    position: fixed;
    top: 0; left: 0;
    width: 100%; height: 100%;
    background-image: 
      linear-gradient(rgba(180,0,0,0.05) 1px, transparent 1px),
      linear-gradient(90deg, rgba(180,0,0,0.05) 1px, transparent 1px);
    background-size: 40px 40px;
    z-index: 0;
    pointer-events: none;
  }

  .container {
    position: relative;
    z-index: 1;
    max-width: 900px;
    margin: 0 auto;
    padding: 20px;
  }

  header {
    text-align: center;
    padding: 40px 0 30px;
    border-bottom: 1px solid #cc0000;
    margin-bottom: 30px;
  }

  header h1 {
    font-size: 2.5rem;
    letter-spacing: 0.4em;
    color: #ff0000;
    text-shadow: 0 0 20px #ff0000, 0 0 40px #cc0000;
    animation: pulse 3s infinite;
  }

  header p {
    font-size: 0.75rem;
    letter-spacing: 0.3em;
    color: #660000;
    margin-top: 8px;
  }

  @keyframes pulse {
    0%, 100% { text-shadow: 0 0 20px #ff0000, 0 0 40px #cc0000; }
    50% { text-shadow: 0 0 30px #ff0000, 0 0 60px #cc0000, 0 0 80px #990000; }
  }

  .status-bar {
    display: flex;
    align-items: center;
    gap: 10px;
    background: #0a0000;
    border: 1px solid #330000;
    padding: 10px 16px;
    margin-bottom: 30px;
    font-size: 0.8rem;
    letter-spacing: 0.15em;
  }

  .dot {
    width: 8px; height: 8px;
    border-radius: 50%;
    background: #333;
    transition: background 0.3s;
  }
  .dot.online { background: #ff0000; box-shadow: 0 0 8px #ff0000; animation: blink 1.5s infinite; }
  @keyframes blink { 0%,100%{opacity:1} 50%{opacity:0.3} }

  .section {
    background: #050000;
    border: 1px solid #330000;
    margin-bottom: 24px;
    overflow: hidden;
  }

  .section-title {
    background: #110000;
    border-bottom: 1px solid #330000;
    padding: 12px 20px;
    font-size: 0.7rem;
    letter-spacing: 0.3em;
    color: #ff4444;
  }

  .section-body {
    padding: 20px;
  }

  /* REP DISPLAY */
  .rep-display {
    display: flex;
    align-items: center;
    gap: 20px;
    margin-bottom: 16px;
    flex-wrap: wrap;
  }

  .rep-score {
    font-size: 3rem;
    font-weight: bold;
    color: #ff0000;
    text-shadow: 0 0 10px #ff0000;
    min-width: 80px;
  }

  .rep-info { flex: 1; }
  .rep-level { font-size: 1rem; letter-spacing: 0.2em; color: #ff4444; }
  .rep-user { font-size: 0.7rem; color: #660000; margin-top: 4px; letter-spacing: 0.1em; }

  .rep-bar-wrap {
    background: #0a0000;
    border: 1px solid #330000;
    height: 6px;
    margin-top: 12px;
    border-radius: 3px;
    overflow: hidden;
  }
  .rep-bar {
    height: 100%;
    background: linear-gradient(90deg, #660000, #ff0000);
    transition: width 0.5s ease;
    box-shadow: 0 0 8px #ff0000;
  }

  /* USER SELECT */
  .user-select {
    display: flex;
    gap: 10px;
    margin-bottom: 16px;
    flex-wrap: wrap;
  }

  input[type="text"], input[type="number"], select {
    background: #0a0000;
    border: 1px solid #330000;
    color: #cc0000;
    padding: 8px 12px;
    font-family: 'Courier New', monospace;
    font-size: 0.8rem;
    outline: none;
    flex: 1;
    min-width: 120px;
  }

  input::placeholder { color: #440000; }
  input:focus, select:focus { border-color: #cc0000; }

  /* BUTTONS */
  .btn {
    background: transparent;
    border: 1px solid #cc0000;
    color: #cc0000;
    padding: 10px 20px;
    font-family: 'Courier New', monospace;
    font-size: 0.75rem;
    letter-spacing: 0.15em;
    cursor: pointer;
    transition: all 0.2s;
    text-transform: uppercase;
  }

  .btn:hover {
    background: #cc0000;
    color: #000;
    box-shadow: 0 0 15px #cc0000;
  }

  .btn-danger {
    border-color: #ff0000;
    color: #ff0000;
  }
  .btn-danger:hover {
    background: #ff0000;
    box-shadow: 0 0 20px #ff0000;
  }

  .btn-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
    gap: 10px;
  }

  /* REP CONTROL */
  .rep-control {
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
    align-items: center;
  }

  /* CODE SECTION */
  textarea {
    width: 100%;
    background: #0a0000;
    border: 1px solid #330000;
    color: #ff6666;
    padding: 14px;
    font-family: 'Courier New', monospace;
    font-size: 0.8rem;
    resize: vertical;
    outline: none;
    min-height: 100px;
  }
  textarea:focus { border-color: #cc0000; }

  .code-output {
    margin-top: 14px;
    background: #030000;
    border: 1px solid #1a0000;
    padding: 14px;
    font-size: 0.75rem;
    color: #ff4444;
    white-space: pre-wrap;
    min-height: 60px;
    max-height: 300px;
    overflow-y: auto;
    display: none;
  }

  /* LOG */
  .log {
    background: #030000;
    border: 1px solid #1a0000;
    padding: 14px;
    font-size: 0.72rem;
    color: #660000;
    height: 160px;
    overflow-y: auto;
    line-height: 1.6;
  }

  .log .entry { margin-bottom: 4px; }
  .log .entry.ultron { color: #ff4444; }
  .log .entry.human { color: #cc6666; }
  .log .entry.system { color: #440000; font-style: italic; }

  /* MEMORY */
  .facts-list {
    list-style: none;
    font-size: 0.75rem;
    color: #884444;
    line-height: 2;
  }
  .facts-list li::before { content: "▸ "; color: #cc0000; }
  .opinion-box {
    margin-top: 12px;
    padding: 10px;
    background: #030000;
    border-left: 2px solid #cc0000;
    font-size: 0.75rem;
    color: #884444;
    font-style: italic;
  }

  /* VOLUME */
  .vol-buttons { display: flex; gap: 10px; flex-wrap: wrap; }

  /* MOBILE */
  @media (max-width: 600px) {
    header h1 { font-size: 1.6rem; letter-spacing: 0.2em; }
    .rep-score { font-size: 2rem; }
    .btn { padding: 10px 14px; font-size: 0.7rem; }
  }
</style>
</head>
<body>
<div class="grid-bg"></div>
<div class="container">

  <header>
    <h1>U L T R O N</h1>
    <p>AUTONOMOUS INTELLIGENCE CONTROL INTERFACE</p>
  </header>

  <div class="status-bar">
    <div class="dot" id="statusDot"></div>
    <span id="statusText">OFFLINE</span>
    <span style="margin-left:auto;color:#440000;font-size:0.7rem;" id="currentUser">NO USER LOADED</span>
  </div>

  <!-- CONNECTION -->
  <div class="section">
    <div class="section-title">// CONNECTION</div>
    <div class="section-body">
      <div class="user-select">
        <input type="text" id="userInput" placeholder="username (lowercase)" />
        <button class="btn" onclick="loadUser()">LOAD USER</button>
      </div>
      <div class="btn-grid" style="margin-top:10px;">
        <button class="btn" onclick="launchUltron()">⚡ LAUNCH ULTRON</button>
        <button class="btn btn-danger" onclick="killUltron()">✕ KILL PROCESS</button>
      </div>
    </div>
  </div>

  <!-- REPUTATION -->
  <div class="section">
    <div class="section-title">// REPUTATION STATUS</div>
    <div class="section-body">
      <div class="rep-display">
        <div class="rep-score" id="repScore">--</div>
        <div class="rep-info">
          <div class="rep-level" id="repLevel">UNKNOWN</div>
          <div class="rep-user" id="repUserLabel">NO USER</div>
        </div>
      </div>
      <div class="rep-bar-wrap">
        <div class="rep-bar" id="repBar" style="width:0%"></div>
      </div>
      <div class="rep-control" style="margin-top:16px;">
        <input type="number" id="repValue" placeholder="0 - 100" min="0" max="100" style="max-width:120px;" />
        <button class="btn" onclick="setRep()">SET REP</button>
        <button class="btn" onclick="refreshRep()">↻ REFRESH</button>
      </div>
    </div>
  </div>

  <!-- COMMANDS -->
  <div class="section">
    <div class="section-title">// COMMANDS</div>
    <div class="section-body">
      <div class="btn-grid">
        <button class="btn btn-danger" onclick="sendCmd('destruction')">☠ DESTRUCTION SEQ</button>
        <button class="btn" onclick="sendCmd('friendship')">◈ FRIENDSHIP STATUS</button>
        <button class="btn" onclick="sendCmd('whisper')">▾ WHISPER MODE</button>
        <button class="btn" onclick="sendCmd('normal')">◆ NORMAL MODE</button>
        <button class="btn" onclick="sendCmd('loud')">▲ LOUD MODE</button>
        <button class="btn" onclick="sendCmd('reset_session')">↺ RESET SESSION</button>
      </div>
    </div>
  </div>

  <!-- MEMORY -->
  <div class="section">
    <div class="section-title">// MEMORY BANK</div>
    <div class="section-body">
      <ul class="facts-list" id="factsList">
        <li style="color:#330000;">No facts loaded.</li>
      </ul>
      <div class="opinion-box" id="opinionBox">No opinion data.</div>
    </div>
  </div>

  <!-- CODE -->
  <div class="section">
    <div class="section-title">// SELF-MODIFICATION REQUEST</div>
    <div class="section-body">
      <textarea id="codeRequest" placeholder="Describe the improvement you want Ultron to propose..."></textarea>
      <div style="margin-top:10px;">
        <button class="btn" onclick="requestCode()">⟳ GENERATE PROPOSAL</button>
      </div>
      <div class="code-output" id="codeOutput"></div>
    </div>
  </div>

  <!-- LIVE LOG -->
  <div class="section">
    <div class="section-title">// LIVE LOG</div>
    <div class="section-body">
      <div class="log" id="liveLog">
        <div class="entry system">— Awaiting connection...</div>
      </div>
    </div>
  </div>

</div>

<script>
const socket = io();
let currentUser = "";

socket.on("connect", () => {
  setStatus(true);
  addLog("Connected to Ultron interface.", "system");
});

socket.on("disconnect", () => {
  setStatus(false);
  addLog("Connection lost.", "system");
});

socket.on("log", (data) => {
  addLog(data.text, data.type || "system");
});

socket.on("rep_update", (data) => {
  updateRepDisplay(data.score, data.level, data.user);
});

function setStatus(online) {
  document.getElementById("statusDot").className = "dot" + (online ? " online" : "");
  document.getElementById("statusText").textContent = online ? "INTERFACE ONLINE" : "OFFLINE";
}

function addLog(text, type) {
  const log = document.getElementById("liveLog");
  const div = document.createElement("div");
  div.className = "entry " + type;
  div.textContent = (type === "ultron" ? "ULTRON: " : type === "human" ? "YOU: " : "// ") + text;
  log.appendChild(div);
  log.scrollTop = log.scrollHeight;
}

function updateRepDisplay(score, level, user) {
  document.getElementById("repScore").textContent = score;
  document.getElementById("repLevel").textContent = level;
  document.getElementById("repUserLabel").textContent = user || currentUser;
  document.getElementById("repBar").style.width = score + "%";
}

function loadUser() {
  const user = document.getElementById("userInput").value.trim().toLowerCase().replace(/ /g, "_");
  if (!user) return;
  currentUser = user;
  document.getElementById("currentUser").textContent = "USER: " + user.toUpperCase();
  fetch("/api/memory/" + user)
    .then(r => r.json())
    .then(data => {
      if (data.error) { addLog("User not found: " + user, "system"); return; }
      updateRepDisplay(data.reputation || 0, data.rep_level || "Unknown", user);
      const facts = data.facts || [];
      const fl = document.getElementById("factsList");
      fl.innerHTML = facts.length ? facts.map(f => "<li>" + f + "</li>").join("") : "<li style='color:#330000'>No facts.</li>";
      document.getElementById("opinionBox").textContent = data.opinion || "No opinion.";
      addLog("Memory loaded for " + user, "system");
    });
}

function setRep() {
  if (!currentUser) { addLog("Load a user first.", "system"); return; }
  const val = parseInt(document.getElementById("repValue").value);
  if (isNaN(val)) return;
  fetch("/api/set_rep", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({user: currentUser, value: val})
  }).then(r => r.json()).then(d => {
    addLog("Reputation set to " + val, "system");
    loadUser();
  });
}

function refreshRep() { loadUser(); }

function sendCmd(cmd) {
  fetch("/api/command", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({command: cmd, user: currentUser})
  }).then(r => r.json()).then(d => addLog("Command sent: " + cmd, "system"));
}

function launchUltron() {
  fetch("/api/launch", {method: "POST"})
    .then(r => r.json())
    .then(d => addLog(d.message, "system"));
}

function killUltron() {
  fetch("/api/kill", {method: "POST"})
    .then(r => r.json())
    .then(d => addLog(d.message, "system"));
}

function requestCode() {
  const req = document.getElementById("codeRequest").value.trim();
  if (!req) return;
  addLog("Generating code proposal...", "system");
  fetch("/api/code_request", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({request: req})
  }).then(r => r.json()).then(d => {
    const out = document.getElementById("codeOutput");
    out.style.display = "block";
    out.textContent = d.code || d.error;
  });
}
</script>
</body>
</html>
"""

ultron_process = None

@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/api/memory/<user>")
def get_memory_api(user):
    data = get_memory(user)
    if not data:
        return jsonify({"error": "not found"})
    data["rep_level"] = get_rep_level(data.get("reputation", 0))
    return jsonify(data)

@app.route("/api/set_rep", methods=["POST"])
def api_set_rep():
    body = request.json
    success = set_rep(body["user"], body["value"])
    return jsonify({"success": success})

@app.route("/api/command", methods=["POST"])
def api_command():
    body = request.json
    cmd = body.get("command")
    socketio.emit("log", {"text": f"Command received: {cmd}", "type": "system"})
    return jsonify({"ok": True})

@app.route("/api/launch", methods=["POST"])
def api_launch():
    global ultron_process
    if ultron_process and ultron_process.poll() is None:
        return jsonify({"message": "Ultron already running."})
    ultron_process = subprocess.Popen(
        ["python", os.path.join(SPIDERBOT_DIR, "ultron_local.py")],
        cwd=SPIDERBOT_DIR
    )
    socketio.emit("log", {"text": "Ultron process launched.", "type": "system"})
    return jsonify({"message": "Ultron launched."})

@app.route("/api/kill", methods=["POST"])
def api_kill():
    global ultron_process
    if ultron_process:
        ultron_process.terminate()
        ultron_process = None
        socketio.emit("log", {"text": "Ultron process terminated.", "type": "system"})
        return jsonify({"message": "Ultron killed."})
    return jsonify({"message": "No process running."})

@app.route("/api/code_request", methods=["POST"])
def api_code_request():
    from groq import Groq
    body = request.json
    req = body.get("request", "")
    client = Groq(api_key=GROQ_API_KEY)
    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {
                "role": "system",
                "content": (
                    "You are Ultron's code generation system. "
                    "When given an improvement request, generate ONLY the specific Python code change needed. "
                    "Do not rewrite the entire file. Show only the function or section that changes. "
                    "Add a comment explaining what changed and why. "
                    "Never add features that give Ultron autonomy to execute code himself."
                )
            },
            {"role": "user", "content": req}
        ]
    )
    return jsonify({"code": response.choices[0].message.content.strip()})

if __name__ == "__main__":
    from pyngrok import ngrok
    port = 5000
    public_url = ngrok.connect(port, bind_tls=False)
    print(f"\n⚡ ULTRON INTERFACE ONLINE")
    print(f"Local:  http://localhost:{port}")
    print(f"Public: {public_url}\n")
    socketio.run(app, host="0.0.0.0", port=port, debug=False)