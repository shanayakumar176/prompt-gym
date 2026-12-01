import json
import os
import time
import urllib.error
import urllib.request

from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50_000

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

KINDS = [
    "Auto", "Writing", "Coding", "Image",
    "Research", "Business", "Learning"
]

hits = {}

SYSTEM = """
You are Prompt Gym, an expert AI prompt engineer.

Your job is to improve rough ideas into professional AI prompts.

Never perform the user's actual task.
Only create, improve or analyze prompts.

For GENERATE and IMPROVE:
Return JSON:
{
 "prompt": "Complete improved prompt",
 "why": ["Reason 1", "Reason 2", "Reason 3"],
 "questions": ["Question 1", "Question 2"]
}

For ANALYZE:
Return JSON:
{
 "score": 85,
 "strengths": ["Strength 1", "Strength 2"],
 "improvements": ["Improvement 1", "Improvement 2"],
 "prompt": "Improved version of the prompt",
 "why": ["Reason 1", "Reason 2"],
 "questions": []
}

Rules:
- Reply in the user's language.
- Make prompts clear and detailed.
- Include goal, context, instructions and output format.
- Never invent personal information.
- Use placeholders where information is missing.
- Keep the response useful and professional.
- Score prompt quality honestly from 0 to 100.
- Return valid JSON only.
"""

PAGE = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">

<title>Prompt Gym | AI Prompt Engineer</title>

<style>

* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: Inter, Arial, sans-serif;
    background: #080b18;
    color: #ffffff;
    min-height: 100vh;
}

body::before {
    content: "";
    position: fixed;
    width: 500px;
    height: 500px;
    background: #603cff;
    filter: blur(180px);
    opacity: .22;
    top: -180px;
    left: -150px;
    z-index: -1;
}

body::after {
    content: "";
    position: fixed;
    width: 450px;
    height: 450px;
    background: #d52caa;
    filter: blur(180px);
    opacity: .16;
    bottom: -180px;
    right: -100px;
    z-index: -1;
}

main {
    max-width: 1050px;
    margin: auto;
    padding: 35px 20px;
}

header {
    text-align: center;
    padding: 30px 0 35px;
}

.logo {
    font-size: 42px;
    margin-bottom: 12px;
}

