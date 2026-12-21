#!/usr/bin/env python3
"""Build one week of Module 2 (Advanced Course).

  python3 src2/build2.py 1

Reads src2/weekN.json. Writes app/data2/weekN.js (tasks, quiz, line timings; no model answers),
one MP3 per day in app/audio2, and src2/seed_weekN.sql (interview questions and model answers
for the helm_m2_questions table, which only the grading function can read).
"""
import io, json, re, subprocess, sys, wave
from pathlib import Path
from piper import PiperVoice

ROOT = Path(__file__).resolve().parent.parent
N = int(sys.argv[1]) if len(sys.argv) > 1 else 1
VOICE, RATE, PAUSE = "en_US-lessac-medium", 22050, 0.35
OUT = ROOT / "app"
(OUT / "data2").mkdir(exist_ok=True); (OUT / "audio2").mkdir(exist_ok=True)
week = json.loads((ROOT / "src2" / f"week{N}.json").read_text())

SAY = [
    (r"\b8:30\b", "eight thirty"), (r"\bITSM\b", "I T S M"), (r"\bSLA\b", "S L A"), (r"\bGRC\b", "G R C"), (r"\bSoD\b", "S O D"),
    (r"\bKPI\b", "K P I"), (r"\bCIO\b", "C I O"), (r"\bRACI\b", "racy"), (r"\bFiori\b", "Fee-oree"), (r"\bP([1-4])\b", r"P \1"),
    (r"\bEAM\b", "E A M"), (r"\bUAR\b", "U A R"), (r"\bKB\b", "K B"), (r"\bSOX\b", "socks"), (r"\bPune\b", "Poo-nay"), (r"\bIT\b", "I T"),
    (r"(\d+)%", r"\1 percent"),
]
def spoken(t):
    for pat, rep in SAY:
        t = re.sub(pat, rep, t)
    return t

voice = PiperVoice.load(str(ROOT / "voices" / f"{VOICE}.onnx"))
def pcm(text):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        (voice.synthesize_wav if hasattr(voice, "synthesize_wav") else voice.synthesize)(text, w)
    buf.seek(0)
    with wave.open(buf, "rb") as r:
        return r.readframes(r.getnframes())

ORD = ["one", "two", "three", "four", "five", "six", "seven", "eight"]  # task numbers as spoken
total = 0.0
for d in week["days"]:
    # The spoken lines, each tied to the part of the screen it reads.
    lines = [{"k": "goal", "say": f"Day {d['n']}, {d['dow']}. {d['title']}. {d['goal']}"}]
    for i, t in enumerate(d["tasks"]):
        lines.append({"k": "task", "i": i, "say": f"Task {ORD[i]}. {t['title']}. {t['do']}"})
        for j, s in enumerate(t.get("how", [])):
            lines.append({"k": "how", "i": i, "j": j, "say": ("How to do it. " if j == 0 else "") + s})
        lines.append({"k": "out", "i": i, "say": "What you should have at the end. " + t["output"]})
    lines.append({"k": "describe", "say": "How to describe today's duties. " + d["describe"]})
    frames, t0 = bytearray(), 0.0
    for ln in lines:
        data = pcm(spoken(ln.pop("say"))) + b"\0\0" * int(RATE * PAUSE)
        start, t0 = t0, t0 + len(data) / 2 / RATE
        ln["t"] = [round(start, 2), round(t0, 2)]
        frames += data
    mp3 = OUT / "audio2" / f"m2-w{N}-d{d['n']}.mp3"
    wav = mp3.with_suffix(".wav")
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(bytes(frames))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-ac", "1", "-ar", str(RATE), "-b:a", "32k", str(mp3)], check=True)
    wav.unlink()
    d["lines"], d["audio"], d["dur"] = lines, f"audio2/{mp3.name}", round(t0, 2)
    total += t0
    # Rotate the quiz options so the right answer is not always first.
    for qi, q in enumerate(d["quiz"]):
        n = len(q["options"]); r = (len(q["q"]) + qi + d["n"]) % n
        q["options"] = q["options"][-r:] + q["options"][:-r] if r else q["options"]
        q["answer"] = (q["answer"] + r) % n
    assert len(d["quiz"]) >= 3 and all(len(t["title"]) and len(t["do"]) and len(t["output"]) for t in d["tasks"])
    print(f"  day {d['n']}: {len(lines)} lines, {t0/60:.1f} min, {len(d['tasks'])} tasks")

# Interview: the app gets the questions only. Model answers go to the database.
q = lambda s: "'" + s.replace("'", "''") + "'"
rows = []
for i, it in enumerate(week["interview"], 1):
    if "model" not in it: continue   # model answers for this week were loaded straight into the database
    rows.append(f"({q(f'w{N}-q{i}')}, {N}, {i}, {q(it['q'])}, {q(it['model'])}, {q(json.dumps(it['points']))}::jsonb)")
if rows: (ROOT / "src2" / f"seed_week{N}.sql").write_text(
    "insert into public.helm_m2_questions (id, week, seq, question, model_answer, key_points) values\n" + ",\n".join(rows) +
    "\non conflict (id) do update set question = excluded.question, model_answer = excluded.model_answer, key_points = excluded.key_points, week = excluded.week, seq = excluded.seq;\n")
week["interview"] = [{"id": f"w{N}-q{i}", "q": it["q"]} for i, it in enumerate(week["interview"], 1)]
(OUT / "data2" / f"week{N}.js").write_text(f"window.HELM_M2 = window.HELM_M2 || {{}};\nwindow.HELM_M2[{N}] = /*DATA*/{json.dumps(week, ensure_ascii=False)};\n")
print(f"week {N}: {len(week['days'])} days, {total/60:.1f} min of narration, {len(rows)} interview questions")
