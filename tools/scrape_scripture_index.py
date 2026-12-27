#!/usr/bin/env python3
"""
Collect the scripture indexes of the Watch Tower Publications Index (WOL) into one merged,
de-duplicated database, one file per Bible book: data/scripture-index/01.json ... 66.json

Two volumes are read:
  1 = Index 1986-2026   (WOL documents 1200270001 ... 1200270066)
  2 = Index 1930-1985   (WOL documents 1200020001 ... 1200020066)

The script finds the project folder by itself, so it can be started from anywhere.

  python3 tools/scrape_scripture_index.py selftest
  python3 tools/scrape_scripture_index.py probe  --vol 1 --book 1
  python3 tools/scrape_scripture_index.py scrape               # both volumes, all 66 books
  python3 tools/scrape_scripture_index.py scrape --books 1-5   # only some books
  python3 tools/scrape_scripture_index.py build                # merge cached pages again, no internet

Output per verse (key "chapter:verse"), in the order of the index (newest volume first):
  "1:1": [["ijwbq articles", [["82","1.0.0"],["125","1.0.2"],["173","1.0.4"]]],
          ["it-1", [["526-527","1.0.15"],["667","1.0.19"]]], ["gu", [["8-9",null]]], ...]
  A locator with a link carries "volume.paragraph.item": the article link is
  https://wol.jw.org/en/wol/pc/r1/lp-e/<document>/<paragraph>/<item>   (document = 1200270000+book for
  volume 1, 1200020000+book for volume 2). Locators of publications that are not on WOL have null.
"""
import argparse, json, os, re, sys, time, urllib.request, urllib.error
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VOLUMES = {1: 1200270000, 2: 1200020000}
BOOKS = ["Genesis","Exodus","Leviticus","Numbers","Deuteronomy","Joshua","Judges","Ruth","1 Samuel","2 Samuel","1 Kings","2 Kings","1 Chronicles","2 Chronicles","Ezra","Nehemiah","Esther","Job","Psalms","Proverbs","Ecclesiastes","Song of Solomon","Isaiah","Jeremiah","Lamentations","Ezekiel","Daniel","Hosea","Joel","Amos","Obadiah","Jonah","Micah","Nahum","Habakkuk","Zephaniah","Haggai","Zechariah","Malachi","Matthew","Mark","Luke","John","Acts","Romans","1 Corinthians","2 Corinthians","Galatians","Ephesians","Philippians","Colossians","1 Thessalonians","2 Thessalonians","1 Timothy","2 Timothy","Titus","Philemon","Hebrews","James","1 Peter","2 Peter","1 John","2 John","3 John","Jude","Revelation"]