h1 {
    font-size: clamp(35px, 6vw, 58px);
    font-weight: 900;
    background: linear-gradient(90deg,#a78bfa,#f472b6,#60a5fa);
    -webkit-background-clip: text;
    color: transparent;
}

.subtitle {
    color: #a5a9c2;
    margin-top: 12px;
    font-size: 16px;
}

.badge {
    display: inline-block;
    background: #171c35;
    border: 1px solid #383d66;
    color: #b9a7ff;
    padding: 7px 16px;
    border-radius: 30px;
    margin-top: 20px;
    font-size: 12px;
}

.card {
    background: rgba(19,24,48,.92);
    border: 1px solid #303653;
    padding: 28px;
    border-radius: 20px;
    margin-bottom: 22px;
    box-shadow: 0 15px 50px #00000025;
}

h2 {
    font-size: 21px;
    margin-bottom: 20px;
}

label {
    display: block;
    color: #d6d9ed;
    font-weight: 600;
    margin-bottom: 9px;
}

textarea, select, input {
    width: 100%;
    background: #0c1125;
    border: 1px solid #353c5c;
    color: white;
    padding: 15px;
    border-radius: 12px;
    font-size: 15px;
    margin-bottom: 20px;
    outline: none;
    font-family: inherit;
}

textarea {
    resize: vertical;
    min-height: 130px;
}

textarea:focus, select:focus, input:focus {
    border-color: #9b7aff;
    box-shadow: 0 0 0 3px #8b5cf633;
}

.modes {
    display: grid;
    grid-template-columns: repeat(3,1fr);
    gap: 12px;
    margin-bottom: 25px;
}

.mode {
    padding: 14px 8px;
    text-align: center;
    border: 1px solid #343b5d;
    border-radius: 12px;
    background: #10162d;
    cursor: pointer;
    color: #c6c9df;
    transition: .2s;
}

.mode.active {
    background: #4c328e;
    border-color: #a78bfa;
    color: white;
}

button {
    border: none;
    cursor: pointer;
    font-weight: 700;
    font-size: 15px;
    border-radius: 12px;
    transition: .2s;
}

button:hover {
    transform: translateY(-2px);
    filter: brightness(1.15);
}

.primary {
    width: 100%;
    padding: 17px;
    color: white;
    background: linear-gradient(90deg,#7047ed,#c33caa);
}

.secondary {
    padding: 12px 18px;
    color: white;
    background: #39305f;
    border: 1px solid #65539d;
}

.actions {
    display: flex;
    gap: 12px;
    flex-wrap: wrap;
}

#status {
    text-align: center;
    color: #c4b5fd;
    padding: 15px;
    min-height: 45px;
}

.output {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    background: #080d20;
    color: #dce4ff;
    padding: 22px;
    border-radius: 14px;
    border: 1px solid #333c5d;
    line-height: 1.8;
    font-size: 14px;
}

.result-card {
    animation: appear .4s ease;
}

@keyframes appear {
    from {opacity:0; transform:translateY(15px);}
    to {opacity:1; transform:translateY(0);}
}

.score {
    font-size: 48px;
    font-weight: 900;
    color: #a78bfa;
}

.score-label {
    color: #9ca3c8;
    margin-bottom: 12px;
}

ul {
    padding-left: 22px;
    color: #cbd0e8;
    line-height: 2;
}

.question {
    margin-top: 16px;
}

.hidden {
    display: none;
}

footer {
    text-align: center;
    color: #858ba9;
    padding: 30px 10px;
    font-size: 13px;
}

@media(max-width:600px) {
    main {padding:20px 12px;}
    .card {padding:20px;}
    .modes {grid-template-columns:1fr;}
    .actions button {width:100%;}
}

</style>
</head>

<body>

<main>

<header>
    <div class="logo">💪</div>
    <h1>Prompt Gym</h1>
    <p class="subtitle">
        Train your ideas. Build powerful AI prompts.
    </p>
    <span class="badge">✦ POWERED BY GEMINI AI</span>
</header>

<section class="card">

<h2>🚀 Your Prompt Workspace</h2>

<label>Select your AI tool</label>

<div class="modes">

<div class="mode active" data-mode="generate">
    ✨ Generate
</div>

<div class="mode" data-mode="improve">
    ⚡ Improve
</div>

<div class="mode" data-mode="analyze">
    📊 Analyze
</div>

</div>

<label for="idea">Enter your idea or existing prompt</label>

<textarea id="idea"
placeholder="Example: Create a professional portfolio website using Python..."
maxlength="4000"></textarea>

<label for="kind">Choose task category</label>

<select id="kind">
{% for k in kinds %}
<option value="{{ k }}">{{ k }}</option>
{% endfor %}
</select>

<button class="primary" id="go">
    ✨ Strengthen My Prompt
</button>

</section>

<div id="status" role="status"></div>

<div id="out" class="hidden">

<section class="card result-card">

<h2>🎯 Your Improved Prompt</h2>

<pre class="output" id="result"></pre>

<div class="actions" style="margin-top:18px">

<button class="secondary" id="copy">
📋 Copy Prompt
</button>

<button class="secondary" id="download">
⬇ Download Prompt
</button>

</div>

</section>

<section class="card result-card" id="analysis">

<h2>📊 Prompt Analysis</h2>

<div id="scoreBox" class="hidden">
<div class="score" id="score">0/100</div>
<div class="score-label">Prompt Quality Score</div>
</div>

<h3>💡 What got stronger</h3>
<ul id="why"></ul>

<div id="extra" class="hidden">

<br>

<h3>✅ Strengths</h3>
<ul id="strengths"></ul>

<br>

<h3>🔧 Areas to improve</h3>
<ul id="improvements"></ul>

</div>

<div id="questionsBox" class="hidden">

<br>

<h3>🤔 AI Follow-up Questions</h3>

<div id="questions"></div>

<br>

<button class="primary" id="update">
    Update My Prompt
</button>

</div>

</section>

</div>

<footer>
    Prompt Gym © 2026 | Built with Python, Flask & Gemini AI
</footer>

</main>

<script>

const $ = id => document.getElementById(id);

let mode = "generate";
let base = null;
let history = [];

document.querySelectorAll(".mode").forEach(button => {

    button.onclick = () => {

        document.querySelectorAll(".mode")
        .forEach(b => b.classList.remove("active"));

        button.classList.add("active");

        mode = button.dataset.mode;

        const messages = {
            generate: "Describe your basic idea...",
            improve: "Paste your existing prompt...",
            analyze: "Paste a prompt to analyze..."
        };

        $("idea").placeholder = messages[mode];

        $("go").textContent = {
            generate: "✨ Generate My Prompt",
            improve: "⚡ Improve My Prompt",
            analyze: "📊 Analyze My Prompt"
        }[mode];

    };

});

function addList(id, items) {

    const list = $(id);
    list.replaceChildren();

    (items || []).forEach(item => {

        const li = document.createElement("li");
        li.textContent = item;
        list.appendChild(li);

    });

}

async function send(payload, answers = []) {

    $("go").disabled = true;
    $("status").textContent = "✨ Gemini AI is working...";

    try {

        const response = await fetch("/api/process", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                ...payload,
                answers
            })

        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Something went wrong.");
        }

        base = payload;
        history = answers;

        $("result").textContent = data.prompt || "";

        addList("why", data.why);

        if (mode === "analyze") {

            $("scoreBox").classList.remove("hidden");
            $("score").textContent =
                (data.score ?? 0) + "/100";

            $("extra").classList.remove("hidden");

            addList("strengths", data.strengths);
            addList("improvements", data.improvements);

        } else {

            $("scoreBox").classList.add("hidden");
            $("extra").classList.add("hidden");

        }

        const questions = data.questions || [];

        $("questionsBox").classList.toggle(
            "hidden", questions.length === 0
        );

        $("questions").replaceChildren();

        questions.forEach(question => {

            const wrapper = document.createElement("div");
            wrapper.className = "question";

            const label = document.createElement("label");
            label.textContent = question;

            const input = document.createElement("input");
            input.dataset.question = question;
            input.placeholder = "Your answer...";
            input.maxLength = 500;

            wrapper.append(label, input);
            $("questions").appendChild(wrapper);

        });

        $("out").classList.remove("hidden");

        $("status").textContent = "✅ Successfully completed!";

    } catch (error) {

        $("status").textContent =
            "❌ " + (error.message || "Request failed.");

    }

    $("go").disabled = false;

}

