"""Convert moopoint Monokakido *Japanese* MDX dictionaries to Yomitan.

Usage: python build_ja.py <dictionary-id> <source-dir> <out-dir>

Shares the search-index reader, HTML converter and CSS translation with build.py
(see its docstring for the source format).  Japanese specifics:

* Yomitan wants (expression, reading).  Monokakido's search index lists every lookup
  key of an article: the kana key(s) and the written forms (愛, 新しい …).  Written
  forms become expressions; the reading comes from the row label (`あい【愛】` ->
  あい), falling back to the longest kana key.  Kana-only words are emitted with an
  empty reading.
* Idiom / compound rows that point at an anchor become their own entries (that
  section + a back link), like phrases in the English converter.
* Conjugation rules (v5 / v1 / vs / vk / vz / adj-i) are read from the part-of-speech
  marks so Yomitan can deinflect 歩いた -> 歩く.
* <ruby> is kept; gaiji images are replaced by their alt text.
"""
from __future__ import annotations

import collections
import json
import os
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402
from build import MDX, Converter, build_css, load_index  # noqa: E402

HERE = Path(__file__).resolve().parent
REVISION = build.REVISION
REPO = build.REPO
BANK = build.BANK

build.PASS_TAGS |= {"ruby", "rt", "rp"}
_label_text = build.label_text
build.label_text = lambda h: _label_text(re.sub(r"<rt[^>]*>.*?</rt>|<rp[^>]*>.*?</rp>", "", h, flags=re.S))  # index labels: drop furigana
build.DROP_TAGS.discard("img")  # handled below (gaiji alt text)

