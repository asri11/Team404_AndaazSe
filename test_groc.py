
from audio_pipeline import transcribe_audio

class AudioFile:
    def __init__(self, filepath):
        self.name = filepath
        with open(filepath, "rb") as f:
            self.data = f.read()

    def getvalue(self):
        return self.data


AUDIO_FILE = r"C:\Users\cmlekhana\Downloads\demo_poha.mp4"

audio = AudioFile(AUDIO_FILE)

result = transcribe_audio(audio, "hi-IN")

print("\nHindi Transcription Result:")
print(result["transcript"])
print("\nStatus:", result["status"])
print("Provider:", result["mode"])
