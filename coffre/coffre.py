#!/usr/bin/env python3
"""Coffre aux trésors d'Emanuel (Raspberry Pi Zero 2 W).

- Écoute le signal envoyé par l'application Coin marin (via ntfy.sh, sujet secret).
- « ouvrir » : dit bravo, joue une petite musique et tourne le servo pour déverrouiller.
- « verrouiller » ou le bouton : referme le loquet.
- Page web sur http://<ip-du-pi>:8080 pour l'adulte : ouvrir, verrouiller, régler les angles, tester le son.
"""
import json, os, subprocess, threading, time, urllib.request, wave, math, struct
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.abspath(__file__))
CFG_FILE = os.path.join(BASE, 'config.json')
SOUNDS = os.path.join(BASE, 'sons')
DEFAULT = {"topic": "", "servo_pin": 12, "button_pin": 17, "open_angle": 0, "lock_angle": 90,
           "name": "Emanuel", "volume": 90, "auto_lock_minutes": 0}

def load_cfg():
    c = dict(DEFAULT)
    try: c.update(json.load(open(CFG_FILE)))
    except Exception: pass
    return c
cfg = load_cfg()
def save_cfg():
    json.dump(cfg, open(CFG_FILE, 'w'), indent=2, ensure_ascii=False)

state = {"locked": None, "last": "démarrage", "log": []}
def log(msg):
    t = time.strftime('%Y-%m-%d %H:%M:%S')
    state["log"] = ([f"{t}  {msg}"] + state["log"])[:40]
    state["last"] = msg
    print(t, msg, flush=True)

# ---------- servo et bouton ----------
servo = None
try:
    from gpiozero import AngularServo, Button
    servo = AngularServo(cfg["servo_pin"], min_angle=0, max_angle=180, min_pulse_width=0.0005, max_pulse_width=0.0024)
    button = Button(cfg["button_pin"], pull_up=True, bounce_time=0.08)
except Exception as e:
    button = None
    print("GPIO non disponible :", e, flush=True)

lock_mx = threading.Lock()
def move(angle):
    if servo is None: return
    with lock_mx:
        servo.angle = max(0, min(180, angle))
        time.sleep(0.7)
        servo.detach()          # coupe le signal : pas de tremblement, le servo ne force pas

# ---------- sons ----------
def play(name):
    f = os.path.join(SOUNDS, name)
    if os.path.exists(f):
        try: subprocess.run(["aplay", "-q", f], check=False, timeout=30)
        except Exception as e: print("son :", e, flush=True)

def say(text):
    tmp = "/tmp/coffre_tts.wav"
    try:
        subprocess.run(["pico2wave", "-l", "fr-FR", "-w", tmp, text], check=True, timeout=20)
        subprocess.run(["aplay", "-q", tmp], check=False, timeout=60)
    except Exception as e:
        print("voix :", e, flush=True)

def make_fanfare():
    os.makedirs(SOUNDS, exist_ok=True)
    f = os.path.join(SOUNDS, 'fanfare.wav')
    if os.path.exists(f): return
    rate = 22050
    notes = [(523, .14), (659, .14), (784, .14), (1047, .35), (0, .08), (784, .14), (1047, .5)]
    with wave.open(f, 'w') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        for fr, d in notes:
            n = int(rate*d)
            for i in range(n):
                env = min(1, i/300) * min(1, (n-i)/800)
                v = 0 if fr == 0 else 0.45*env*(math.sin(2*math.pi*fr*i/rate) + 0.3*math.sin(4*math.pi*fr*i/rate))
                w.writeframes(struct.pack('<h', int(v*32767)))

# ---------- actions ----------
auto_timer = None
def do_open(reason="application"):
    global auto_timer
    log(f"ouverture ({reason})")
    threading.Thread(target=lambda: (play('fanfare.wav'),
                                     say(f"Bravo {cfg['name']} ! Tu as gagné ton trésor ! Le coffre s'ouvre.")), daemon=True).start()
    move(cfg["open_angle"]); state["locked"] = False
    if cfg.get("auto_lock_minutes"):
        if auto_timer: auto_timer.cancel()
        auto_timer = threading.Timer(cfg["auto_lock_minutes"]*60, lambda: do_lock("minuterie")); auto_timer.start()

def do_lock(reason="bouton"):
    log(f"verrouillage ({reason})")
    move(cfg["lock_angle"]); state["locked"] = True
    threading.Thread(target=lambda: say("Le coffre est fermé. Continue à gagner des étoiles !"), daemon=True).start()

def handle_message(msg):
    m = (msg or '').strip().lower()
    if m.startswith('ouvrir'): do_open("application")
    elif m.startswith('verrouiller') or m.startswith('fermer'): do_lock("application")
    elif m.startswith('test'):
        log("test du son"); play('fanfare.wav'); say(f"Bonjour {cfg['name']} ! Le coffre est prêt.")
    elif m.startswith('etoiles:'):
        try:
            a, b = m.split(':', 1)[1].split('/')
            reste = int(b) - int(a)
            log(f"étoiles {a}/{b}")
            if reste in (5, 1):
                say(f"Encore {reste} étoile{'s' if reste > 1 else ''} pour ouvrir le coffre !")
        except Exception: pass

