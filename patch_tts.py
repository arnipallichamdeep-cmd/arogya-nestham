from pathlib import Path
import re

p = Path("app.py")
src = p.read_text(encoding="utf-8")

new_fn = '''def make_tts(text, lang_mode):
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
    return None, None'''

pattern = re.compile(
    r"def make_tts\(.*?\n(?=\S|@app\.route|def |\nif __name__|\Z)",
    re.S,
)
src_new, count = pattern.subn(new_fn + "\n\n", src, count=1)
if count == 0:
    raise SystemExit("Could not locate make_tts block; check grep output above.")

p.write_text(src_new, encoding="utf-8")
print("Patched make_tts successfully.")