J = "Monokakido edition; converted from moopoint MDX"
DICTS = {
    "daijisen": {"stem": "DAIJISEN.J", "tabs": ["Word", "Idiom"], "title": "大辞泉 (物書堂版)", "zip": "daijisen.zip",
                 "description": "小学館『大辞泉』（物書堂版 DAIJISEN.J）转换。保留原版排版；派生语、惯用句单独成条。",
                 "attribution": f"デジタル大辞泉 © Shogakukan; {J}."},
    "daijirin": {"stem": "DAIJIRIN2.J", "tabs": ["Word", "Idiom"], "title": "大辞林 (物書堂版)", "zip": "daijirin.zip",
                 "description": "三省堂『大辞林』（物書堂版 DAIJIRIN2.J）转换。保留原版排版；子见出し、惯用句单独成条。",
                 "attribution": f"大辞林 © Sanseido; {J}."},
    "nds": {"stem": "NDS.J", "tabs": ["Word", "Idiom"], "title": "精選版 日本国語大辞典 (物書堂版)", "zip": "nihon-kokugo-daijiten-seisen.zip",
            "description": "小学館『精選版 日本国語大辞典』（物書堂版 NDS.J）转换。保留原版排版和用例出典。",
            "attribution": f"精選版 日本国語大辞典 © Shogakukan; {J}."},
    "shinmeikai8": {"stem": "SMK8.J", "tabs": ["Word", "Idiom"], "title": "新明解国語辞典 第八版 (物書堂版)", "zip": "shinmeikai-8.zip",
                    "description": "三省堂『新明解国語辞典 第八版』（物書堂版 SMK8.J）转换。保留原版排版；惯用句单独成条。",
                    "attribution": f"新明解国語辞典 第八版 © Sanseido; {J}."},
    "sankoku8": {"stem": "SANKOKU8.J", "tabs": ["Word", "Idiom"], "title": "三省堂国語辞典 第八版 (物書堂版)", "zip": "sanseido-kokugo-8.zip",
                 "description": "『三省堂国語辞典 第八版』（物書堂版 SANKOKU8.J）转换。保留原版排版；惯用句单独成条。",
                 "attribution": f"三省堂国語辞典 第八版 © Sanseido; {J}."},
    "iwanami8": {"stem": "IK8.J", "tabs": ["Word"], "title": "岩波国語辞典 第八版 (物書堂版)", "zip": "iwanami-kokugo-8.zip",
                 "description": "『岩波国語辞典 第八版』（物書堂版 IK8.J）转换。保留原版排版。",
                 "attribution": f"岩波国語辞典 第八版 © Iwanami Shoten; {J}."},
    "shinsen10": {"stem": "SSKO10.J", "tabs": ["Word", "Idiom"], "title": "新選国語辞典 第十版 (物書堂版)", "zip": "shinsen-kokugo-10.zip",
                  "description": "小学館『新選国語辞典 第十版』（物書堂版 SSKO10.J）转换。保留原版排版；派生语、惯用句单独成条。",
                  "attribution": f"新選国語辞典 第十版 © Shogakukan; {J}."},
    "gendai-shin7": {"stem": "GSKOK7.J", "tabs": ["Word", "Idiom"], "title": "三省堂 現代新国語辞典 第七版 (物書堂版)", "zip": "gendai-shin-kokugo-7.zip",
                     "description": "『三省堂 現代新国語辞典 第七版』（物書堂版 GSKOK7.J）转换。保留原版排版；惯用句单独成条。",
                     "attribution": f"三省堂 現代新国語辞典 第七版 © Sanseido; {J}."},
    "kenkyusha-collocation": {"stem": "KJCL.J", "tabs": ["Word"], "title": "研究社 日本語コロケーション辞典 (物書堂版)", "zip": "kenkyusha-ja-collocation.zip",
                              "description": "『研究社 日本語コロケーション辞典』（物書堂版 KJCL.J）转换。",
                              "attribution": f"研究社 日本語コロケーション辞典 © Kenkyusha; {J}."},
    "kenkyusha-kougo": {"stem": "KJKG.J", "tabs": ["Word"], "title": "研究社 日本語口語表現辞典 (物書堂版)", "zip": "kenkyusha-ja-kougo.zip",
                        "description": "『研究社 日本語口語表現辞典』（物書堂版 KJKG.J）转换。口语惯用表达的意思、用法和例句。",
                        "attribution": f"研究社 日本語口語表現辞典 © Kenkyusha; {J}."},
    "ruigo": {"stem": "RUIGO.J", "tabs": ["Word"], "title": "角川類語新辞典 (物書堂版)", "zip": "kadokawa-ruigo.zip",
              "description": "『角川類語新辞典』（物書堂版 RUIGO.J）转换。按意义分类的类语辞典。",
              "attribution": f"角川類語新辞典 © KADOKAWA; {J}."},
    "obunsha-kogo11": {"stem": "OKG11.J", "tabs": ["Word"], "title": "旺文社古語辞典 第十一版 (物書堂版)", "zip": "obunsha-kogo-11.zip",
                       "description": "『旺文社古語辞典 第十一版』（物書堂版 OKG11.J）转换。",
                       "attribution": f"旺文社古語辞典 © Obunsha; {J}."},
    "shogakukan-jc": {"stem": "CJ3.JCN", "tabs": ["JC"], "title": "小学館 日中辞典 第3版 (物書堂版)", "zip": "shogakukan-ja-zh.zip",
                      "target": "zh",
                      "description": "小学館『日中辞典 第3版』（物書堂版 CJ3.JCN）转换。日语词条、中文释义与例句。",
                      "attribution": f"日中辞典 第3版 © Shogakukan; {J}."},
    "crown-jc": {"stem": "CrownCn.JCN", "tabs": ["JC"], "title": "クラウン日中辞典 (物書堂版)", "zip": "crown-ja-zh.zip",
                 "target": "zh",
                 "description": "三省堂『クラウン日中辞典』（物書堂版 CrownCn.JCN）转换。日语词条、中文释义与例句。",
                 "attribution": f"クラウン日中辞典 © Sanseido; {J}."},
    "jgdb": {"stem": "JGDB.J", "tabs": ["Word"], "title": "日本語文法辞典（基本編）(物書堂版)", "zip": "dictionary-of-basic-japanese-grammar.zip",
             "target": "en", "grammar": True,
             "description": "The Japan Times『日本語文法辞典（基本編）』A Dictionary of Basic Japanese Grammar（物書堂版 JGDB.J）转换。",
             "attribution": f"A Dictionary of Basic Japanese Grammar © The Japan Times; {J}."},
    "jgda": {"stem": "JGDA.J", "tabs": ["Word"], "title": "日本語文法辞典（上級編）(物書堂版)", "zip": "dictionary-of-advanced-japanese-grammar.zip",
             "target": "en", "grammar": True,
             "description": "The Japan Times『日本語文法辞典（上級編）』A Dictionary of Advanced Japanese Grammar（物書堂版 JGDA.J）转换。",
             "attribution": f"A Dictionary of Advanced Japanese Grammar © The Japan Times; {J}."},
    "jgp": {"stem": "JGP.J", "tabs": ["Word"], "title": "日本語文型辞典（英語版）(物書堂版)", "zip": "japanese-sentence-patterns.zip",
            "target": "en", "grammar": True,
            "description": "くろしお出版『日本語文型辞典（英語版）』（物書堂版 JGP.J）转换。",
            "attribution": f"日本語文型辞典 © Kurosio Publishers; {J}."},
}

