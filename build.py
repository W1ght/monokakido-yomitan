"""Convert moopoint Monokakido MDX dictionaries to Yomitan.

Usage: python build.py <dictionary-id> <source-dir> <out-dir>
       (dictionary ids: see DICTS below; source-dir holds <STEM>.mdx / <STEM>.mdd / style.css)

What the source looks like
--------------------------
* Article records are keyed `headword (N)`.  Plain headword keys are only a search
  shell (`<div data-mk-search-query=...>`) resolved at runtime by Monokakido's search
  script, or `@@@LINK=` redirects.
* The search script's index lives in the MDD as JSON (`monokakido-search/*.js`):
  `native-<tab>-<n>.js` maps a folded lookup string to row numbers, `rows-<n>.js`
  (`rowSize` rows per file) maps a row to `[article key, anchor id, label html, ...]`.
  This is the exact word -> article(-section) mapping the app uses, so we use it for
  every lookup form: derived words and phrases resolve to the section they live in.
* Every element carries `data-monokakido-tag`; the publisher's CSS (inside the
  generated style.css) targets those tags.  We emit them as `data-sc-class` and
  translate the CSS (see css_translate.py).
"""
from __future__ import annotations

import collections
import glob
import json
import os
import re
import sys
import zipfile
from pathlib import Path

from lxml import html as lhtml
from mdict_utils.base.readmdict import MDD, MDX

sys.path.insert(0, str(Path(__file__).resolve().parent))
import css_translate  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
REVISION = "2026.12.23"
REPO = "W1ght/monokakido-yomitan"
BANK = 5000

DICTS = {
    "cobuild-en-zh": {
        "stem": "CCADF.E", "tabs": ["Word", "Phrase"],
        "css": '[data-sc-class~="lbgeo"], [data-sc-class~="lbprag"], [data-sc-class~="lbregister"], '
               '[data-sc-class~="lbsubjfld"], [data-sc-class~="lbtm"] { font-size: .85em; }\n',
        "title": "柯林斯高阶英汉双解 (COBUILD EN-ZH)", "zip": "cobuild-advanced-en-zh.zip",
        "source": "en", "target": "zh",
        "description": "Collins COBUILD Advanced Learner's English-Chinese Dictionary（物書堂版 CCADF.E，moopoint MDX）转换。"
                       "CEFR 等级、句型、英汉双解例句、同类词；短语和派生词按物書堂搜索索引单独成条。",
        "attribution": "Collins COBUILD Advanced Learner's English-Chinese Dictionary © HarperCollins Publishers; Monokakido edition.",
    },
    "ced24": {
        "stem": "CED24.E", "tabs": ["Word", "Phrase"],
        "title": "Collins English Dictionary 2024", "zip": "collins-english-dictionary-2024.zip",
        "source": "en", "target": "en",
        "description": "Collins English Dictionary with Thesaurus 2024（物書堂版 CED24.E，moopoint MDX）转换，"
                       "英英大词典 + 同义词词库；派生词、习语、短语动词按物書堂搜索索引单独成条。",
        "attribution": "Collins English Dictionary © HarperCollins Publishers; Monokakido edition.",
    },
    "olt": {
        "stem": "OLT.E", "tabs": ["Word"], "key_terms": True, "only_indexed": True, "naming": "label",
        "title": "Oxford Learner's Thesaurus", "zip": "oxford-learners-thesaurus.zip",
        "source": "en", "target": "en",
        "description": "Oxford Learner's Thesaurus: A dictionary of synonyms（物書堂版 OLT.E，moopoint MDX）转换。"
                       "近义词组逐词辨析、例句、句型；组内每个词都能直接查到所在段落。",
        "attribution": "Oxford Learner's Thesaurus © Oxford University Press; Monokakido edition.",
    },
    "peu4": {
        "stem": "PEU4.E", "tabs": ["Index"], "key_terms": True, "only_indexed": True, "naming": "title",
        "title": "Practical English Usage (4th ed.)", "zip": "practical-english-usage-4.zip",
        "source": "en", "target": "en",
        "description": "Michael Swan, Practical English Usage, 4th edition（物書堂版 PEU4.E，moopoint MDX）转换。"
                       "按书后索引查词，跳到讲该词用法的小节。",
        "attribution": "Practical English Usage, 4th edition, Michael Swan © Oxford University Press; Monokakido edition.",
    },
    "ocd": {
        "stem": "OCD.E", "tabs": ["Word"], "key_terms": True, "only_indexed": True,
        "title": "Oxford Collocations Dictionary", "zip": "oxford-collocations-dictionary.zip",
        "source": "en", "target": "en",
        "description": "Oxford Collocations Dictionary for students of English（物書堂版 OCD.E，moopoint MDX）转换。",
        "attribution": "Oxford Collocations Dictionary © Oxford University Press; Monokakido edition.",
    },
}

