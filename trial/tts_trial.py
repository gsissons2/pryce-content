"""One-off: read the same script with free, commercially usable TTS models, for a side-by-side with ElevenLabs."""
import subprocess, sys, traceback, time
from pathlib import Path
OUT = Path("trial/clips"); OUT.mkdir(parents=True, exist_ok=True)
TEXT = ("Ten forty at night. Same guest. Two websites. This one wants a form. Name, email, phone. "
        "This one? She's already booked. Direct. And the form says, we'll reply in 24 to 48 hours. "
        "So she books on Booking.com. Sixty dollars to them. Which one's yours? Comment DATES, and I'll record yours.")

def mp3(wav, name):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-af", "loudnorm=I=-16:TP=-1.5", "-b:a", "128k", str(OUT / f"{name}.mp3")], check=True)

def run(name, fn):
    t = time.time()
    try:
        fn(); print(f"OK {name} in {time.time() - t:.0f}s")
    except Exception:
        print(f"FAIL {name}"); traceback.print_exc()

def kokoro(voice, speed=1.1):
    def f():
        from kokoro import KPipeline
        import soundfile as sf, numpy as np
        pipe = KPipeline(lang_code="b" if voice.startswith("b") else "a")
        audio = np.concatenate([a for _, _, a in pipe(TEXT, voice=voice, speed=speed)])
        w = OUT / f"kokoro-{voice}.wav"; sf.write(w, audio, 24000); mp3(w, f"kokoro-{voice}")
    return f

def pocket(prompt, label):
    def f():
        from pocket_tts import TTSModel
        import scipy.io.wavfile
        m = TTSModel.load_model(); st = m.get_state_for_audio_prompt(prompt)
        a = m.generate_audio(st, TEXT)
        w = OUT / f"pocket-{label}.wav"; scipy.io.wavfile.write(w, m.sample_rate, a.numpy()); mp3(w, f"pocket-{label}")
    return f

def chatterbox():
    from chatterbox.tts import ChatterboxTTS
    import torchaudio
    m = ChatterboxTTS.from_pretrained(device="cpu")
    wav = m.generate(TEXT, exaggeration=0.6, cfg_weight=0.4)
    w = OUT / "chatterbox-default.wav"; torchaudio.save(str(w), wav, m.sr); mp3(w, "chatterbox-default")

which = sys.argv[1]
if which == "kokoro":
    for v in ["af_heart", "bf_emma", "bf_isabella", "bm_george"]:
        run(f"kokoro {v}", kokoro(v))
elif which == "pocket":
    run("pocket alba", pocket("hf://kyutai/tts-voices/alba-mackenna/casual.wav", "alba"))
elif which == "chatterbox":
    run("chatterbox", chatterbox)