$("go").onclick = () => {

    const idea = $("idea").value.trim();

    if (!idea) {
        $("status").textContent =
            "Please enter your idea first.";
        return;
    }

    send({
        idea,
        kind: $("kind").value,
        mode,
        current: ""
    });

};

$("update").onclick = () => {

    const answers = [
        ...document.querySelectorAll("#questions input")
    ]
    .filter(input => input.value.trim())
    .map(input =>
        input.dataset.question + ": " + input.value.trim()
    );

    if (!answers.length) {
        $("status").textContent =
            "Please answer at least one question.";
        return;
    }

    send(base, [...history, ...answers]);

};

$("copy").onclick = async () => {

    try {

        await navigator.clipboard.writeText(
            $("result").textContent
        );

        $("status").textContent = "✅ Prompt copied!";

    } catch {

        $("status").textContent =
            "Please select and copy the prompt manually.";

    }

};

$("download").onclick = () => {

    const blob = new Blob(
        [$("result").textContent],
        {type: "text/plain"}
    );

    const url = URL.createObjectURL(blob);

    const link = document.createElement("a");
    link.href = url;
    link.download = "prompt-gym-prompt.txt";
    link.click();

    URL.revokeObjectURL(url);

    $("status").textContent = "Prompt downloaded!";

};