# ---------- écoute de ntfy.sh ----------
def listener():
    while True:
        topic = cfg.get("topic", "").strip()
        if not topic:
            time.sleep(5); continue
        url = f"https://ntfy.sh/{topic}/json"
        try:
            log("connecté, en attente du signal de Coin marin")
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "coffre-emanuel"}), timeout=90) as r:
                for line in r:
                    if cfg.get("topic", "").strip() != topic: break
                    try: ev = json.loads(line)
                    except Exception: continue
                    if ev.get("event") == "message":
                        handle_message(ev.get("message", ""))
        except Exception as e:
            print("connexion ntfy :", e, flush=True)
            time.sleep(10)

# ---------- page web (adulte) ----------
PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Coffre aux trésors</title><style>
body{font-family:system-ui,sans-serif;background:#e8f3f5;color:#12303d;margin:0;padding:18px}
h1{margin:0 0 10px}.card{background:#fff;border-radius:16px;padding:16px;margin:12px 0;box-shadow:0 2px 8px #0001}
button{font-size:20px;padding:14px 20px;border:0;border-radius:14px;margin:4px;color:#fff;cursor:pointer}
button:active{transform:scale(.96);filter:brightness(1.2)}
.g{background:#2e9e5b}.b{background:#2f6fd0}.d{background:#334}.o{background:#e8603c}
input{font-size:18px;padding:8px;border-radius:10px;border:2px solid #b9d3da;width:100%;box-sizing:border-box}
pre{white-space:pre-wrap;font-size:13px;background:#f4f8f9;padding:10px;border-radius:10px}
label{display:block;margin-top:10px;font-weight:700}</style></head><body>
<h1>Coffre aux trésors : %NAME%</h1>
<div class="card"><b>État :</b> <span id="st">%STATE%</span><br><small>%LAST%</small><br>
<button class="g" onclick="act('ouvrir')">Ouvrir</button><button class="b" onclick="act('verrouiller')">Verrouiller</button>
<button class="d" onclick="act('test')">Tester le son</button></div>
<div class="card"><b>Réglages</b>
<label>Code secret (le même que dans Coin marin)</label><input id="topic" value="%TOPIC%">
<label>Angle ouvert : <span id="oa">%OA%</span>°</label><input type="range" min="0" max="180" value="%OA%" id="open_angle" oninput="oa.textContent=this.value" onchange="tryAngle(this.value)">
<label>Angle verrouillé : <span id="la">%LA%</span>°</label><input type="range" min="0" max="180" value="%LA%" id="lock_angle" oninput="la.textContent=this.value" onchange="tryAngle(this.value)">
<label>Prénom</label><input id="name" value="%NAME%">
<label>Refermer tout seul après (minutes, 0 = jamais)</label><input id="auto_lock_minutes" type="number" min="0" value="%AUTO%">
<button class="o" onclick="saveCfg()">Enregistrer</button></div>
<div class="card"><b>Journal</b><pre>%LOG%</pre></div>
<script>
function act(a){fetch('/api/'+a,{method:'POST'}).then(()=>setTimeout(()=>location.reload(),900))}
function tryAngle(v){fetch('/api/angle?v='+v,{method:'POST'})}
function saveCfg(){const d={};['topic','name'].forEach(k=>d[k]=document.getElementById(k).value.trim());
['open_angle','lock_angle','auto_lock_minutes'].forEach(k=>d[k]=+document.getElementById(k).value);
fetch('/api/config',{method:'POST',body:JSON.stringify(d)}).then(()=>location.reload())}
</script></body></html>"""

class Web(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body, ctype='text/html; charset=utf-8'):
        b = body.encode('utf-8'); self.send_response(code); self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path.startswith('/api/state'):
            return self._send(200, json.dumps(state, ensure_ascii=False), 'application/json')
        st = 'verrouillé' if state['locked'] else ('ouvert' if state['locked'] is False else 'inconnu')
        page = (PAGE.replace('%NAME%', cfg['name']).replace('%STATE%', st).replace('%LAST%', state['last'])
                .replace('%TOPIC%', cfg['topic']).replace('%OA%', str(cfg['open_angle'])).replace('%LA%', str(cfg['lock_angle']))
                .replace('%AUTO%', str(cfg.get('auto_lock_minutes', 0))).replace('%LOG%', '\n'.join(state['log'])))
        self._send(200, page)
    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0); body = self.rfile.read(n).decode('utf-8') if n else ''
        p = self.path
        if p == '/api/ouvrir': threading.Thread(target=do_open, args=("page web",), daemon=True).start()
        elif p == '/api/verrouiller': threading.Thread(target=do_lock, args=("page web",), daemon=True).start()
        elif p == '/api/test': threading.Thread(target=handle_message, args=("test",), daemon=True).start()
        elif p.startswith('/api/angle'):
            try: threading.Thread(target=move, args=(int(p.split('v=')[1]),), daemon=True).start()
            except Exception: pass
        elif p == '/api/config':
            try:
                d = json.loads(body)
                for k in ('topic', 'name', 'open_angle', 'lock_angle', 'auto_lock_minutes'):
                    if k in d: cfg[k] = d[k]
                save_cfg(); log("réglages enregistrés")
            except Exception as e: log(f"erreur réglages : {e}")
        self._send(200, 'ok', 'text/plain')

if __name__ == '__main__':
    make_fanfare()
    if not os.path.exists(CFG_FILE): save_cfg()
    if button:
        button.when_pressed = lambda: do_lock("bouton")
        button.when_held = None
    threading.Thread(target=listener, daemon=True).start()
    do_lock("démarrage")
    log("page web sur le port 8080")
    ThreadingHTTPServer(('0.0.0.0', 8080), Web).serve_forever()
