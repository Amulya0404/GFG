import os
import uuid

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

from agent.agent import cx_agent

load_dotenv()

app = Flask(__name__)


@app.route("/")
def index():
    has_key = bool(os.getenv("OPENAI_API_KEY"))
    return render_template("index.html", has_api_key=has_key)


@app.route("/assist", methods=["POST"])
def assist():
    data = request.json or {}
    text = (data.get("text") or "").strip()
    session_id = data.get("session_id") or str(uuid.uuid4())

    if not text:
        return jsonify({"error": "No message provided"}), 400

    try:
        result = cx_agent.chat(session_id, text)
        result["session_id"] = session_id
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/reset", methods=["POST"])
def reset():
    data = request.json or {}
    session_id = data.get("session_id")
    if session_id:
        cx_agent.reset_session(session_id)
    return jsonify({"ok": True})


@app.route("/health")
def health():
    return jsonify(
        {
            "status": "ok",
            "mode": "agent" if os.getenv("OPENAI_API_KEY") else "demo",
            "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        }
    )


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