DROP_TAGS = {"script", "link", "template", "svg", "img", "style", "wbr", "audio", "source", "meta"}
DROP_MKTAGS = {"audio", "entry-index", "Audio", "AudioBM", "AudioFM", "Media"}
STYLE_TAGS = {
    "i": {"fontStyle": "italic"}, "em": {"fontStyle": "italic"}, "var": {"fontStyle": "italic"},
    "b": {"fontWeight": "bold"}, "strong": {"fontWeight": "bold"},
    "small": {"fontSize": "0.85em"},
    "sup": {"verticalAlign": "super", "fontSize": "0.75em"},
    "sub": {"verticalAlign": "sub", "fontSize": "0.75em"},
}
PASS_TAGS = {"span", "div", "ul", "ol", "li", "table", "thead", "tbody", "tfoot", "tr", "td", "th", "br"}
HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
BLOCKISH = {"div", "section", "p", "ul", "ol", "li", "table", "tr", "nav", "pre"} | HEADINGS
# reader-generated `mk-*` classes that carry meaning (everything else with that prefix is app machinery):
# section titles of the thesaurus and the rule between numbered senses. Styled in EXTRA_CSS.
KEEP_MK_CLASSES = {"mk-reader-section", "mk-reader-sense-divider"}
SUFFIX = re.compile(r"\s*\(\d+\)$")


RAW_RUBY = re.compile(r"\{RB:([^:{}]*):[^{}]*\}")  # unprocessed ruby markup left in the source: {RB:数:すう}


def clean_text(s: str | None) -> str | None:
    """Undo markup the source leaves as literal text (raw ruby, double-escaped entities)."""
    if not s or ("{RB:" not in s and "&" not in s):
        return s
    return re.sub(r"&(amp|lt|gt);", lambda m: {"amp": "&", "lt": "<", "gt": ">"}[m.group(1)], RAW_RUBY.sub(r"\1", s))


