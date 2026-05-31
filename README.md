Voice-first Customer Experience Agent (Python + Flask)

Quick overview
- Small voice-first web app: browser captures speech (Web Speech API), sends text to a Python backend which calls OpenAI to act as an "agentic" customer-experience assistant, then reads the reply aloud.

Files
- [app.py](app.py): Flask backend with `/assist` agent endpoint
- [templates/index.html](templates/index.html): voice-first frontend
- [requirements.txt](requirements.txt): Python dependencies
- [.env.example](.env.example): example env file

Setup
1. Create a virtual environment (recommended) and activate it.

Windows (PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

2. Set your OpenAI API key (copy `.env.example` to `.env` and edit), or set `OPENAI_API_KEY` env var.

3. Run the app:

```powershell
python app.py
```

4. Open the app in your browser at: http://localhost:5000

Usage notes
- The frontend uses the browser's Web Speech API for speech-to-text and SpeechSynthesis for voice output. Use Chrome/Edge for best support.
- The backend uses the OpenAI ChatCompletion API. Make sure `OPENAI_API_KEY` is set.
- The agent endpoint asks the model to return strict JSON; if the model doesn't, a fallback plain text reply is returned.

Next steps / enhancements (optional)
- Replace browser STT with server-side Whisper or Vosk if you need voice streaming/recording.
- Add conversation history, authentication, or persistent tickets for CX workflows.
- Integrate with a CRM (Zendesk, HubSpot) to allow the agent to create/update tickets.

