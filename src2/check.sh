#!/bin/sh
# Build one Module 2 week, reassemble the page, check the data and print the question hashes.
N=$1; cd "$(dirname "$0")/.."
python3 -W ignore src2/build2.py $N 2>&1 | tail -12 && python3 src2/assemble.py && node -e "
global.window={};require('./app/data2/week$N.js');const w=window.HELM_M2[$N];
let bad=0;w.days.forEach(d=>{d.lines.forEach(l=>{if(l.k==='how'&&!(d.tasks[l.i].how||[])[l.j])bad++;if(l.i!=null&&!d.tasks[l.i])bad++});d.quiz.forEach(q=>{if(!(q.answer>=0&&q.answer<q.options.length))bad++})});
console.log('days',w.days.map(d=>d.n).join(','),'tasks',w.days.reduce((a,d)=>a+d.tasks.length,0),'quiz',w.days.reduce((a,d)=>a+d.quiz.length,0),'bad refs',bad,'interview',w.interview.length)" && python3 -c "
import json,hashlib
for i,it in enumerate(json.load(open('src2/week$N.json'))['interview'],1): print(f'w$N-q{i}', hashlib.md5(it['q'].encode()).hexdigest())" && rm -rf out/m2w$N && mkdir -p out/m2w$N/data2 out/m2w$N/audio2 && cp app/advanced.html out/m2w$N/ && cp app/data2/week$N.js out/m2w$N/data2/ && cp app/audio2/m2-w$N-*.mp3 out/m2w$N/audio2/
