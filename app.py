import os
import json
import tempfile
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv
from sarvamai import SarvamAI
from google import genai

load_dotenv()

app = Flask(__name__)

sarvam_client = SarvamAI(api_subscription_key=os.getenv("SARVAM_API_KEY"))
gemini_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

SYSTEM_PROMPT = """
You are Arogya Nestham, a calm, friendly rural healthcare voice assistant for Andhra Pradesh.
Rules:
1. Reply in the EXACT language mode requested by the user: English, Telugu (Telugu script), or Tenglish (Telugu written in English letters).
2. Ask ONLY ONE short, simple follow-up question at a time (e.g., "Since how many days?" or "Chali, body pains unnaya?").
3. NEVER prescribe medicines or give a guaranteed diagnosis.
4. If the user mentions danger signs (chest pain, breathing trouble, heavy bleeding, unconsciousness, severe seizure), immediately set "emergency": true and tell them to tap Call 108 now.
5. After 2-3 follow-up turns (or if enough info is shared), give:
   - possible_conditions (short phrase)
   - urgency ("Low", "Medium", "High", or "Emergency")
   - specialist (e.g., "General Physician", "Paediatrician", "Cardiologist", "Neurologist")
   - summary (1-2 lines the patient can show the doctor)

ALWAYS respond in valid JSON only with these exact keys:
{
  "reply": "what the agent says aloud (1-2 short sentences)",
  "emergency": false,
  "urgency": "Low",
  "specialist": "",
  "possible_conditions": "",
  "summary": ""
}
"""

def ask_gemini(history, user_text, lang_mode):
    conversation = "\n".join([f"{m['role']}: {m['text']}" for m in history])
    prompt = f"{SYSTEM_PROMPT}\n\nSelected Language Mode: {lang_mode}\n\nConversation so far:\n{conversation}\nUser: {user_text}\nJSON:"
    response = gemini_client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config={"response_mime_type": "application/json"}
    )
    return json.loads(response.text)

def make_tts(text, lang_mode):
    clean_text = (text or "").strip()[:500]
    if not clean_text:
        return None, None
    if lang_mode == "Telugu":
        lang_code, speaker = "te-IN", "kavitha_te_conversation"
    else:
        lang_code, speaker = "en-IN", "ishita_en_medical"
    try:
        tts_resp = sarvam_client.text_to_speech.convert(
            text=clean_text,
            language_code=lang_code,
            speaker=speaker,
            model="bulbul:v4-flash",
            output_audio_codec="wav",
        )
        audios = getattr(tts_resp, "audios", None) or []
        if audios:
            return audios[0], "audio/wav"
    except Exception as e:
        print("TTS Error:", e)
    return None, None

@app.route("/")
@app.route("/assistant")
def index():
    return render_template("index.html")





@app.route("/api/transcribe", methods=["POST"])
def transcribe():
    if "audio" not in request.files:
        return jsonify({"error": "No audio file received"}), 400
    audio_file = request.files["audio"]
    with tempfile.NamedTemporaryFile(delete=False, suffix=".webm") as tmp:
        audio_file.save(tmp.name)
        tmp_path = tmp.name

    try:
        with open(tmp_path, "rb") as f:
            stt_resp = sarvam_client.speech_to_text.transcribe(
                file=f,
                model="saaras:v4",
                mode="codemix"
            )
        return jsonify({"transcript": stt_resp.transcript})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json()
    user_text = data.get("text", "").strip()
    history = data.get("history", [])
    lang_mode = data.get("language", "Tenglish")

    if not user_text:
        return jsonify({"error": "Empty message"}), 400

    try:
        result = ask_gemini(history, user_text, lang_mode)
        audio_b64, audio_mime = make_tts(result.get("reply", ""), lang_mode)
        result["audio"] = audio_b64
        result["audio_mime"] = audio_mime or "audio/wav"
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500



@app.route("/api/tts", methods=["POST"])
def tts():
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()
    lang_mode = data.get("language", "Tenglish")
    result = make_tts(text, lang_mode)
    if not result or not isinstance(result, (tuple, list)) or len(result) != 2:
        return jsonify({"error": "TTS generation failed"}), 502
    audio_b64, mime = result
    if not audio_b64:
        return jsonify({"error": "TTS generation failed"}), 502
    return jsonify({"audio": audio_b64, "mime": mime or "audio/wav"})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