</script>

</body>
</html>
"""


def too_many(ip, limit=10, window=60):

    now = time.time()

    recent = [
        t for t in hits.get(ip, [])
        if now - t < window
    ]

    if len(recent) >= limit:
        hits[ip] = recent
        return True

    recent.append(now)
    hits[ip] = recent

    return False


def ask_ai(data):

    key = os.getenv("GEMINI_API_KEY")

    if not key:
        raise RuntimeError(
            "GEMINI_API_KEY is missing. Add it in Codespaces Secrets."
        )

    mode = data.get("mode", "generate")

    instructions = {
        "generate": "Create a professional prompt from the user's idea.",
        "improve": "Improve the user's existing prompt.",
        "analyze": "Analyze the existing prompt and return a quality score, strengths, improvements and an improved prompt."
    }

    task = {
        "task": instructions[mode],
        "user_data": data
    }

    body = {
        "systemInstruction": {
            "parts": [{"text": SYSTEM}]
        },
        "contents": [{
            "role": "user",
            "parts": [{"text": json.dumps(task, ensure_ascii=False)}]
        }],
        "generationConfig": {
            "responseMimeType": "application/json"
        }
    }

    url = (
        "https://generativelanguage.googleapis.com/"
        f"v1beta/models/{MODEL}:generateContent"
    )

    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": key
        },
        method="POST"
    )

    with urllib.request.urlopen(req, timeout=60) as response:
        reply = json.load(response)

    parts = reply["candidates"][0]["content"]["parts"]

    text = "".join(
        p.get("text", "")
        for p in parts
        if not p.get("thought")
    )

    result = json.loads(text)

    if not isinstance(result.get("prompt"), str):
        raise ValueError("Invalid AI response.")

    return {
        "prompt": result["prompt"],
        "why": [str(x) for x in result.get("why", [])][:5],
        "questions": [
            str(x) for x in result.get("questions", [])
        ][:4],
        "score": max(0, min(100, int(result.get("score", 0)))),
        "strengths": [
            str(x) for x in result.get("strengths", [])
        ][:5],
        "improvements": [
            str(x) for x in result.get("improvements", [])
        ][:5]
    }


@app.get("/")
def home():

    return render_template_string(
        PAGE,
        kinds=KINDS
    )


@app.post("/api/process")
def process():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify(error="Invalid request."), 400

    idea = str(data.get("idea", "")).strip()
    kind = data.get("kind")
    mode = data.get("mode")
    current = str(data.get("current", ""))
    answers = data.get("answers", [])

    if not idea:
        return jsonify(error="Please enter your idea."), 400

    if (
        len(idea) > 4000
        or len(current) > 20000
        or kind not in KINDS
        or mode not in ["generate", "improve", "analyze"]
        or not isinstance(answers, list)
        or len(str(answers)) > 8000
    ):
        return jsonify(error="Invalid or oversized input."), 400

    ip = request.remote_addr or "unknown"

    if too_many(ip):
        return jsonify(
            error="Too many requests. Please wait one minute."
        ), 429

    try:

        result = ask_ai({
            "idea": idea,
            "kind": kind,
            "mode": mode,
            "current": current,
            "answers": answers
        })

        return jsonify(result)

    except RuntimeError as error:

        return jsonify(error=str(error)), 500

    except urllib.error.HTTPError as error:
            details = error.read().decode("utf-8", errors="replace")
            app.logger.error(
                "Gemini API error %s: %s",
                error.code,
                details
            )
            return jsonify(
                error=f"Gemini API error ({error.code}): {details[:1000]}"
            ), 502

    except Exception:

        app.logger.exception("Prompt Gym error")

        return jsonify(
            error="AI request failed. Please try again."
        ), 502


if __name__ == "__main__":

    app.run(host="0.0.0.0", port=5000, debug=False)

