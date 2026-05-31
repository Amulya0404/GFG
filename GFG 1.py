import os
import openai
import pyttsx3
import speech_recognition as sr
from fastapi import FastAPI

# Initialize FastAPI
app = FastAPI()

# Initialize TTS engine
engine = pyttsx3.init()

# Configure OpenAI (replace with your key)
openai.api_key = os.getenv("OPENAI_API_KEY")

def voice_to_text():
    recognizer = sr.Recognizer()
    mic = sr.Microphone()
    with mic as source:
        print("🎤 Listening...")
        audio = recognizer.listen(source)
    try:
        return recognizer.recognize_google(audio)
    except sr.UnknownValueError:
        return "Sorry, I didn’t catch that."

def agent_response(user_query):
    response = openai.ChatCompletion.create(
        model="gpt-4",
        messages=[{"role": "system", "content": "You are a helpful customer support agent."},
                  {"role": "user", "content": user_query}]
    )
    return response.choices[0].message["content"]

def speak(text):
    engine.say(text)
    engine.runAndWait()

@app.get("/voice-assistant")
def run_assistant():
    user_query = voice_to_text()
    print(f"User said: {user_query}")
    reply = agent_response(user_query)
    print(f"Assistant: {reply}")
    speak(reply)
    return {"user_query": user_query, "assistant_reply": reply}
