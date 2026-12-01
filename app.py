import json
import os
import time
import urllib.error
import urllib.request

from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50_000

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
KINDS = ["Auto", "Writing", "Coding", "Image", "Research", "Business", "Learning"]
hits = {}  # request times per visitor (resets when the app restarts)

SYSTEM = """You are an expert prompt engineer. Rewrite the user's rough idea into
a better prompt. Do not perform the task itself. Include the goal, context,
requirements, output format and quality checks when they help. Adapt to the task
type; for images, describe subject, style, lighting and composition. Never invent
personal details; use [placeholders]. Use the user's answers. Avoid padding.
Reply in the user's language. Return only JSON:
{"prompt": "text", "why": ["3 short reasons"], "questions": ["up to 4 questions"]}"""

PAGE = """<!doctype html>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Prompt Gym</title>
<style>
*{box-sizing:border-box}
body{font:16px/1.6 system-ui,sans-serif;margin:0;min-height:100vh;padding:32px 16px;color:#1e1b3a;background:linear-gradient(160deg,#eef0ff,#fdf0f8) fixed}
main{max-width:720px;margin:auto}
header{text-align:center;margin-bottom:24px}
h1{font-size:2.7rem;line-height:1.2;margin:0;color:#4b2fc9}
h2{font-size:1.1rem;margin:0 0 10px}
.card{background:#fff;border-radius:18px;padding:24px;margin-bottom:18px;box-shadow:0 10px 30px #4b2fc91a}
label{display:block;font-weight:600}
textarea,select,input{width:100%;padding:12px 14px;margin:6px 0 16px;font:inherit;font-weight:400;color:inherit;background:#faf9ff;border:2px solid #e4e0fa;border-radius:10px}
textarea:focus,select:focus,input:focus{border-color:#6d4aff;outline:none}
button{padding:12px 22px;font:inherit;font-weight:700;color:#fff;background:linear-gradient(90deg,#5b3df5,#b832a8);border:0;border-radius:999px;cursor:pointer}
button:hover{filter:brightness(1.1)}
button:focus-visible{outline:3px solid #1e1b3a;outline-offset:2px}
button:disabled{opacity:.5;cursor:wait}
#go{width:100%}
#status{text-align:center;min-height:1.6em}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#221c4a;color:#f4f2ff;padding:18px;border-radius:12px;font-size:.95rem}
li{margin-bottom:4px}
#qs:not(:empty){margin-top:20px}
</style>
<main>
<header>
<h1>💪 Prompt Gym</h1>
<p>Type a rough idea and get a stronger prompt. Your text is sent to Google's Gemini API,
so don't enter sensitive information.</p>
</header>
<section class="card">
<label for="idea">Your basic idea</label>
<textarea id="idea" rows="3" maxlength="4000"></textarea>
<label for="kind">Task type</label>
<select id="kind">{% for k in kinds %}<option>{{ k }}</option>{% endfor %}</select>
<button id="go">✨ Strengthen my prompt</button>
</section>
<p id="status" role="status"></p>
<div id="out" hidden>
  <section class="card">
  <h2>🚀 Your stronger prompt</h2><pre id="result"></pre><button id="copy">📋 Copy prompt</button>
  </section>
  <section class="card">
  <h2>🏋️ What got stronger</h2><ul id="why"></ul>
  <div id="qs"></div><button id="update">Update prompt</button>
  </section>
</div>
</main>
<script>
const $ = id => document.getElementById(id);
let base = null, history = [];

function el(tag, text) { const e = document.createElement(tag); e.textContent = text; return e; }

async function send(payload, answers) {
  $("go").disabled = $("update").disabled = true;
  $("status").textContent = "Working...";
  try {
    const res = await fetch("/improve", {method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({...payload, answers})});
    const data = await res.json();
    if (!res.ok) throw new Error(data.error);
    base = {...payload, current: data.prompt};
    history = answers;
    $("result").textContent = data.prompt;
    $("why").replaceChildren(...data.why.map(t => el("li", t)));
    $("qs").replaceChildren(...data.questions.map(q => {
      const label = el("label", q), input = document.createElement("input");
      input.dataset.q = q; input.maxLength = 500; label.append(input); return label;
    }));
    $("update").hidden = !data.questions.length;
    $("out").hidden = false;
    $("status").textContent = "Done.";
  } catch (e) { $("status").textContent = e.message || "Something went wrong."; }
  $("go").disabled = $("update").disabled = false;
}

$("go").onclick = () => send({idea: $("idea").value, kind: $("kind").value, current: ""}, []);
$("update").onclick = () => {
  const added = [...document.querySelectorAll("#qs input")].filter(i => i.value.trim())
    .map(i => i.dataset.q + " " + i.value.trim());
  if (added.length) send(base, [...history, ...added]);
  else $("status").textContent = "Answer at least one question.";
};
$("copy").onclick = async () => {
  try { await navigator.clipboard.writeText($("result").textContent); $("status").textContent = "Copied."; }
  catch { getSelection().selectAllChildren($("result")); $("status").textContent = "Text selected. Copy it manually."; }
};
</script>"""


def too_many(ip, limit=10, window=60):
    now = time.time()
    recent = [t for t in hits.get(ip, []) if now - t < window]
    limited = len(recent) >= limit
    if not limited:
        recent.append(now)
    hits[ip] = recent
    return limited


def ask_ai(user_data):
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not set.")
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM}]},
        "contents": [{"role": "user", "parts": [{"text": json.dumps(user_data)}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
    )
    with urllib.request.urlopen(req, timeout=60) as res:
        reply = json.load(res)
    parts = reply["candidates"][0]["content"]["parts"]
    result = json.loads("".join(p.get("text", "") for p in parts if not p.get("thought")))
    if not isinstance(result["prompt"], str):
        raise ValueError("Invalid AI reply")
    return {
        "prompt": result["prompt"],
        "why": [str(x) for x in result.get("why", [])][:5],
        "questions": [str(x) for x in result.get("questions", [])][:4],
    }


@app.get("/")
def home():
    return render_template_string(PAGE, kinds=KINDS)


@app.post("/improve")
def improve():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Invalid request."), 400
    idea = str(data.get("idea", "")).strip()
    kind = data.get("kind")
    answers = data.get("answers", [])
    current = str(data.get("current", ""))
    if not idea:
        return jsonify(error="Type your idea first."), 400
    if (len(idea) > 4000 or len(current) > 20000 or kind not in KINDS
            or not isinstance(answers, list) or len(str(answers)) > 8000):
        return jsonify(error="Your input is invalid or too long."), 400
    if too_many(request.remote_addr):
        return jsonify(error="Too many requests. Wait a minute."), 429
    try:
        return jsonify(ask_ai({"idea": idea, "task_type": kind,
                               "current_prompt": current, "answers": answers}))
    except RuntimeError as e:
        return jsonify(error=str(e)), 500
    except urllib.error.HTTPError as e:
        app.logger.error("Gemini error %s", e.code)
        return jsonify(error=f"AI service error ({e.code}). Check your key, model and limits."), 502
    except Exception:
        app.logger.exception("AI request failed")
        return jsonify(error="Couldn't improve the prompt. Please try again."), 502


if __name__ == "__main__":
    app.run(port=5000)