KANA = re.compile(r"^[ぁ-ゟ゠-ヿー]+$")
HAS_KANJI = re.compile(r"[㐀-鿿豈-﫿々〆ヶ]")
OPEN = "【〖〔〈（(〘［["
STRIP_HEAD = re.compile(r"[‐\-‑–—・･‧▽▼×△▲＝=\s\d０-９①-⑳㊀-㊉ⅠⅡⅢⅣⅤ\[\]［］〘〙《》'’\"“”*＊†‡]")
STRIP_FORM = re.compile(r"[▽▼×△▲◇◆〈〉《》‐\-・･*＊†‡\s]")
EDGE = re.compile(r"^[〜～―…\-‐]+|[〜～―…\-‐]+$")


def no_rt(h: str) -> str:
    return re.sub(r"<rt[^>]*>.*?</rt>|<rp[^>]*>.*?</rp>", "", h, flags=re.S)


def to_kata(s: str) -> str:
    return "".join(chr(ord(c) + 0x60) if "\u3041" <= c <= "\u3096" else c for c in s)


def genuine_form(f: str, label: str) -> bool:
    """Index keys are folded: katakana -> hiragana, full-width -> ASCII (わんせぐめんと放送, 100円こんびに).
    Keep variant spellings missing from the label (相撃ち) but drop such folded artefacts."""
    if re.search(r"[A-Za-z0-9]", f):
        return False
    return not any(to_kata(run) in label for run in re.findall(r"[\u3041-\u3096]{2,}", f))


def split_label(label: str):
    """'あい【愛・哀】' -> ('あい', ['愛', '哀']);  'ボートネック〖boat neck〗' -> ('ボートネック', [])."""
    label = build.label_text(no_rt(label)) if "<" in label else label
    i = min([label.find(c) for c in OPEN if c in label] or [len(label)])
    head = STRIP_HEAD.sub("", label[:i])
    if not HAS_KANJI.search(head):
        m0 = re.match(r"[\u3041-\u309f\u30a0-\u30ffー]+", head)
        head = m0.group(0) if m0 else head
    forms = []
    m = re.search(r"【([^】]*)】", label)
    if m:
        for f in re.split(r"[・･、,／/]", m.group(1)):
            f = STRIP_FORM.sub("", f)
            for g in (re.sub(r"[（(][^）)]*[）)]", "", f), re.sub(r"[（）()]", "", f)):
                if g and HAS_KANJI.search(g) and g not in forms:
                    forms.append(g)
    return head, forms