def ws(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def label_text(h: str) -> str:
    h = re.sub(r'<span class="mk-row-rr".*?</span></span>', "", h, flags=re.S)
    h = re.sub(r"<[^>]+>", "", h)
    return ws(lhtml.fromstring(f"<span>{h}</span>").text_content()) if "&" in h else ws(h)


# ------------------------------------------------------------------ search index
def load_js(b: bytes):
    s = b.decode("utf-8")
    return json.loads(s[s.index("(") + 1:s.rindex(")")])


def load_index(mdd_path: str, tabs: list[str]):
    files = {}
    for k, v in MDD(mdd_path).items():
        ks = k.decode("utf-8", "replace").replace("\\", "/").lstrip("/")
        if ks.startswith("monokakido-search/") and ks.endswith(".js"):
            files[ks[len("monokakido-search/"):-3]] = v
    man = load_js(files["manifest"])
    size = man["rowSize"]
    rows = {}
    for name, b in files.items():
        m = re.fullmatch(r"rows-(\d+)", name)
        if m:
            base = int(m.group(1)) * size
            for j, r in enumerate(load_js(b)):
                rows[base + j] = r
    entries = []  # (tab, folded key, article key, anchor, label)
    for ti, t in enumerate(man["tabs"]):
        if t[0] not in tabs:
            continue
        for name, b in files.items():
            if not re.fullmatch(rf"native-{ti}-\d+", name):
                continue
            for e in load_js(b):
                trip = e[1]
                for i in range(0, len(trip) - 2, 3):
                    r = rows.get(trip[i + 1])
                    if r and isinstance(r[0], str):
                        entries.append((t[0], e[0], r[0], r[1] or "", label_text(r[2])))
    return man, entries


# ------------------------------------------------------------------ conversion
class Converter:
    def __init__(self, link_target):
        self.link_target = link_target  # article key -> query term

    def node(self, el):
        tag = el.tag if isinstance(el.tag, str) else None
        if tag is None or tag in DROP_TAGS:
            return None
        mk = el.get("data-monokakido-tag") or ""
        cls = (el.get("class") or "").split()
        if mk in DROP_MKTAGS or "mk-article-search" in cls or "mk-audio" in cls:
            return None
        kids = self.children(el)
        if "mk-native-compact-spacing" in cls or (tag == "span" and not mk and not cls and not el.get("lang")):
            return kids
        parent = el.getparent()
        if tag == "a" and parent is not None and parent.get("data-monokakido-tag") == "index":
            return {"tag": "div", "content": kids} if kids else None  # entry outline: one line per item
        if tag == "a":
            href = el.get("href") or ""
            if href.startswith("sound://"):
                return None
            if href.startswith("entry://"):
                key = href[8:].split("#")[0]
                key = re.sub(r"%([0-9A-Fa-f]{2})", lambda m: chr(int(m.group(1), 16)), key)
                q = self.link_target(key)
                if q:
                    inner = {"tag": "span", "data": {"class": "mk-link"}, "content": kids or [q]}
                    return {"tag": "a", "href": f"?query={q}&wildcards=off", "content": inner}
            return kids
        names = [mk] if mk else []
        names += [c for c in cls if not c.startswith("mk-") or c in KEEP_MK_CLASSES]
        out_tag = tag if tag in PASS_TAGS else ("div" if tag in BLOCKISH else "span")
        style = None
        if tag in STYLE_TAGS:
            style = dict(STYLE_TAGS[tag])
        if tag in css_translate.MAPPED_ELEMENTS:
            names.append(tag)
        if tag == "section":
            names.append("section")
        if out_tag == "br":
            return {"tag": "br"}
        n = {"tag": out_tag}
        if names:
            n["data"] = {"class": " ".join(dict.fromkeys(names))}
        if style:
            n["style"] = style
        if el.get("lang") and out_tag not in ("tr",):
            n["lang"] = el.get("lang")
        if out_tag in ("td", "th"):
            for a, k in (("colspan", "colSpan"), ("rowspan", "rowSpan")):
                if el.get(a, "").isdigit():
                    n[k] = int(el.get(a))
        if kids:
            n["content"] = kids if len(kids) > 1 else kids[0]
        elif out_tag in ("span", "div") and not names:
            return None
        return n

    def children(self, el) -> list:
        out = []

        def add(x):
            if x is None or x == "":
                return
            if isinstance(x, list):
                for y in x:
                    add(y)
            elif isinstance(x, str) and out and isinstance(out[-1], str):
                out[-1] += x
            else:
                out.append(x)

        add(el.text)
        for c in el:
            add(self.node(c))
            add(c.tail)
        # after merging: the source wraps single brackets in spans, so the markup spans several nodes
        return [clean_text(x) if isinstance(x, str) else x for x in out]


POS_RULES = [
    (re.compile(r"phrasal\s+verb|PHR-?V", re.I), "v_phr"),
    (re.compile(r"\bverb\b|\bvb\b|^V(-|$)|^v$", re.I), "v"),
    (re.compile(r"\bnoun\b|^N(-|$)|^n$|pl n|n sing", re.I), "n"),
    (re.compile(r"\badj(ective)?\b|^ADJ", re.I), "adj"),
    (re.compile(r"\badv(erb)?\b|^ADV", re.I), "adv"),
]


def rules_from(el, term: str) -> str:
    found = []
    for p in el.xpath('.//*[@data-monokakido-tag="posp" or @data-monokakido-tag="pos" or @data-monokakido-tag="xpos"]'):
        t = ws(p.text_content())
        for rx, r in POS_RULES:
            if rx.search(t):
                found.append(r)
                break
    rs = set(found)
    if "v" in rs and " " in term:
        rs.discard("v")
        rs.add("v_phr")
    order = ["v", "v_phr", "n", "adj", "adv"]
    return " ".join(r for r in order if r in rs)


def main():
    did, src, outdir = sys.argv[1], sys.argv[2], sys.argv[3]
    cfg = DICTS[did]
    stem = cfg["stem"]
    mdx_path = os.path.join(src, stem + ".mdx")
    limit = int(os.environ.get("LIMIT", "0"))

    man, entries = load_index(os.path.join(src, stem + ".mdd"), cfg["tabs"])
    print("index entries", len(entries), flush=True)

    # pass 1: article keys, LINK redirects
    articles, links, sizes = [], {}, {}
    roots = collections.Counter()
    for k, v in MDX(mdx_path).items():
        ks = k.decode("utf-8", "replace")
        if ks.startswith("MONOKAKIDO:"):
            continue
        if v.startswith(b"@@@LINK="):
            links.setdefault(ks, v[8:].decode("utf-8", "replace").strip())
            continue
        if b"data-mk-search-query" in v[:300]:
            continue
        if ks in sizes:
            sizes[ks] = max(sizes[ks], len(v))
            continue
        sizes[ks] = len(v)
        articles.append(ks)
        if len(articles) < 3000:
            for r in re.findall(rb"mk-css-([0-9a-f]{12})", v[:3000]):
                roots[r.decode()] += 1
    art_set = set(articles)
    print("articles", len(articles), "links", len(links), "css roots", roots.most_common(3), flush=True)

    # canonical term per article
    key_terms = cfg.get("key_terms", False)  # index keys are natural lookup forms (Oxford titles)
    naming = cfg.get("naming", "auto")
    labels = collections.defaultdict(list)  # article -> anchorless lookup forms
    disp = collections.defaultdict(list)    # article -> anchorless display labels
    subs = collections.defaultdict(list)    # article -> [(form, anchor, label)]
    for tab, folded, akey, anchor, label in entries:
        if akey not in art_set or not label:
            continue
        form = folded if key_terms else label
        if anchor:
            subs[akey].append((form, anchor, label))
        else:
            labels[akey].append(form)
            disp[akey].append(label)
    referenced = set(labels) | set(subs)
    canon = {}
    for a in articles:
        if cfg.get("only_indexed") and a not in referenced:
            continue
        base = SUFFIX.sub("", a)
        if base.startswith("Synonym "):
            base = base[len("Synonym "):]
        cands = labels.get(a, [])
        if naming == "label":
            if disp.get(a):
                canon[a] = disp[a][0].split(" · ")[0]
            continue
        if naming == "title":
            canon[a] = re.sub(r"^\d+\s+", "", base)
            continue
        if key_terms:
            canon[a] = cands[0] if cands else base
            continue
        pick = next((c for c in cands if c == base), None) or next((c for c in cands if c.lower() == base.lower()), None)
        canon[a] = pick or base

    def link_target(key: str):
        if key in canon:
            return canon[key]
        t = links.get(key)
        if t:
            return canon.get(t.split("#")[0])
        return None

    conv = Converter(link_target)
    os.makedirs(outdir, exist_ok=True)
    zpath = os.path.join(outdir, cfg["zip"])
    zf = zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED)
    bank, nbank, nrows = [], 0, 0
    term_rules: dict[str, str] = {}

    def flush(final=False):
        nonlocal bank, nbank
        if bank and (final or len(bank) >= BANK):
            nbank += 1
            zf.writestr(f"term_bank_{nbank}.json", json.dumps(bank, ensure_ascii=False, separators=(",", ":")))
            bank = []

    def emit(term, rules, content, score=0, tags=""):
        nonlocal nrows
        sc = {"type": "structured-content", "content": {"tag": "div", "data": {"class": "mk-root"}, "content": content}}
        bank.append([term, "", tags, rules, score, [sc], nrows + 1, ""])
        nrows += 1
        flush()

    def back(term):
        return {"tag": "div", "data": {"class": "mk-back"}, "content": [
            "→ ", {"tag": "a", "href": f"?query={term}&wildcards=off",
                   "content": {"tag": "span", "data": {"class": "mk-link"}, "content": term}}]}

    n_art = n_sub = 0
    emitted_sub = set()
    done = set()
    for i, (k, v) in enumerate(MDX(mdx_path).items()):
        ks = k.decode("utf-8", "replace")
        if ks not in canon or ks in done or len(v) != sizes.get(ks) or v.startswith(b"@@@LINK="):
            continue
        done.add(ks)
        if limit and n_art >= limit:
            break
        tree = lhtml.fromstring(v.decode("utf-8", "replace"))
        parts = [e for e in tree.xpath('//*[contains(concat(" ", @class, " "), " monokakido ")]')
                 if not any("monokakido" in (a.get("class") or "").split() for a in e.iterancestors())]
        if "monokakido" in (tree.get("class") or "").split():
            parts = [tree]
        root = parts[0] if parts else tree
        term = canon[ks]
        thes = ks.startswith("Synonym ")
        if len(parts) > 1:
            body = []
            for prt in parts:
                kids = conv.children(prt)
                if kids:
                    body.append({"tag": "div", "data": {"class": "mk-part"}, "content": kids})
            root = tree
        else:
            body = conv.children(root)
        if not body:
            continue
        rules = rules_from(root, term)
        emit(term, rules, body, score=-1 if thes else 0, tags="thes" if thes else "")
        term_rules.setdefault(term, rules)
        n_art += 1
        # sections reached through the index (derived words, phrases, idioms)
        for form, anchor, label in subs.get(ks, []):
            if form.lower() == term.lower() and not key_terms:
                continue
            if (form, anchor) in emitted_sub or "|" in form:
                continue
            els = tree.xpath(f'//*[@id="{anchor}"]')
            if not els:
                continue
            emitted_sub.add((form, anchor))
            c = conv.node(els[0])
            if not c:
                continue
            content = c if isinstance(c, list) else [c]
            if key_terms:
                content = [{"tag": "div", "data": {"class": "mk-subhead"}, "content": label}] + content
            content = content + [back(term)]
            emit(form, rules_from(els[0], form) or ("v_phr" if " " in form and "v" in rules.split() else ""),
                 content, score=-1 if thes else 0, tags="thes" if thes else "")
            n_sub += 1
        if n_art % 20000 == 0:
            print("..", n_art, n_sub, flush=True)

    # anchorless alternative labels -> alias rows (inflections, variant spellings)
    n_alias = 0
    seen = set()
    for a, labs in labels.items():
        t = canon.get(a)
        if not t or t not in term_rules:
            continue
        for lab in labs:
            if lab.lower() == t.lower() or (lab, t) in seen or "|" in lab:
                continue
            seen.add((lab, t))
            bank.append([lab, "", "", term_rules[t], 0, [[t, []]], 0, ""])
            n_alias += 1
            flush()
    # MDX redirects (inflected forms, variant spellings) -> canonical term
    for key, tgt in links.items():
        t = canon.get(tgt.split("#")[0])
        if not t or t not in term_rules or "|" in key or key.lower() == t.lower() or (key, t) in seen:
            continue
        if re.search(r"\w \w", key) and key.replace(" ", "") != key and key.replace(" ", "") in links:
            continue  # "abandon ing" style split forms
        seen.add((key, t))
        bank.append([key, "", "", term_rules[t], 0, [[t, []]], 0, ""])
        n_alias += 1
        flush()
    flush(final=True)

    zf.writestr("styles.css", build_css(src, set(r for r, _ in roots.most_common(4)), cfg.get("css", "")))
    index = {
        "title": cfg["title"], "revision": REVISION, "format": 3, "sequenced": True,
        "author": "W1ght (converter); data: Monokakido / moopoint MDX",
        "url": f"https://github.com/{REPO}",
        "description": cfg["description"], "attribution": cfg["attribution"],
        "sourceLanguage": cfg["source"], "targetLanguage": cfg["target"],
        "isUpdatable": True,
        "indexUrl": f"https://raw.githubusercontent.com/{REPO}/main/indexes/{did}.json",
        "downloadUrl": f"https://github.com/{REPO}/releases/latest/download/{cfg['zip']}",
    }
    zf.writestr("index.json", json.dumps(index, ensure_ascii=False, indent=2))
    zf.writestr("tag_bank_1.json", json.dumps([["thes", "dictionary", 0, "Thesaurus 同义词词库", 0]], ensure_ascii=False))
    zf.close()
    (HERE / "indexes").mkdir(exist_ok=True)
    (HERE / "indexes" / f"{did}.json").write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"articles": n_art, "sections": n_sub, "aliases": n_alias, "rows": nrows + n_alias,
                      "banks": nbank}), "->", zpath, os.path.getsize(zpath), flush=True)


