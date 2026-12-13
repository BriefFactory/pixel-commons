#!/usr/bin/env python3
"""slopcheck: flag AI-slop tells in prose files (and, with --code, in comments and strings).

Rule set merged from howshannon/slop-cop (MIT), weijt606/anti-vibe-writing (MIT),
BryanBenner/de-ai-gate (MIT), ryvn-dev/no-misread (MIT), Tomsabay/academic-deai-audit (MIT)
and Michael's house rules (no em dashes, no en dashes, "Brief Factory" is a name, not a tell).

Usage:
  slopcheck.sh FILE_OR_DIR [...] [--code] [--deep] [--json] [--summary] [--top N]
  echo "text" | slopcheck.sh -

Severity:
  HARD  banned always: dashes, zero-tolerance words, model residue, placeholders, stock phrases
  SOFT  watchlist: judge in context (tic words, structural reversals, formatting density)
  NOTE  low confidence (generic names, narration comments, the word "brief"), never fails the run
Exit code: 1 when any HARD hit exists, else 0. Suppress one line with the text 'slopcheck:ignore',
suppress a block between the HTML comments slopcheck:off and slopcheck:on (exact form, see SKILL).
"""
import argparse, json, os, re, subprocess, sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
PROSE_EXT = {".md", ".mdx", ".txt", ".rst", ".html", ".htm"}
CODE_EXT = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".py", ".sh", ".css", ".gd", ".lua", ".java", ".kt", ".swift", ".go", ".rs"}
SKIP_DIRS = {"test-results", "playwright-report", ".git", "node_modules", "dist", "build", "out", ".next", ".cache", "__pycache__", "venv", ".venv",
             "vendor", "coverage", "target", ".idea", ".gradle", "Pods"}