POS_RX = [
    (re.compile(r"サ変|スル|[自他]サ(?![行])|サ[自他]"), "vs"),
    (re.compile(r"ザ変|[自他]ザ"), "vz"),
    (re.compile(r"カ変|[自他]カ(?!下|上|四|五)"), "vk"),
    (re.compile(r"[カガサタナバマラワア]行?五段|五段|[自他]五|[カガサタナバマラワア]五|動五"), "v5"),
    (re.compile(r"[上下]一"), "v1"),
    (re.compile(r"形容詞|形(?!動|容動)"), "adj-i"),
]


EN_POS = [(re.compile(r"Gr\.\s*1"), "v5"), (re.compile(r"Gr\.\s*2"), "v1"),
          (re.compile(r"adj\.\s*\(i\)|i-adj"), "adj-i"), (re.compile(r"irr\.?.*suru|suru"), "vs")]


def rules_ja(el, extra: str = "") -> str:
    texts = [extra] if extra else []
    for p in el.xpath('.//*[contains(@data-monokakido-tag, "品詞") or @data-monokakido-tag="pos" '
                      'or contains(@data-monokakido-tag, "inshi") or contains(@data-monokakido-tag, "活用")]')[:6]:
        texts.append(build.ws(p.text_content()))
    found = []
    for t in texts:
        for rx, r in EN_POS:
            if rx.search(t) and r not in found:
                found.append(r)
    for t in texts:
        for rx, r in POS_RX:
            if rx.search(t) and r not in found:
                found.append(r)
    if "v5" in found and "v1" in found:
        found.remove("v1")
    return " ".join(found)


JP_TOKEN = re.compile(r"[\u3041-\u309f\u30a0-\u30ff\u3400-\u9fff々〜～（）()]")


def grammar_terms(label: str, keys: list[str]) -> list[str]:
    """'〜 yō ni iu 〜ように言う' -> ['ように言う'];  'mono (da) もの（だ）' -> ['ものだ', 'もの']."""
    text = re.sub(r"[¹²³⁴⁵⁶⁷⁸⁹⁰₀-₉\d]", "", build.label_text(no_rt(label)))
    jp = "".join(t for t in text.split() if JP_TOKEN.search(t) and not re.search(r"[A-Za-z]", t))
    jp = re.sub(r"[〜～【】]", "", jp)
    jp = re.split(r"\.{2,}|…", jp)[0]
    out = []
    if jp:
        full = re.sub(r"[（）()]", "", jp)
        short = re.sub(r"[（(][^）)]*[）)]", "", jp)
        out += [full, short]
    out += [k for k in keys if (KANA.match(k) or HAS_KANJI.search(k)) and k in text]
    return [t for t in dict.fromkeys(out) if t][:4]


I_ROW = set("いきぎしじちぢにひびぴみりゐ")
E_ROW = set("えけげせぜてでねへべぺめれゑ")


def guess_rules(term: str) -> str:
    """Conjugation of idioms / compounds that carry no part-of-speech mark (腹が立つ, 気が置けない)."""
    if not term or not re.search(r"[\u3041-\u309f]$", term):
        return ""
    if term.endswith(("する", "ずる")):
        return "vs" if term.endswith("する") else "vz"
    if term.endswith("くる") and len(term) > 2 and term[-3] in "てで":
        return "vk"
    if term.endswith("い") and len(term) > 1 and not term.endswith(("みたい",)):
        return "adj-i"
    if term.endswith("る"):
        return "v1 v5" if len(term) > 1 and term[-2] in I_ROW | E_ROW else "v5"
    if term[-1] in "うくぐすつぬぶむ":
        return "v5"
    return ""


class JaConverter(Converter):
    def node(self, el):
        if el.tag == "img":
            alt = (el.get("alt") or "").strip()
            return alt if alt and len(alt) <= 4 else None
        return super().node(el)


KANJI_RUN = re.compile(r"[㐀-鿿豈-﫿々〆ヶ]+")


