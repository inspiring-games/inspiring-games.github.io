#!/usr/bin/env python3
"""Adds the 'Scripture index' button to the other pages. Run once from the project root:
     python3 tools/add_scriptureindex_page.py
Safe to run again."""
import json, os, re
LINK = '<a href="scripture-index.html" data-plan="index">Scripture index</a>'
for fn in ("index.html", "two-years.html", "three-years.html", "cross-references.html"):
    if not os.path.exists(fn): print(fn, ": missing"); continue
    s = open(fn, encoding="utf-8").read()
    if "scripture-index.html" in s: print(fn, ": already has the link"); continue
    m = re.search(r'([ \t]*)(<a href="cross-references\.html"[^>]*>.*?</a>)', s, re.S)
    if not m: print(fn, ": could not find the nav - add this line inside <nav id=\"plan-nav\"> yourself:\n   ", LINK); continue
    s = s[:m.end()] + "\n" + m.group(1) + LINK + s[m.end():]
    open(fn, "w", encoding="utf-8").write(s); print(fn, ": link added")
bible = json.load(open("data/bible.json", encoding="utf-8"))
ui = json.load(open("data/index-ui.json", encoding="utf-8"))
changed = False
for code, lang in bible["langs"].items():
    if code in ui and "planindex" not in lang["ui"]:
        lang["ui"]["planindex"] = ui[code]["nav"]; changed = True
if changed:
    json.dump(bible, open("data/bible.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("data/bible.json: added 'planindex' texts")
if os.path.exists("assets/lastpage.js"):
    s = open("assets/lastpage.js", encoding="utf-8").read()
    if "scripture-index" not in s:
        s2 = re.sub(r"('cross-references\.html')\s*\}", r"\1,\n                'scripture-index': 'scripture-index.html' }", s, count=1)
        if s2 != s: open("assets/lastpage.js", "w", encoding="utf-8").write(s2); print("assets/lastpage.js: the new page is remembered too")
        else: print("assets/lastpage.js: could not patch - add  'scripture-index': 'scripture-index.html'  to its PAGES list")
