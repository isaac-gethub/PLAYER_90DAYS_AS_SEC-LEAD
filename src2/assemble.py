#!/usr/bin/env python3
"""Assemble app/advanced.html from the template, the Module 1 styles and the built Module 2 weeks."""
import re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
css = re.search(r"<style>(.*?)</style>", (ROOT / "app" / "index.html").read_text(), re.S).group(1)
weeks = sorted(int(p.stem[4:]) for p in (ROOT / "app" / "data2").glob("week*.js"))
tags = "\n".join(f'<script src="data2/week{n}.js"></script>' for n in weeks)
t = (ROOT / "src2" / "advanced.tpl.html").read_text()
t = t.replace("/*BASE_CSS*/", css).replace("<!--DATA_SCRIPTS-->", tags)
(ROOT / "app" / "advanced.html").write_text(t)
print("advanced.html written; weeks", weeks)