def hira(t: str) -> str:
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in t)


def pick_reading(term: str, keys: set[str], known: dict[str, set[str]], body: str = "") -> str:
    """The index lists every variant of an idiom (失敗は成功のもと: …のもと / …のはは) plus fragments of it.
    Take the one that fits the written form: its kana must line up, then the entry's own ruby decides
    (情緒じょうちょ・じょうしょ: the main reading comes first, right after the kanji), then readings known
    from the book's headwords. Remaining ties are broken alphabetically, so rebuilding gives the same file."""
    if not keys:
        return ""
    parts = re.split(f"({KANJI_RUN.pattern})", re.sub(r"[（(［\[][^）)］\]]*[）)］\]]", "", term))
    runs, following = parts[1::2], [hira(t)[:1] for t in parts[2::2]]
    rx = "".join("(.+)" if n % 2 else "".join(re.escape(c) for c in hira(t) if KANA.match(c))
                 for n, t in enumerate(parts))
    raw = re.sub(r"[（(\s‐‑]", "", body)  # ruby is spaced in the source: じょう ちょ
    low = hira(raw)

    def ruby_at(run: str, g: str, okurigana: str) -> int | None:
        """Where the text gives `g` as the reading of `run`; the ruby may cover only its tail (虚実皮膜 / 皮膜ひまく)."""
        found = []
        for a in range(len(run)):
            for b in range(len(g) if a else 1):
                piece = run[a:] + g[b:]
                at = low.find(piece)
                while at >= 0:
                    end = at + len(piece)
                    if end >= len(raw) or not "ぁ" <= raw[end] <= "ん" or raw[end] == okurigana:
                        found.append(at)
                        break
                    at = low.find(piece, at + 1)
        return min(found, default=None)

    def rank(k: str):
        m = re.fullmatch(rx, k)
        groups = m.groups() if m else ()
        at = [p for p in map(ruby_at, runs, groups, following) if p is not None] if raw else []
        hits = sum(g in known.get(run, ()) for run, g in zip(runs, groups))
        return (not m, -len(at), -hits, sum(at), -len(k), k)

    return min(keys, key=rank)


