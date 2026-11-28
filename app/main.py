from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .chat import QUESTIONS, process_chat


app = FastAPI(title="Citizen Chatbot")

PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Citizen App Help</title>
  <style>
    :root {
      --ink: #172033; --muted: #5d6678; --line: #dde2ea; --bg: #f4f6f9; --surface: #ffffff;
      --accent: #185abd; --accent-ink: #ffffff; --chip: #eaf0fa; --bot: #ffffff; --badge: #b45309;
    }
    @media (prefers-color-scheme: dark) {
      :root {
        --ink: #e6e9ef; --muted: #9aa3b2; --line: #2b3344; --bg: #0e131d; --surface: #161c29;
        --accent: #6ea2ff; --accent-ink: #0b1220; --chip: #1f2a40; --bot: #1a2131; --badge: #d97706;
      }
    }
    * { box-sizing: border-box; }
    html, body { height: 100%; margin: 0; }
    body { font: 16px/1.45 system-ui, sans-serif; color: var(--ink); background: var(--bg); }
    button { font: inherit; color: inherit; }
    .app { height: 100%; max-width: 760px; margin: 0 auto; display: flex; flex-direction: column; background: var(--surface); border-inline: 1px solid var(--line); }

    header { position: relative; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 12px 16px; border-bottom: 1px solid var(--line); }
    header h1 { font-size: 18px; margin: 0; }
    header p { margin: 0; font-size: 13px; color: var(--muted); }
    .topics-btn { display: inline-flex; align-items: center; gap: 6px; padding: 8px 14px; border: 1px solid var(--line); border-radius: 999px; background: var(--chip); cursor: pointer; font-weight: 600; white-space: nowrap; }
    .topics-btn[aria-expanded="true"] { background: var(--accent); color: var(--accent-ink); border-color: var(--accent); }

    .panel { position: absolute; top: calc(100% + 6px); right: 12px; z-index: 10; width: min(360px, calc(100vw - 24px)); max-height: min(70vh, 520px); overflow-y: auto; padding: 12px; border: 1px solid var(--line); border-radius: 14px; background: var(--surface); box-shadow: 0 12px 32px rgba(0,0,0,.18); }
    .panel h2 { font-size: 13px; text-transform: uppercase; letter-spacing: .05em; color: var(--muted); margin: 4px 4px 10px; }
    .topic-list { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
    .topic { text-align: left; padding: 12px; border: 1px solid var(--line); border-radius: 10px; background: var(--chip); cursor: pointer; }
    .topic small { display: block; color: var(--muted); font-size: 12px; }
    .topic:hover, .q:hover, .chip:hover { border-color: var(--accent); }
    .back { border: 0; background: none; color: var(--accent); cursor: pointer; padding: 4px; margin-bottom: 4px; }
    .q-list { display: flex; flex-direction: column; gap: 8px; }
    .q { text-align: left; padding: 10px 12px; border: 1px solid var(--line); border-radius: 10px; background: var(--surface); cursor: pointer; }

    #log { flex: 1; overflow-y: auto; padding: 16px; display: flex; flex-direction: column; gap: 12px; background: var(--bg); }
    .msg { max-width: 85%; padding: 10px 14px; border-radius: 16px; white-space: pre-wrap; overflow-wrap: anywhere; }
    .user { align-self: flex-end; background: var(--accent); color: var(--accent-ink); border-bottom-right-radius: 4px; }
    .bot { align-self: flex-start; background: var(--bot); border: 1px solid var(--line); border-bottom-left-radius: 4px; }
    .note { margin-top: 8px; padding: 6px 10px; border-left: 3px solid var(--accent); background: var(--chip); font-size: 14px; white-space: normal; }
    .meta { margin-top: 8px; font-size: 12px; color: var(--muted); white-space: normal; }
    .meta code { background: var(--chip); padding: 1px 5px; border-radius: 4px; word-break: break-all; }
    .badge { display: inline-block; padding: 0 7px; border-radius: 999px; background: var(--badge); color: #fff; font-size: 11px; }
    .chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; white-space: normal; }
    .chip { padding: 6px 10px; border: 1px solid var(--line); border-radius: 999px; background: var(--chip); cursor: pointer; font-size: 14px; text-align: left; }
    .typing { color: var(--muted); font-style: italic; }

    form { display: flex; gap: 8px; padding: 12px 16px; border-top: 1px solid var(--line); background: var(--surface); }
    input { flex: 1; min-width: 0; padding: 12px 14px; border: 1px solid var(--line); border-radius: 999px; font: inherit; background: var(--bg); color: var(--ink); }
    input:focus-visible, button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
    .send { padding: 12px 20px; border: 0; border-radius: 999px; background: var(--accent); color: var(--accent-ink); cursor: pointer; font-weight: 600; }
    .send:disabled { opacity: .6; cursor: wait; }
    @media (max-width: 520px) { .app { border: 0; } header p { display: none; } .msg { max-width: 92%; } }
  </style>
</head>
<body>
  <div class="app">
    <header>
      <div>
        <h1>Citizen App Help</h1>
        <p>Ask about city services in your own words.</p>
      </div>
      <button class="topics-btn" id="topicsBtn" type="button" aria-expanded="false" aria-controls="panel">&#9776; Topics</button>
      <div class="panel" id="panel" hidden></div>
    </header>
    <main id="log" aria-live="polite"></main>
    <form id="form">
      <input id="question" aria-label="Type your question" placeholder="Type your question..." autocomplete="off" required>
      <button class="send" id="send" type="submit">Send</button>
    </form>
  </div>
  <script>
    const NEAR_ME = /\\b(near|nearest|nearby|closest|close|around|paas)\\b/i;
    const TOILET = /toilet|washroom|restroom|bathroom|lavatory|loo\\b|urinal|sulabh|shauchal|pee\\b/i;
    const log = document.getElementById("log");
    const panel = document.getElementById("panel");
    const topicsBtn = document.getElementById("topicsBtn");
    const input = document.getElementById("question");
    const send = document.getElementById("send");
    let QUESTIONS = [];

    // Location is only requested for "nearest toilet" questions, where the API has coordinates.
    function getLocation() {
      return new Promise(resolve => {
        if (!navigator.geolocation) return resolve(null);
        navigator.geolocation.getCurrentPosition(
          pos => resolve({ latitude: pos.coords.latitude, longitude: pos.coords.longitude }),
          () => resolve(null),
          { timeout: 8000, maximumAge: 60000 }
        );
      });
    }

    async function ask(message, wantsLocation) {
      const body = { message };
      if (wantsLocation) Object.assign(body, await getLocation() || {});
      try {
        const response = await fetch("/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body)
        });
        return await response.json();
      } catch {
        return { answer: "Unable to connect right now. Please try again." };
      }
    }

    function el(tag, className, text) {
      const node = document.createElement(tag);
      if (className) node.className = className;
      if (text !== undefined) node.textContent = text;
      return node;
    }

    function scrollDown() { log.scrollTop = log.scrollHeight; }

    function chips(labels) {
      const row = el("div", "chips");
      labels.forEach(label => {
        const chip = el("button", "chip", label);
        chip.type = "button";
        chip.addEventListener("click", () => sendMessage(label));
        row.appendChild(chip);
      });
      return row;
    }

    function addUser(text) { log.appendChild(el("div", "msg user", text)); scrollDown(); }

    function fillBot(bubble, data) {
      bubble.className = "msg bot";
      bubble.textContent = data.answer || "Unable to retrieve the information right now.";
      if (data.note) bubble.appendChild(el("div", "note", data.note));
      if (data.suggestions && data.suggestions.length) bubble.appendChild(chips(data.suggestions));
      const meta = el("div", "meta");
      const api = el("code", "", data.api_used || (data.answer_guide ? "none (direct reply)" : "none"));
      meta.append("API: ", api);
      if (data.answer_guide) meta.append(" \\u00b7 guide: ", el("code", "", data.answer_guide));
      if (data.dummy_data) meta.append(" ", el("span", "badge", "Dummy data"));
      bubble.appendChild(meta);
      scrollDown();
    }

    async function sendMessage(text) {
      text = text.trim();
      if (!text) return;
      closePanel();
      addUser(text);
      const bubble = el("div", "msg bot typing", "Typing...");
      log.appendChild(bubble);
      scrollDown();
      send.disabled = true;
      const data = await ask(text, TOILET.test(text) && NEAR_ME.test(text));
      send.disabled = false;
      fillBot(bubble, data);
    }

    // ---------- Topics panel (top corner) ----------
    function topicNames() { return [...new Set(QUESTIONS.map(q => q.topic))]; }

    function showTopics() {
      panel.innerHTML = "";
      panel.appendChild(el("h2", "", "What you can ask"));
      const list = el("div", "topic-list");
      topicNames().forEach(topic => {
        const count = QUESTIONS.filter(q => q.topic === topic).length;
        const button = el("button", "topic", topic);
        button.type = "button";
        button.appendChild(el("small", "", count + " question" + (count === 1 ? "" : "s")));
        button.addEventListener("click", () => showQuestions(topic));
        list.appendChild(button);
      });
      panel.appendChild(list);
    }

    function showQuestions(topic) {
      panel.innerHTML = "";
      const back = el("button", "back", "\\u2190 All topics");
      back.type = "button";
      back.addEventListener("click", showTopics);
      panel.append(back, el("h2", "", topic));
      const list = el("div", "q-list");
      QUESTIONS.filter(q => q.topic === topic).forEach(q => {
        const button = el("button", "q", q.question);
        button.type = "button";
        button.addEventListener("click", () => sendMessage(q.question));
        list.appendChild(button);
      });
      panel.appendChild(list);
      back.focus();
    }

    function openPanel() { showTopics(); panel.hidden = false; topicsBtn.setAttribute("aria-expanded", "true"); }
    function closePanel() { panel.hidden = true; topicsBtn.setAttribute("aria-expanded", "false"); }

    topicsBtn.addEventListener("click", event => {
      event.stopPropagation();
      panel.hidden ? openPanel() : closePanel();
    });
    // Clicks inside the panel replace its content, so stop them here instead of
    // checking panel.contains() on a button that is no longer in the page.
    panel.addEventListener("click", event => event.stopPropagation());
    document.addEventListener("click", () => { if (!panel.hidden) closePanel(); });
    document.addEventListener("keydown", event => { if (event.key === "Escape") closePanel(); });

    document.getElementById("form").addEventListener("submit", event => {
      event.preventDefault();
      const text = input.value;
      input.value = "";
      sendMessage(text);
      input.focus();
    });

    async function start() {
      const welcome = el("div", "msg bot",
        "Hello! I can help with complaints, garbage vehicles, public toilets, blood donors, " +
        "city information, how to reach the city, and districts and zones.\\n\\n" +
        "Type your question below, or tap Topics at the top right to see what you can ask.");
      log.appendChild(welcome);
      try {
        QUESTIONS = await (await fetch("/questions")).json();
      } catch {
        QUESTIONS = [];
      }
      input.focus();
    }

    start();
  </script>
</body>
</html>"""


class ChatRequest(BaseModel):
    message: str
    # Optional device location, sent only for "nearest toilet" questions.
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


@app.get("/", response_class=HTMLResponse)
async def home():
    return PAGE


@app.get("/questions")
async def questions():
    return QUESTIONS


@app.post("/chat")
async def chat(request: ChatRequest):
    return await process_chat(request.message, request.latitude, request.longitude)