# ---------------------------------------------------------------- page -> paragraphs of (text, href) cells
BLOCK = {"p","div","li","ul","ol","h1","h2","h3","h4","h5","h6","br","section","article","header","footer","table","tr","td","th","aside","nav","dl","dt","dd","blockquote","main"}
class Paragraphs(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.paras, self.cells, self.tbuf, self.abuf, self.href, self.skip = [], [], [], [], None, 0
    def _text(self):
        t = "".join(self.tbuf); self.tbuf = []
        if t.strip(): self.cells.append((t, None))
    def _flush(self):
        self._text()
        if self.cells: self.paras.append(self.cells)
        self.cells = []
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"): self.skip += 1; return
        if tag == "a":
            self._text(); self.href = dict(attrs).get("href", ""); self.abuf = []; return
        if tag in BLOCK: self._flush()
    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"): self.skip = max(0, self.skip - 1); return
        if tag == "a":
            if self.href is not None:
                t = "".join(self.abuf)
                if t.strip(): self.cells.append((t, self.href))
            self.href, self.abuf = None, []; return
        if tag in BLOCK: self._flush()
    def handle_data(self, data):
        if self.skip: return
        (self.abuf if self.href is not None else self.tbuf).append(data)
def paragraphs(html):
    p = Paragraphs(); p.feed(html); p._flush(); return p.paras

# ---------------------------------------------------------------- paragraph -> verse keys + groups
LABEL = re.compile(r"^(\d+):(\d+)[a-z]?(?:\s*[-–]\s*(?:(\d+):)?(\d+)[a-z]?)?$")
LOC = r"\d+[a-z]?(?:-\d+[a-z]?)?"
PCURL = re.compile(r"/pc/r1/lp-e/(\d+)/(\d+)/(\d+)")

def verse_keys(label, counts=None):
    label = label.strip().replace("\u2013", "-")
    m = LABEL.match(label)
    if m:
        c, v = int(m.group(1)), int(m.group(2))
        if m.group(4) is None: return ["%d:%d" % (c, v)], None
        c2, v2 = (int(m.group(3)) if m.group(3) else c), int(m.group(4))
        if c2 == c and v2 >= v and v2 - v < 400: return ["%d:%d" % (c, x) for x in range(v, v2 + 1)], None
        return ["%d:%d" % (c, v)], "range across chapters stored at its first verse: " + label
    m = re.match(r"^verses?\s+(\d+)[a-z]?(?:\s*-\s*(\d+)[a-z]?)?$", label, re.I)   # one-chapter books: "verse 1", "verse 5-7"
    if m:
        v, v2 = int(m.group(1)), int(m.group(2) or m.group(1))
        if v2 >= v and v2 - v < 400: return ["1:%d" % x for x in range(v, v2 + 1)], None
    m = re.match(r"^(\d+):(\D.*)$", label)          # e.g. "3:superscription"
    if m: return ["%d:0" % int(m.group(1))], "stored as verse 0: " + label
    return [], "unknown verse label: " + label

def link_ref(href, vol, book):
    m = PCURL.search(href or "")
    if not m: return None
    doc, p, n = int(m.group(1)), m.group(2), m.group(3)
    if doc == VOLUMES[vol] + book: return "%d.%s.%s" % (vol, p, n)
    return "%d.%s.%s" % (doc, p, n)                    # document of another kind: keep the full id

def groups_from_cells(cells, vol, book):
    S, H = "", []
    for text, href in cells:
        t = re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()
        if not t: continue
        if S: S += " "; H.append(None)
        S += t; H += [href] * len(t)
    atoms = []
    for m in re.finditer(r"[^,;]+[,;]?", S):
        seg = m.group(0); text = seg.rstrip(",;").strip(); delim = seg[-1] if seg[-1] in ",;" else ""
        href = next((H[i] for i in range(m.start(), m.end()) if H[i]), None)
        if text: atoms.append((text, delim, href))
    groups, cur, prev = [], None, ";"
    for text, delim, href in atoms:
        ref = link_ref(href, vol, book)
        if cur is not None and prev == "," and re.fullmatch(LOC, text):
            cur[1].append([text, ref])
        else:
            parts = text.rsplit(" ", 1)
            if len(parts) == 2 and re.fullmatch(LOC, parts[1]): pub, loc = parts
            else: pub, loc = text, ""
            cur = [pub.strip(), [[loc, ref]]]; groups.append(cur)
        prev = delim
    return groups

def parse_book_html(html, vol, book, notes=None):
    """-> {"chapter:verse": groups}"""
    out = {}
    for cells in paragraphs(html):
        i = 0
        while i < len(cells) and not cells[i][0].strip(): i += 1
        if i >= len(cells): continue
        text, href = cells[i]
        if not href or "/bc/" not in href: continue
        keys, note = verse_keys(text)
        if note and notes is not None: notes.append(note)
        if not keys: continue
        groups = groups_from_cells(cells[i + 1:], vol, book)
        for k in keys: out[k] = merge_groups(out.get(k, []), groups)
    return out

# ---------------------------------------------------------------- merging
def norm_pub(p): return re.sub(r"\s+", " ", p).strip()
def merge_groups(*lists):
    """Union of group lists: same publication -> one group; same locator -> one item (a link wins over none)."""
    res, pos = [], {}
    for lst in lists:
        for pub, items in lst:
            key = norm_pub(pub)
            if key not in pos:
                pos[key] = len(res); res.append([pub, []])
            tgt = res[pos[key]][1]
            for loc, ref in items:
                for it in tgt:
                    if it[0] == loc:
                        if it[1] is None and ref: it[1] = ref
                        break
                else: tgt.append([loc, ref])
    return res
def vkey(k):
    c, v = k.split(":"); return (int(c), int(v))

def write_book(path, book, verses):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    lines = ["  %s: %s" % (json.dumps(k), json.dumps(verses[k], ensure_ascii=False, separators=(",", ":"))) for k in sorted(verses, key=vkey)]
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: f.write('{"b":%d,"v":{\n%s\n}}\n' % (book, ",\n".join(lines)))
    os.replace(tmp, path)

# ---------------------------------------------------------------- fetching
def fetch(url, a):
    req = urllib.request.Request(url, headers={"User-Agent": a.user_agent, "Accept-Language": "en"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=90) as r: return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            wait = int(e.headers.get("Retry-After", "0") or 0) or 5 * (attempt + 1) ** 2
            print("  HTTP %s - waiting %ss" % (e.code, wait), file=sys.stderr); time.sleep(wait)
        except (urllib.error.URLError, TimeoutError) as e:
            print("  network error %s - retrying" % e, file=sys.stderr); time.sleep(5 * (attempt + 1))
    raise SystemExit("giving up on " + url)
def page_url(vol, book): return "https://wol.jw.org/en/wol/d/r1/lp-e/%d" % (VOLUMES[vol] + book)
def get_page(a, vol, book):
    path = os.path.join(a.cache, "html_%d_%02d.html" % (vol, book))
    if os.path.exists(path) and not a.refresh:
        with open(path, encoding="utf-8") as f: return f.read(), False
    html = fetch(page_url(vol, book), a)
    if html is not None:
        os.makedirs(a.cache, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f: f.write(html)
    return html, True
def parsed_path(a, vol, book): return os.path.join(a.cache, "parsed_%d_%02d.json" % (vol, book))

def parse_books(spec):
    if not spec: return list(range(1, 67))
    out = []
    for part in spec.split(","):
        if "-" in part: x, y = part.split("-"); out += range(int(x), int(y) + 1)
        else: out.append(int(part))
    return out

def build_book(a, book):
    """merge the cached parsed volumes of one book into data/scripture-index/NN.json"""
    lists, used = [], []
    for vol in (1, 2):                         # newest volume first
        p = parsed_path(a, vol, book)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f: lists.append(json.load(f)); used.append(vol)
    if not lists: return 0, used, 0
    verses, before = {}, 0
    for d in lists:
        for k, groups in d.items():
            before += sum(len(g[1]) for g in groups)
            verses[k] = merge_groups(verses.get(k, []), groups)
    after = sum(len(g[1]) for v in verses.values() for g in v)
    write_book(os.path.join(a.out_dir, "%02d.json" % book), book, verses)
    return len(verses), used, before - after

def cmd_scrape(a):
    vols = a.vol or [1, 2]; total = 0
    for book in parse_books(a.books):
        for vol in vols:
            html, live = get_page(a, vol, book)
            if html is None: print("  %s vol %d: page not found" % (BOOKS[book - 1], vol)); continue
            notes = []; verses = parse_book_html(html, vol, book, notes)
            with open(parsed_path(a, vol, book), "w", encoding="utf-8") as f: json.dump(verses, f, ensure_ascii=False)
            print("  %-16s volume %d: %5d verses" % (BOOKS[book - 1], vol, len(verses)) + ("   (%d notes)" % len(notes) if notes else ""))
            for n in notes[:3]: print("      note:", n)
            if not verses: print("      WARNING: nothing found. Run 'probe' for this book and send me the output.")
            if live: time.sleep(a.delay)
        n, used, dup = build_book(a, book); total += n
        print("  -> %02d.json: %d verses (volumes %s, %d duplicate entries removed)" % (book, n, "+".join(map(str, used)) or "-", dup))
    print("done, %d verses in total" % total)
def cmd_build(a):
    for book in parse_books(a.books):
        n, used, dup = build_book(a, book)
        if n: print("%02d.json: %d verses (volumes %s, %d duplicates removed)" % (book, n, "+".join(map(str, used)), dup))
def cmd_probe(a):
    vol, book = a.vol[0] if a.vol else 1, a.book
    html, _ = get_page(a, vol, book)
    if html is None: raise SystemExit("page not found: " + page_url(vol, book))
    notes = []; verses = parse_book_html(html, vol, book, notes)
    paras = paragraphs(html)
    print("URL:", page_url(vol, book)); print("HTML bytes:", len(html), " paragraphs:", len(paras), " verses with entries:", len(verses))
    print("\n--- first paragraphs as the script sees them ---")
    for cells in paras[:6]: print("  ", " | ".join(("[%s]" % t.strip()[:40]) if h else t.strip()[:40] for t, h in cells[:6]))
    print("\n--- parsed ---")
    for k in sorted(verses, key=vkey)[:4]:
        print(k, json.dumps(verses[k][:4], ensure_ascii=False)[:300])
    nl = sum(1 for v in verses.values() for g in v for it in g[1] if it[1]); nn = sum(1 for v in verses.values() for g in v for it in g[1] if not it[1])
    print("locators with a link: %d, without: %d" % (nl, nn))
    for n in notes[:10]: print("note:", n)
    if not verses: print("\nNOTHING FOUND: the page markup differs from what this script expects. Send me this output.")

# ---------------------------------------------------------------- self test (text copied from the Genesis pages of both volumes)
def _pc(doc, p, n): return "https://wol.jw.org/en/wol/pc/r1/lp-e/%d/%d/%d" % (doc, p, n)
def _verse(doc, p, label, items):
    h = ['<p><a href="https://wol.jw.org/en/wol/bc/r1/lp-e/%d/%d/0">%s</a>' % (doc, p, label)]
    for text, n in items: h.append(' <a href="%s">%s</a>' % (_pc(doc, p, n), text) if n is not None else " " + text)
    return "".join(h) + "</p>"
NEW, OLD = 1200270001, 1200020001
FIXTURE = [
 _verse(NEW, 0, "1:1", [("ijwbq articles 82,",0),("125,",2),("173;",4),("ijwbv article 2;",6),("lff lesson 6;",8),("g21.3 10;",11),("wp19.1 5;",13),("it-1 526-527,",15),("667,",19),("1059,",21),("1075;",23),("it-2 284,",25),("1032;",27),("w15 6/1 5;",29),("g 10/15 8;",31),("g 3/14 5-6;",33),("w11 2/15 6-7;",36),("lc 24;",38),("bm 4;",40),("w07 2/15 5;",42),("g 11/07 8;",44),("g 9/06 19;",46),("g04 6/22 11;",48),("gf 7;",50),("ct 85;",52),("w92 2/1 9;",54),("si 14;",56),("gm 100-101;",58),("rs 62,",60),("415;",62),("g88 12/8 24",64)]),
 _verse(NEW, 1, "1:2", [("ijwbq article 173;",0),("lff lesson 6;",2),("g21.3 10;",4),("it-1 35,",6),("526-527;",8),("it-2 1020;",11),("w07 2/15 5-6;",13),("ct 93",15)]),
 _verse(NEW, 2, "1:3", [("ijwbq article 173;",0),("it-1 527;",2),("it-2 253,",4),("284;",6),("g 3/14 6;",8),("w11 2/15 8;",10),("w07 2/15 6;",12),("w04 1/1 28;",14),("ct 93-95;",16),("g91 6/8 13",18)]),
 _verse(NEW, 43, "2:17", [("ijwbq article 160;",0),("wp19.3 8;",2),("w18.04 5;",4),("it-1 548,",6),("596,",8),("676-677,",10),("772,",12),("853-854;",14),("it-2 15,",16),("67,",18),("247,",20),("963,",22),("1011,",24),("1123-1124;",26),("w15 3/1 4;",28),("w14 9/15 24-25;",30),("g 6/06 28-29;",33),("w03 1/1 4;",36),("wt 42-43,",39),("61-62;",41),("w01 1/15 4-5;",43),("la 22;",45),("gu 8-9;",None),("ct 116-117,",49),("170;",51),("ie 21;",53),("kl 56-58;",55),("jv 11;",57),("w91 3/1 6;",59),("g90 4/8 12-13;",61),("w89 8/1 13,",63),("22,",66),("24-25;",68),("tp 44-45",70)]),
 _verse(NEW, 136, "7:11", [("it-1 35,",0),("374,",2),("609-611,",4),("1059;",11),("bi12 1647;",None),("w04 1/1 30;",15),("gm 110-111",17)]),
]
FIXTURE_OLD = [
 _verse(OLD, 0, "1:1", [("g84 9/22 8;",0),("g83 3/22 13;",2),("g82 11/8 6-7;",4),("w81 2/15 3;",6),("g80 10/22 9;",8),("gh 58-59,",10),("64;",12),("w75 200;",14),("ml 6-8;",16),("w74 593;",18),("po 34-35;",20),("w72 646;",22),("w71 43;",24),("ad 390-391,",26),("476,",27),("741,",28),("1087,",29),("1551;",30),("g71 8/8 7;",31),("w70 119,",33),("645;",35),("is 18, 21;",None),("w64 586;",40),("w63 459;",41),("g63 4/22 5;",None),("w62 426;",43),("g62 8/8 28;",None),("w61 56,",45),("113;",46),("ns 14; g61 2/8 5;",None),("w59 27;",49),("yw 41;",None),("w57 293;",51),("w55 303;",52),("w53 535;",53),("nh 34, 45; bn 21; lg 25; rm 33; tf 25, 29, 55",None)]),
 _verse(OLD, 1, "1:2", [("g83 3/22 13;",0),("gh 59;",2),("hs 13-14;",4),("ad 390-391;",6),("im 260;",None),("w63 460;",8),("w61 429;",9),("pa 10;",None),("w57 223;",11),("nh 37;",None),("w51 420;",13),("w44 180; tf 61; w32 203",None)]),
 _verse(OLD, 19, "1:20", [("ce 32;",0),("bi12-81 1445;",None),("gh 67;",3),("w74 306;",5),("bi8-71 1351; bi12-70 1447; im 135, 143;",None),("w63 232;",11),("bi8-63 3554; g63 4/22 5; bi12-61 1445; g61 11/22 6;",None),("w57 543;",16),("w53 538;",17),("nh 54; tf 67; w39 268; w32 58; w31 76, 250",None)]),
]
def _page(paras): return "<html><body><h1>GENESIS</h1>" + "".join(paras) + "</body></html>"
def sample_data():
    new = parse_book_html(_page(FIXTURE), 1, 1); old = parse_book_html(_page(FIXTURE_OLD), 2, 1)
    verses = {}
    for d in (new, old):
        for k, g in d.items(): verses[k] = merge_groups(verses.get(k, []), g)
    return new, old, verses
def cmd_selftest(a):
    new, old, verses = sample_data()
    g = new["1:1"]
    assert g[0] == ["ijwbq articles", [["82", "1.0.0"], ["125", "1.0.2"], ["173", "1.0.4"]]], g[0]
    assert g[1] == ["ijwbv article", [["2", "1.0.6"]]] and g[3] == ["g21.3", [["10", "1.0.11"]]]
    assert g[5] == ["it-1", [["526-527", "1.0.15"], ["667", "1.0.19"], ["1059", "1.0.21"], ["1075", "1.0.23"]]]
    assert ["g 10/15", [["8", "1.0.31"]]] in g and ["w11 2/15", [["6-7", "1.0.36"]]] in g and ["g88 12/8", [["24", "1.0.64"]]] == g[-1]
    assert ["gu", [["8-9", None]]] in new["2:17"] and ["bi12", [["1647", None]]] in new["7:11"]
    assert ["is", [["18", None], ["21", None]]] in old["1:1"] and ["nh", [["34", None], ["45", None]]] in old["1:1"]
    assert old["1:1"][-1] == ["tf", [["25", None], ["29", None], ["55", None]]], old["1:1"][-1]
    assert ["bi8-71", [["1351", None]]] in old["1:20"] and ["w31", [["76", None], ["250", None]]] == old["1:20"][-1]
    # the same verse in both volumes: one list, same publication merged, links kept, no duplicate locators
    m = merge_groups(new["1:1"], [["g21.3", [["10", None], ["11", "2.0.0"]]], ["ad", [["390", None]]]])
    assert [x for x in m if x[0] == "g21.3"] == [["g21.3", [["10", "1.0.11"], ["11", "2.0.0"]]]] and m[-1] == ["ad", [["390", None]]]
    assert merge_groups([["w1", [["5", None]]]], [["w1", [["5", "1.0.1"]]]]) == [["w1", [["5", "1.0.1"]]]]
    assert verse_keys("3:5-7")[0] == ["3:5", "3:6", "3:7"] and verse_keys("3:superscription")[0] == ["3:0"]
    assert verse_keys("verse 1")[0] == ["1:1"] and verse_keys("Verse 5-7")[0] == ["1:5", "1:6", "1:7"]
    one = parse_book_html(_page([_verse(1200270057, 0, "verse 1", [("w15 2/15 12;", 0), ("it-2 666;", 2)]), _verse(1200270057, 1, "verse 2", [("ct 5", 0)])]), 1, 57)
    assert one["1:1"] == [["w15 2/15", [["12", "1.0.0"]]], ["it-2", [["666", "1.0.2"]]]] and "1:2" in one, one
    print("selftest ok: %d + %d verses in the samples, %d locators in 1:1 of volume 1" % (len(new), len(old), sum(len(x[1]) for x in new["1:1"])))
    return verses
def cmd_sample(a):
    verses = cmd_selftest(a); write_book(os.path.join(a.out_dir, "01.json"), 1, verses)
    print("wrote %d verses to %s" % (len(verses), os.path.join(a.out_dir, "01.json")))

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["selftest", "probe", "scrape", "build", "sample"])
    p.add_argument("--vol", type=int, action="append", choices=[1, 2], help="volume (repeatable; default both)")
    p.add_argument("--books", help="e.g. 1-5,19,43 (default all 66)"); p.add_argument("--book", type=int, default=1)
    p.add_argument("--out-dir", default=None, help="default: <project>/data/scripture-index")
    p.add_argument("--cache", default=None, help="default: <project>/.wol-cache/scripture-index")
    p.add_argument("--refresh", action="store_true", help="ignore cached pages")
    p.add_argument("--delay", type=float, default=2.0, help="seconds between live requests (default 2)")
    p.add_argument("--user-agent", default="BibleGems-index-script/1.0 (personal study project)")
    a = p.parse_args()
    a.out_dir = a.out_dir or os.path.join(ROOT, "data", "scripture-index")
    a.cache = a.cache or os.path.join(ROOT, ".wol-cache", "scripture-index")
    {"selftest": cmd_selftest, "probe": cmd_probe, "scrape": cmd_scrape, "build": cmd_build, "sample": cmd_sample}[a.command](a)
if __name__ == "__main__": main()