SKIP_NAMES = {"slopcheck.py", "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "LICENSE", "LICENSE.md", "LICENSE.txt", "CHANGELOG.md"}
MAX_BYTES = 1_500_000
TICK = "\x60"

def R(s, flags=re.I):
    return re.compile(s, flags)

EM, EN, BAR = "\u2014", "\u2013", "\u2015"
HARD = [
    ("em-dash", re.compile(EM + "|" + BAR), "U+2014 em dash: use a period, comma, colon or parentheses"),
    ("en-dash", re.compile(EN), "U+2013 en dash: use 'to' for ranges, a hyphen, or a comma"),
    ("spaced-double-hyphen", re.compile(r"\w\s--\s\w"), "double hyphen used as a dash"),
    ("quietly", R(r"\bquietly\b"), "zero-tolerance word 'quietly' (slop-cop)"),
    ("model-residue", R(r"oaicite|contentReference|turn\d+(search|news|view)\d*|grok_card|attributableIndex|\[cite[:_ ]|utm_source=(chatgpt|openai)"), "pasted citation or tool token"),
    ("chat-residue", R(r"\b(certainly!|sure, here('s| is)|here is the (revised|updated|rewritten)|i hope this helps|let me know if you (need|would like|want)|as an ai (language )?model|would you like me to)"), "chat framing left in the text"),
    ("placeholder", R(r"\[(insert|your name|your company|article title)[^\]]*\]|lorem ipsum|INSERT_[A-Z_]+|PASTE_\w+_HERE|\bXX-XX\b", re.I), "unfilled placeholder"),
    ("invisible-char", re.compile("[\u200b\u200c\u200d\u2060\ufeff\u00ad]"), "zero-width or soft-hyphen character"),
    ("stock-opener", R(r"in today'?s (fast[- ]paced|digital|ever[- ]changing|modern|competitive|world)|in an era of|in the ever[- ]evolving|ever[- ]evolving (landscape|world)|fast[- ]paced (world|digital|environment)|now more than ever|in a world where|imagine a world"), "stock opener"),
    ("stock-phrase", R(r"it'?s worth (noting|mentioning)|it is (worth noting|important to note)|it should be noted|important to note that|\bdelve[sd]?\b|\bdelving\b|a testament to|serves as a testament|stands as a testament|\btestament\b|\btapestry\b|let'?s (dive|delve|unpack|explore)|\bdive (deep )?into\b|deep dive|here'?s the thing|let that sink in|the kicker\b|move the needle|double down|at its core|at the end of the day|in conclusion|to sum up|in summary|all things considered|a plethora of|a myriad of|look no further|say goodbye to|take (it|your \w+) to the next level|unlock (your|the) (full )?potential|buckle up|stay tuned|game[- ]chang(er|ing)|paradigm shift|what nobody tells you|nobody talks about|the truth (nobody|about)|unpopular opinion|hot take:"), "stock phrase"),
    ("hype-word", R(r"\b(cutting[- ]edge|groundbreaking|revolutionar(y|ize[sd]?)|seamless(ly)?|world[- ]class|best[- ]in[- ]class|state[- ]of[- ]the[- ]art|next[- ]level|unparalleled|unprecedented|supercharg\w+|turbocharg\w+|transformative|holistic|synergy|synergies|one[- ]stop[- ]shop|end[- ]to[- ]end solution|production[- ]ready|enterprise[- ]grade|battle[- ]tested)\b"), "hype or empty praise"),
    ("ai-verb", R(r"\b(leverag(e|es|ed|ing)|utili[sz](e|es|ed|ing)|facilitat(e|es|ed|ing)|foster(s|ed|ing)?|bolster(s|ed|ing)?|underscor(e|es|ed|ing)|showcas(e|es|ed|ing)|elevat(e|es|ed|ing)|empower(s|ed|ing|ment)?|harness(es|ed|ing)?|streamlin(e|es|ed|ing)|unleash(es|ed|ing)?|embark(s|ed|ing)?|garner(s|ed|ing)?|boasts|pave the way|shed light on|resonate[sd]?|reimagin(e|es|ed|ing)|revolutioni[sz]e)\b"), "inflated verb: say what actually happens"),
    ("ai-adjective", R(r"\b(robust|comprehensive|pivotal|vibrant|meticulous(ly)?|intricate|multifaceted|nuanced|paramount|indelible|unwavering|compelling|actionable|myriad|bespoke)\b"), "inflated adjective"),
]
SOFT = [
    ("metaphor-noun", R(r"\b(realm of|beacon|symphony|ecosystem|landscape|interplay|treasure trove|rich tapestry)\b"), "metaphorical noun (fine only when literal)"),
    ("filler-adverb", R(r"\b(crucial|absolutely|basically|certainly|essentially|extremely|fundamentally|incredibly|interestingly|importantly|crucially|literally|obviously|truly|genuinely|honestly|deeply|inherently|inevitably|undoubtedly|ultimately|simply put)\b"), "empty intensifier"),
    ("tic-word", R(r"\b(actually|really|very|quite)\b(?=\s+\w+)"), "tic word (only when it adds nothing)"),
    ("journey-word", R(r"\b(journey|dynamic|enduring)\b"), "metaphor or filler adjective"),
    ("connector", R(r"(^|[.!?]\s+)(furthermore|moreover|additionally|consequently|notably|that being said|with that in mind|in essence)\b"), "stacked connector"),
    ("latinate", R(r"\b(commence[sd]?|numerous|individuals|approximately|prior to|subsequent to|in order to|a number of|with respect to|in terms of|pertaining to|due to the fact that|the fact that)\b"), "plain word is shorter"),
    ("reversal", R(r"\b(isn'?t|aren'?t|wasn'?t|weren'?t|is not|was not) (just|only|merely|simply )?[^.!?\n]{1,60}([,.;:]|\s+--|\u2014|\u2013)\s*(it'?s|it is|but|they'?re|this is|that'?s)\b|\bnot because [^.\n]{1,60}\. because\b|\bit'?s not [^.\n]{1,50}\.\s+it'?s\b|\bnot just [^.\n]{1,50}(,| but)"), "negation-reversal frame"),
    ("vague-quantifier", R(r"\b(most|many|some) (people|teams|companies|founders|developers|players|leaders|businesses|brands|creators) (get|are|don'?t|never|think|fail|miss)\b|\beveryone (is|knows|agrees)\b|\bnobody (tells|talks|knows|designed)\b"), "vague population or invented consensus"),
    ("rhetorical-setup", R(r"^\s*(here'?s (what|why|how|the)|what if\b|think about it|and that'?s (okay|fine|the point))|\bthe (result|catch|answer)\?\s"), "announces the point instead of making it"),
    ("audience-hook", R(r"\bwhether you'?re (a|an|new|looking|just)\b|\bready to (take|start|level|dive|unlock|transform)\b|\bperfect for (anyone|everyone|beginners|those)\b|\bdesigned to (help|empower|make)\b"), "marketing audience hook"),
    ("hedge-stack", R(r"\b(may|might|could|can) (potentially|possibly|perhaps)\b|\bit (seems|appears) (that )?(it )?(may|might|could)\b"), "stacked hedge"),
    ("vague-claim", R(r"\b(research shows|studies (show|have shown|consistently)|experts (agree|say)|it is widely (known|acknowledged)|countless|a wide (range|variety) of|endless possibilities|limitless)\b"), "unsupported authority or vague scale"),
    ("curly-quote", re.compile("[\u201c\u201d\u2018\u2019]"), "curly quote (type straight quotes)"),
    ("ellipsis-char", re.compile("\u2026"), "single-character ellipsis"),
    ("emoji-decor", re.compile("^\\s*(#{1,6}\\s+|[-*]\\s+)?[\U0001F300-\U0001FAFF\u2705\u274c\u2728\u26a1\u2b50]"), "emoji heading or bullet"),
    ("symbol-arrow", re.compile("[\u2192\u21d2\u2022\u25aa\u2020\u2021]"), "arrow or bullet symbol in prose"),
]
NOTE = [
    ("brief-word", R(r"\bbriefs?\b"), "'brief' as vague label: name the thing (not 'Brief Factory')"),
    ("flag-word", R(r"\bflag(s|ged|ging)?\b"), "'flag' as shorthand: say list, mark or name (feature flags are fine)"),
    ("real-word", R(r"\b(the )?real (work|talk|deal|magic|power|value|problem)\b"), "'real' as emphasis only"),
    ("the-point", R(r"\b(that'?s|this is|is) the point\b|\bthe point is\b"), "announced thesis"),
]
CODE_NOTE = [
    ("narration-comment", R(r"^\s*(//|#|\*|/\*+)\s*(this (function|method|class|code|module|file)|initiali[sz]e|import|define|set up|loop (through|over)|return(s)? the|helper|increment|create (a|an|the)|get the|check (if|whether)|handle(s)? the)\b"), "comment narrates the next line"),
    ("generic-name", R(r"\b(function|def|class|const|let|var|fn|func)\s+(\w*(Manager|Helper|Processor|Util|Utils|Utility|Wrapper|Handler|Service)\w*|processData|handleData|doStuff|getData|doSomething|myFunction|helperFunction)\b", 0), "generic or mushy name"),
    ("debug-log", R(r"\bconsole\.(log|debug)\(|\bprint\(\s*['\"](debug|here|test)"), "leftover debug output"),
    ("placeholder-impl", R(r"TODO:? ?implement|NotImplemented|not implemented|FIXME|HACK\b|pass\s*#\s*(todo|placeholder)"), "placeholder or unfinished path"),
]
CODE_SOFT = [
    ("empty-catch", R(r"catch\s*(\([^)]*\))?\s*\{\s*(//[^\n]*)?\s*\}|except(\s+\w+)?(\s+as\s+\w+)?:\s*pass\b|\.catch\(\s*\(\)\s*=>\s*(\{\s*\}|null|undefined)\s*\)"), "swallowed error"),
    ("broad-except", R(r"except\s+Exception\s*(as \w+)?:|except\s*:"), "broad exception catch"),
]

def mask(line):
    line = re.sub(r"https?://\S+", " ", line)
    line = re.sub(r"\bbriefs?(?=\s+factory)", "BRANDNAME", line, flags=re.I)
    line = re.sub(r"brief factory", "BRANDNAME", line, flags=re.I)
    return line

def strip_html(text):
    text = re.sub(r"(?is)<(script|style)\b.*?</\1>", lambda m: "\n" * m.group(0).count("\n"), text)
    text = re.sub(r"(?s)<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), text)
    text = re.sub(r"(?s)<[^>]+>", lambda m: " " + "\n" * m.group(0).count("\n"), text)
    for a, b in (("&nbsp;", " "), ("&amp;", "&"), ("&mdash;", EM), ("&ndash;", EN), ("&rsquo;", "'"), ("&lsquo;", "'"), ("&ldquo;", '"'), ("&rdquo;", '"'), ("&hellip;", "...")):
        text = text.replace(a, b)
    return text

def prose_lines(path, text, ext):
    if ext in (".html", ".htm"):
        text = strip_html(text)
    off = fence = False
    for i, raw in enumerate(text.splitlines(), 1):
        s = raw.strip()
        if "<!-- slopcheck:off -->" in raw: off = True; continue
        if "<!-- slopcheck:on -->" in raw: off = False; continue
        if off or "slopcheck:ignore" in raw: continue
        if ext in (".md", ".mdx") and s.startswith(TICK * 3):
            fence = not fence; continue
        if fence: continue
        if ext in (".md", ".mdx"):
            raw = re.sub(TICK + "[^" + TICK + "]*" + TICK, " ", raw)
            if re.match(r"^\s*\|?[\s:|-]+\|?\s*$", raw): continue
        yield i, raw

COMMENT = re.compile(r"(//[^\n]*|#(?!!)[^\n]*|/\*.*?\*/|<!--.*?-->)", re.S)
STRING = re.compile(r"""(?s)(?:"([^"\\\n]{18,}(?:\\.[^"\\\n]*)*)"|'([^'\\\n]{18,}(?:\\.[^'\\\n]*)*)'|\x60([^\x60]{18,})\x60)""")

def code_chunks(text):
    for m in COMMENT.finditer(text):
        body = m.group(0)
        start = text.count("\n", 0, m.start()) + 1
        for k, ln in enumerate(body.splitlines() or [body]):
            yield start + k, ln
    for m in STRING.finditer(text):
        body = next(g for g in m.groups() if g)
        if " " not in body or re.search(r"[{};=]\s*$|^https?:|^[./#]", body): continue
        start = text.count("\n", 0, m.start()) + 1
        for k, ln in enumerate(body.splitlines() or [body]):
            yield start + k, ln

def scan_text(lines, rules_by_sev):
    hits = []
    for ln, raw in lines:
        line = mask(raw)
        for sev, rules in rules_by_sev:
            for rid, rx, hint in rules:
                for m in rx.finditer(line):
                    hits.append({"line": ln, "sev": sev, "rule": rid, "match": m.group(0).strip()[:60], "hint": hint, "text": raw.strip()[:140]})
    seen, out = set(), []
    for h in hits:
        k = (h["line"], h["rule"], h["match"].lower())
        if k not in seen:
            seen.add(k); out.append(h)
    return out

def structure_hits(lines):
    hits = []
    paras = [(i, t.strip()) for i, t in lines if t.strip()]
    words = sum(len(t.split()) for _, t in paras)
    run = []
    for i, t in paras + [(0, "")]:
        w = re.sub(r"^[#>*\-\d.\s]+", "", t).split(" ")[0].lower().strip(",:;")
        if run and run[-1][1] == w and w not in {"the", "a", "and", "", "|", "-", "*", "#"} and not t.startswith("|"):
            run.append((i, w))
        else:
            if len(run) >= 3:
                hits.append({"line": run[0][0], "sev": "SOFT", "rule": "repeated-opener", "match": run[0][1], "hint": "%d consecutive lines start with '%s'" % (len(run), run[0][1]), "text": ""})
            run = [(i, w)]
    for i, t in paras:
        m = re.match(r"^#{1,6}\s+(.*)$", t)
        if m:
            ws = re.findall(r"[A-Za-z][A-Za-z'-]*", m.group(1))
            if len(ws) >= 4 and all(w[0].isupper() for w in ws):
                hits.append({"line": i, "sev": "SOFT", "rule": "title-case-heading", "match": m.group(1)[:50], "hint": "use sentence case", "text": t[:140]})
    joined = " ".join(t for _, t in paras)
    bold = len(re.findall(r"\*\*[^*]+\*\*", joined))
    if words >= 60 and bold / max(words, 1) * 100 > 3:
        hits.append({"line": 1, "sev": "SOFT", "rule": "bold-density", "match": "%d bold spans" % bold, "hint": "decorative bolding", "text": ""})
    sents = [len(s.split()) for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", joined)) if len(s.split()) > 2]
    if len(sents) >= 6:
        mean = sum(sents) / len(sents)
        sd = (sum((x - mean) ** 2 for x in sents) / len(sents)) ** 0.5
        band = sum(1 for x in sents if abs(x - mean) <= 3) / len(sents)
        if sd < 4.0 and band > 0.7:
            hits.append({"line": 1, "sev": "SOFT", "rule": "metronomic-rhythm", "match": "stdev %.1f, %d%% within 3 words of mean" % (sd, band * 100), "hint": "sentence lengths too even", "text": ""})
    return hits, words

def scan_file(path, args):
    ext = os.path.splitext(path)[1].lower()
    try:
        with open(path, encoding="utf-8", errors="replace") as f: text = f.read()
    except OSError:
        return None
    sevs = [("HARD", HARD), ("SOFT", SOFT), ("NOTE", NOTE)]
    if ext in PROSE_EXT or ext == "":
        lines = list(prose_lines(path, text, ext))
        hits = scan_text(lines, sevs)
        sh, words = structure_hits(lines)
        hits += sh
    elif args.code and ext in CODE_EXT:
        chunks = [(i, t) for i, t in code_chunks(text) if "slopcheck:ignore" not in t]
        hits = scan_text(chunks, sevs)
        code_lines = [(i + 1, t) for i, t in enumerate(text.splitlines()) if "slopcheck:ignore" not in t]
        hits += scan_text(code_lines, [("NOTE", CODE_NOTE), ("SOFT", CODE_SOFT)])
        words = sum(len(t.split()) for _, t in chunks)
    else:
        return None
    return {"file": path, "words": words, "hits": sorted(hits, key=lambda h: h["line"])}

def collect(paths, args):
    for p in paths:
        if os.path.isfile(p):
            yield p; continue
        for root, dirs, files in os.walk(p):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and (args.hidden or not d.startswith("."))]
            for fn in sorted(files):
                fp = os.path.join(root, fn)
                ext = os.path.splitext(fn)[1].lower()
                if fn in SKIP_NAMES or fn.startswith("LICENSE") or fn.endswith((".min.js", ".min.css", ".map")): continue
                if ext in PROSE_EXT or (args.code and ext in CODE_EXT):
                    try:
                        if os.path.getsize(fp) > MAX_BYTES: continue
                    except OSError: continue
                    yield fp

def deep(path):
    out = []
    ext = os.path.splitext(path)[1].lower()
    nm = os.path.join(TOOLS, "no-misread/lint/nomisread.py")
    if ext in (".md", ".txt", ".mdx") and os.path.exists(nm):
        r = subprocess.run([sys.executable, nm, "--check", path], capture_output=True, text=True)
        try:
            j = json.loads(r.stdout)
            out.append("no-misread: %s; tells/100w %s; sentence stdev %s; metronomic=%s" % (j.get("verdict"), j.get("tells_per_100w"), j.get("rhythm", {}).get("stdev_words"), j.get("rhythm", {}).get("reads_metronomic")))
        except Exception:
            pass
    ds = os.path.join(TOOLS, "academic-deai-audit/paper_audit.py")
    if ext in (".md", ".txt") and os.path.exists(ds):
        r = subprocess.run([sys.executable, ds, path], capture_output=True, text=True)
        m = re.search(r"\[(\w+)\]\s+\S+\s+Score:\s+(\d+)/100", r.stdout)
        if m: out.append("academic-deai-audit: %s %s/100" % (m.group(1), m.group(2)))
    gate = os.path.join(TOOLS, "de-ai-gate/cli.mjs")
    if ext in (".html", ".htm") and os.path.exists(gate):
        r = subprocess.run(["node", gate, "--html", path, "--warn-only"], capture_output=True, text=True)
        m = re.search(r"(\d+) HARD violations", r.stdout)
        if m: out.append("de-ai-gate: %s HARD" % m.group(1))
    return out

def main():
    ap = argparse.ArgumentParser(description="Flag AI-slop tells.")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--code", action="store_true", help="also scan comments, long strings and code smells in source files")
    ap.add_argument("--deep", action="store_true", help="also run the cloned de-ai tools and print their verdicts")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--summary", action="store_true", help="per-file counts only")
    ap.add_argument("--top", type=int, default=0, help="show only the N worst files")
    ap.add_argument("--hidden", action="store_true", help="descend into dot folders")
    ap.add_argument("--no-notes", action="store_true")
    args = ap.parse_args()

    results = []
    if args.paths == ["-"]:
        text = sys.stdin.read()
        lines = list(prose_lines("-", text, ".md"))
        hits = scan_text(lines, [("HARD", HARD), ("SOFT", SOFT), ("NOTE", NOTE)])
        sh, w = structure_hits(lines)
        results.append({"file": "-", "words": w, "hits": sorted(hits + sh, key=lambda h: h["line"])})
    else:
        for p in collect(args.paths, args):
            r = scan_file(p, args)
            if r: results.append(r)
    for r in results:
        if args.no_notes: r["hits"] = [h for h in r["hits"] if h["sev"] != "NOTE"]
        c = {"HARD": 0, "SOFT": 0, "NOTE": 0}
        for h in r["hits"]: c[h["sev"]] += 1
        r["counts"] = c
        r["score"] = c["HARD"] * 3 + c["SOFT"]
        r["per100"] = round((c["HARD"] + c["SOFT"]) / max(r["words"], 1) * 100, 1)
    results.sort(key=lambda r: (-r["score"], r["file"]))
    shown = [r for r in results if r["hits"]]
    if args.top: shown = shown[:args.top]
    total = {k: sum(r["counts"][k] for r in results) for k in ("HARD", "SOFT", "NOTE")}
    if args.json:
        if args.deep:
            for r in shown: r["deep"] = deep(r["file"])
        print(json.dumps({"files_scanned": len(results), "totals": total, "files": shown}, indent=1))
    else:
        for r in shown:
            c = r["counts"]
            print("\n%s  HARD %d  SOFT %d  NOTE %d  (%d words, %s hits/100w)" % (r["file"], c["HARD"], c["SOFT"], c["NOTE"], r["words"], r["per100"]))
            if args.deep:
                for d in deep(r["file"]): print("   [deep] " + d)
            if not args.summary:
                for h in r["hits"]:
                    print("  %5d %-4s %-18s %r  %s" % (h["line"], h["sev"], h["rule"], h["match"], h["hint"]))
        print("\nScanned %d file(s). HARD %d, SOFT %d, NOTE %d. %s" % (len(results), total["HARD"], total["SOFT"], total["NOTE"], "FAIL" if total["HARD"] else "PASS (no HARD hits)"))
    sys.exit(1 if total["HARD"] else 0)

if __name__ == "__main__":
    main()
