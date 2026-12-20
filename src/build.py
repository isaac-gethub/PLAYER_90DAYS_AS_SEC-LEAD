"""Build one week of the Ninety Days at the Helm watch-along.

Reads src/weekN.json, records every line with the speaker's Piper voice, joins
each part (week overview or day) into ONE MP3, and writes app/data/weekN.js
with each line's start and end time for the player.

Usage: python3 src/build.py 2
A part whose lines are unchanged since the last build keeps its existing audio.
Audio spec (TIB watch-along standard): MP3 mono 22,050 Hz 32 kbps, 0.35 s pause after each line."""
import io, json, re, subprocess, sys, wave
from pathlib import Path
from piper import PiperVoice

ROOT = Path(__file__).resolve().parent.parent
N = int(sys.argv[1]) if len(sys.argv) > 1 else 1
VOICES, OUT = ROOT / "voices", ROOT / "app"
RATE, PAUSE = 22050, 0.35
src = json.loads((ROOT / "src" / f"week{N}.json").read_text())

# Cast, words and documents from earlier weeks stay available to later weeks.
known = {"cast": {}, "glossary": {}, "docs": {}}
for n in range(1, N + 1):
    w = src if n == N else json.loads((ROOT / "src" / f"week{n}.json").read_text())
    for k in known:
        known[k].update(w.get(k, {}))

# How the voice should say things that read differently on screen.
SAY = [
    (r"\b8:30\b", "eight thirty"), (r"96\.8%", "ninety-six point eight percent"), (r"4\.2%", "four point two percent"), (r"3\.1%", "three point one percent"),
    (r"\bIAG\b", "I A G"), (r"\bBTP\b", "B T P"), (r"\bUAT\b", "U A T"), (r"\bIT\b", "I T"), (r"\bSOX\b", "socks"), (r"\bQAS\b", "Q A S"), (r"\bPFUD\b", "P F U D"), (r"\b403s\b", "four oh threes"), (r"\bVP\b", "V P"),
    (r"\bHANA\b", "Hanna"), (r"\bL3\b", "L three"), (r"\bSICF\b", "S I C F"), (r"\bPower BI\b", "Power B I"), (r"\bRPA\b", "R P A"),
    (r"98\.9%", "ninety-eight point nine percent"), (r"2\.1%", "two point one percent"), (r"C_GRCAC_12", "C G R C A C twelve"), (r"\bIPS\b", "I P S"), (r"\bPBC\b", "P B C"), (r"96\.4%", "ninety-six point four percent"), (r"99\.1%", "ninety-nine point one percent"), (r"\bAPAC\b", "A-pack"),
    (r"\bITSM\b", "I T S M"), (r"\bSLA\b", "S L A"), (r"\bGRC\b", "G R C"),
    (r"\bEAM\b", "E A M"), (r"\bSoD\b", "S O D"), (r"\bKPI\b", "K P I"),
    (r"\bRFC\b", "R F C"), (r"\bARM\b", "A R M"), (r"\bKB\b", "K B"), (r"\bCIO\b", "C I O"),
    (r"\bSM12\b", "S M twelve"), (r"\bSU24\b", "S U twenty-four"), (r"\bP([1-4])\b", r"P \1"),
    (r"\bPMs\b", "P Ms"), (r"\bPM\b", "P M"), (r"\bFFIDs\b", "F F I Ds"), (r"\bFFID\b", "F F I D"),
    (r"\bFLP\b", "F L P"), (r"\bOData\b", "O Data"), (r"\bROI\b", "R O I"), (r"\bUAR\b", "U A R"),
    (r"\bFiori\b", "Fee-oree"), (r"\bRACI\b", "racy"), (r"\bPune\b", "Poo-nay"),
]
MARK = re.compile(r"\[\[([^|\]]+)\|([^\]]+)\]\]")

def spoken(text):
    t = MARK.sub(r"\1", text)
    for pat, rep in SAY:
        t = re.sub(pat, rep, t)
    return t

loaded = {}
def pcm(text, vname):
    """Return 16-bit mono PCM at RATE for one line."""
    if vname not in loaded:
        loaded[vname] = PiperVoice.load(str(VOICES / f"{vname}.onnx"))
    v, buf = loaded[vname], io.BytesIO()
    with wave.open(buf, "wb") as w:
        (v.synthesize_wav if hasattr(v, "synthesize_wav") else v.synthesize)(text, w)
    buf.seek(0)
    with wave.open(buf, "rb") as r:
        assert (r.getframerate(), r.getnchannels(), r.getsampwidth()) == (RATE, 1, 2), vname
        return r.readframes(r.getnframes())

week = src["week"]
parts = [k for k in week if isinstance(week[k], dict) and "scenes" in week[k]]
all_lines = lambda p: [l for s in p["scenes"] for l in s["lines"]]

# Every speaker, word and document row a line points at must exist.
for key in parts:
    for ln in all_lines(week[key]):
        assert ln["who"] in known["cast"], (key, ln["who"])
        for _, t in MARK.findall(ln["text"]):
            assert t in known["glossary"], (key, t)
        if "doc" in ln:
            rows = [r["k"] for r in known["docs"][ln["doc"]].get("table", {}).get("rows", [])]
            for h in filter(None, ln.get("hl", "").split(",")):
                assert h in rows, (key, ln["doc"], h)

# Previous build of this week, used to keep audio for parts that have not changed.
old = {}
prev = OUT / "data" / f"week{N}.js"
if prev.exists():
    raw = prev.read_text()
    raw = raw.split("/*DATA*/")[1] if "/*DATA*/" in raw else raw.split("window.HELM = ")[1]
    old = json.loads(raw.strip().rstrip(";"))["week"]

(OUT / "audio").mkdir(parents=True, exist_ok=True)
total = count = 0
for key in parts:
    part, was = week[key], old.get(key)
    mp3 = OUT / "audio" / f"{part['id']}.mp3"
    lines = all_lines(part)
    if was and mp3.exists() and [l["text"] for l in all_lines(was)] == [l["text"] for l in lines]:
        for ln, o in zip(lines, all_lines(was)):
            ln["t"] = o["t"]
        part["audio"], part["dur"] = was["audio"], was["dur"]
        print(f"  {part['id']}: unchanged, audio kept")
    else:
        frames, t = bytearray(), 0.0
        for ln in lines:
            data = pcm(spoken(ln["text"]), known["cast"][ln["who"]]["voice"]) + b"\0\0" * int(RATE * PAUSE)
            start, t = t, t + len(data) / 2 / RATE
            ln["t"] = [round(start, 2), round(t, 2)]
            frames += data
        wav = mp3.with_suffix(".wav")
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(bytes(frames))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-ac", "1", "-ar", str(RATE), "-b:a", "32k", str(mp3)], check=True)
        wav.unlink()
        part["audio"], part["dur"] = f"audio/{mp3.name}", round(t, 2)
        print(f"  {part['id']}: recorded, {t/60:.1f} min")
    total += part["dur"]; count += len(lines)

for c in src.get("cast", {}).values():
    c.pop("voice", None)
(OUT / "data").mkdir(parents=True, exist_ok=True)
prev.write_text(
    "// Generated by src/build.py from src/week%d.json. Edit the JSON, then rebuild.\n"
    "window.HELM_WEEKS = window.HELM_WEEKS || {};\nwindow.HELM_WEEKS[%d] = /*DATA*/%s;\n"
    % (N, N, json.dumps(src, ensure_ascii=False, indent=1)))
print(f"week {N}: {count} lines, {total/60:.1f} minutes of audio")