# browser defaults for headings; placed before the publisher's rules so those still win
HEADING_CSS = "\n".join(f'[data-sc-class~="{h}"] {{ display: block; font-weight: bold; }}' for h in sorted(HEADINGS)) + "\n"

EXTRA_CSS = """
/* added by the converter */
[data-sc-class~="mk-back"] { margin-top: .4em; font-size: .9em; opacity: .8; }
[data-sc-class~="mk-link"] { text-decoration: none; }
[data-sc-class~="mk-root"] { padding-top: 0; padding-bottom: 0; }
[data-sc-class~="mk-reader-section"] { font-weight: bold; margin: .6em 0 .25em; padding: .15em .5em; border-left: .35em solid currentColor; }
[data-sc-class~="mk-reader-sense-divider"] { display: block; border-top: 1px solid currentColor; padding-top: .4em; margin-top: .5em; }
[data-sc-class~="mk-subhead"] { font-weight: bold; margin-bottom: .3em; padding-bottom: .15em; border-bottom: 1px solid currentColor; }
"""


def build_css(src: str, roots: set[str], extra: str = "") -> str:
    css = open(os.path.join(src, "style.css"), encoding="utf-8").read()
    return HEADING_CSS + css_translate.translate(css, roots) + EXTRA_CSS + extra


if __name__ == "__main__":
    main()