def main():
    did, src, outdir = sys.argv[1], sys.argv[2], sys.argv[3]
    cfg = DICTS[did]
    stem = cfg["stem"]
    mdx_path = os.path.join(src, stem + ".mdx")
    limit = int(os.environ.get("LIMIT", "0"))

    man, entries = load_index(os.path.join(src, stem + ".mdd"), cfg["tabs"])
    print("index entries", len(entries), flush=True)

    articles, sizes, links = [], {}, {}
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
            for r in re.findall(rb"mk-css-([0-9a-f]{12})", v[:4000]):
                roots[r.decode()] += 1
    art_set = set(articles)
    print("articles", len(articles), "links", len(links), "css roots", roots.most_common(3), flush=True)

    # per article: written forms + kana keys (anchorless), label; per anchor: label + kana keys
    forms = collections.defaultdict(list)
    kana = collections.defaultdict(set)
    alabel = {}
    sub_label = {}
    sub_kana = collections.defaultdict(set)
    for tab, folded, akey, anchor, label in entries:
        if akey not in art_set or not label:
            continue
        if anchor:
            sub_label.setdefault((akey, anchor), label)
            if KANA.match(folded):
                sub_kana[(akey, anchor)].add(folded)
            continue
        alabel.setdefault(akey, label)
        if KANA.match(folded):
            kana[akey].add(folded)
        elif HAS_KANJI.search(folded) and folded not in forms[akey]:
            forms[akey].append(folded)

    known = collections.defaultdict(set)  # written form -> readings, from the book's own headwords
    for a, fs in forms.items():
        for f in fs:
            known[f] |= kana.get(a, set())

    def heads_for(akey, label, kana_keys, idx_forms):
        if "【" not in label:
            # katakana loanwords, alphanumerics, 類語 / 日中 labels: the label itself is the written form
            t = re.sub(r"[〔〖（(〘［\[][^〕〗）)〙］\]]*[〕〗）)〙］\]]", "", label)
            t = EDGE.sub("", re.sub(r"\s+", " ", t).strip().strip(",、 "))
            if not t:
                return []
            if KANA.match(t.replace("・", "").replace("‐", "")):
                t = t.replace("・", "").replace("‐", "")
                # kana-preferred headwords (三国: かける) still list their kanji spellings in the index
                ks = [f for f in idx_forms if genuine_form(f, label)][:4]
                return [(f, t) for f in ks] + [(t, "")] if ks else [(t, "")]
            rd = pick_reading(t, kana_keys, known) if (kana_keys and HAS_KANJI.search(t)) else ""
            return [(t, rd)]
        head, lforms = split_label(label)
        reading = head if head and KANA.match(head) else (pick_reading(head or label, kana_keys, known) if kana_keys else "")
        plain = STRIP_FORM.sub("", label)
        idx_forms = [f for f in idx_forms if f in plain or genuine_form(f, label)]
        exprs = list(dict.fromkeys(lforms + idx_forms))
        if not exprs and head and HAS_KANJI.search(head):
            exprs = [head]  # labels that are the written form themselves (類語, 日中)
        if not exprs:
            t = head or reading
            return [(t, "")] if t else []
        return [(e, reading if reading != e else "") for e in exprs[:4]]

    subs_arts = {a for a, _ in sub_label}
    canon = {}
    if cfg.get("grammar"):
        sub_label.clear()  # anchored rows are English keywords pointing into articles
    for a in articles:
        if a not in alabel and a not in subs_arts:
            continue  # front matter / appendix pages not reachable from the search index
        lab = alabel.get(a) or build.SUFFIX.sub("", a)
        if cfg.get("grammar"):
            hs = [(t, "") for t in grammar_terms(lab, forms.get(a, []) + sorted(kana.get(a, set())))]
        else:
            hs = heads_for(a, lab, kana.get(a, set()), forms.get(a, []))
        if hs and hs[0][0]:
            canon[a] = hs

    def link_target(key: str):
        if key in canon:
            return canon[key][0][0]
        t = links.get(key)
        if t:
            t = t.split("#")[0]
            if t in canon:
                return canon[t][0][0]
        return None

    conv = JaConverter(link_target)
    os.makedirs(outdir, exist_ok=True)
    zpath = os.path.join(outdir, cfg["zip"])
    zf = zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED)
    bank, nbank, nrows = [], 0, 0
    pos_seen = collections.Counter()

    def flush(final=False):
        nonlocal bank, nbank
        if bank and (final or len(bank) >= BANK):
            nbank += 1
            zf.writestr(f"term_bank_{nbank}.json", json.dumps(bank, ensure_ascii=False, separators=(",", ":")))
            bank = []

    def emit(term, reading, rules, content):
        nonlocal nrows
        sc = {"type": "structured-content", "content": {"tag": "div", "data": {"class": "mk-root"}, "content": content}}
        nrows += 1
        bank.append([term, reading, "", rules, 0, [sc], nrows, ""])
        flush()

    def back(term):
        return {"tag": "div", "data": {"class": "mk-back"}, "content": [
            "→ ", {"tag": "a", "href": f"?query={term}&wildcards=off",
                   "content": {"tag": "span", "data": {"class": "mk-link"}, "content": term}}]}

    subs_by_art = collections.defaultdict(list)
    for (akey, anchor), lab in sub_label.items():
        subs_by_art[akey].append((anchor, lab))

    n_art = n_sub = 0
    done, emitted = set(), set()
    for k, v in MDX(mdx_path).items():
        ks = k.decode("utf-8", "replace")
        if ks not in canon or ks in done or len(v) != sizes.get(ks) or v.startswith(b"@@@LINK="):
            continue
        done.add(ks)
        if limit and n_art >= limit:
            break
        tree = build.lhtml.fromstring(v.decode("utf-8", "replace"))
        parts = [e for e in tree.xpath('//*[contains(concat(" ", @class, " "), " monokakido ")]')
                 if not any("monokakido" in (a.get("class") or "").split() for a in e.iterancestors())]
        if "monokakido" in (tree.get("class") or "").split():
            parts = [tree]
        if len(parts) > 1:
            body = [{"tag": "div", "data": {"class": "mk-part"}, "content": kids}
                    for kids in (conv.children(p) for p in parts) if kids]
            root = tree
        else:
            root = parts[0] if parts else tree
            body = conv.children(root)
        if not body:
            continue
        label = alabel.get(ks, "")
        tail = label.split("】")[-1] if "】" in label else ""
        rules = rules_ja(root, tail)
        for t in re.findall(r"[^\s]+", " ".join(build.ws(p.text_content()) for p in root.xpath(
                './/*[contains(@data-monokakido-tag, "品詞")]')[:2])):
            pos_seen[t[:8]] += 1
        heads = canon[ks]
        for term, reading in heads:
            if (term, reading, ks) in emitted:
                continue
            emitted.add((term, reading, ks))
            emit(term, reading, rules, body)
        n_art += 1
        first = heads[0][0]
        for anchor, lab in subs_by_art.get(ks, []):
            els = tree.xpath(f'//*[@id="{anchor}"]')
            if not els:
                continue
            head, lforms = split_label(lab)
            if lforms:
                terms = lforms[:2]
                rd = head if KANA.match(head or "x") else ""
            else:
                t = EDGE.sub("", re.sub(r"\s+", "", build.label_text(no_rt(lab)).split("〖")[0].split("〈")[0].split("〔")[0]))
                if not t or len(t) > 40:
                    continue
                terms = [t]
                ks_ = sub_kana.get((ks, anchor), set())
                rd = pick_reading(t, ks_, known, els[0].text_content()) if (ks_ and HAS_KANJI.search(t)) else ""
            c = conv.node(els[0])
            if not c:
                continue
            content = (c if isinstance(c, list) else [c]) + [back(first)]
            for t in terms:
                if (t, anchor) in emitted or t == first:
                    continue
                emitted.add((t, anchor))
                emit(t, rd if rd != t else "", rules_ja(els[0]) or guess_rules(t), content)
                n_sub += 1
        if n_art % 20000 == 0:
            print("..", n_art, n_sub, flush=True)
    flush(final=True)

    zf.writestr("styles.css", build_css(src, set(r for r, _ in roots.most_common(4)), JA_CSS + cfg.get("css", "")))
    index = {
        "title": cfg["title"], "revision": REVISION, "format": 3, "sequenced": True,
        "author": "W1ght (converter); data: Monokakido / moopoint MDX",
        "url": f"https://github.com/{REPO}",
        "description": cfg["description"], "attribution": cfg["attribution"],
        "sourceLanguage": "ja", "targetLanguage": cfg.get("target", "ja"),
        "isUpdatable": True,
        "indexUrl": f"https://raw.githubusercontent.com/{REPO}/main/indexes/{did}.json",
        "downloadUrl": f"https://github.com/{REPO}/releases/latest/download/{cfg['zip']}",
    }
    zf.writestr("index.json", json.dumps(index, ensure_ascii=False, indent=2))
    zf.close()
    (HERE / "indexes").mkdir(exist_ok=True)
    (HERE / "indexes" / f"{did}.json").write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("pos marks", pos_seen.most_common(40), flush=True)
    print(json.dumps({"articles": n_art, "sections": n_sub, "rows": nrows, "banks": nbank}), "->", zpath,
          os.path.getsize(zpath), flush=True)


JA_CSS = """
[data-sc-class~="mk-root"] { writing-mode: horizontal-tb; }
"""

if __name__ == "__main__":
    main()
