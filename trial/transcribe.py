from faster_whisper import WhisperModel
from pathlib import Path
m = WhisperModel("small.en", device="cpu", compute_type="int8")
out = []
for f in sorted(Path("trial/clips").glob("*.mp3")):
    segs, _ = m.transcribe(str(f), word_timestamps=False)
    out.append(f"{f.name}: " + " ".join(s.text.strip() for s in segs))
Path("trial/clips/transcripts.txt").write_text("\n\n".join(out) + "\n")
print("\n\n".join(out))
