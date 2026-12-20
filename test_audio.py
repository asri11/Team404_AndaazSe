
from audio_pipeline import transcribe_audio

class FakeAudio:
    name = "test.wav"

    def getvalue(self):
        return b"sample audio data"

languages = {
    "English": "en-IN",
    "Hindi": "hi-IN",
    "Telugu": "te-IN",
    "Tamil": "ta-IN",
    "Malayalam": "ml-IN"
}

for language, code in languages.items():
    result = transcribe_audio(FakeAudio(), code)

    print(f"\n{language}:")
    print("Language code:", result["language_code"])
    print("Status:", result["status"])
    print("Mode:", result["mode"])
