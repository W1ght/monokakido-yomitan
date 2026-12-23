"""Translate a moopoint Monokakido style.css into a Yomitan dictionary stylesheet.

The generated style.css embeds the publisher's original rules, scoped under
`.mk-css-<id>` with class names hex-encoded (`.mk-646566` = `.def`), plus a second
copy for dark mode inside `@media (prefers-color-scheme: dark)` and a large amount of
engine machinery (`:where(...)`, `@property`, `--mk-native-*`).  We keep only the light
original rules, rewrite selectors to the `data-sc-class` attributes our converter emits,
and make colours theme-aware:

* text / border colours are mixed with Yomitan's `--text-color`, so they darken on a
  light theme and lighten on a dark one (static colour kept as the first declaration
  for engines without `color-mix()`);
* light background tints are turned into the translucent colour that composites to the
  exact original over white, so on a dark theme they stay a faint tint instead of a
  bright block;
* black text is dropped (inherits the theme's text colour).
"""
from __future__ import annotations

import re

KEEP_PROPS = {
    "display", "color", "background-color", "background",
    "font-weight", "font-style", "font-size", "font-variant", "font-variant-caps",
    "text-decoration", "text-decoration-line", "text-decoration-style", "text-decoration-color",
    "text-transform", "text-indent", "text-align", "vertical-align", "white-space",
    "margin", "margin-top", "margin-bottom", "margin-left", "margin-right",
    "padding", "padding-top", "padding-bottom", "padding-left", "padding-right",
    "border", "border-top", "border-bottom", "border-left", "border-right",
    "border-width", "border-style", "border-color", "border-radius",
    "border-top-width", "border-bottom-width", "border-left-width", "border-right-width",
    "border-top-style", "border-bottom-style", "border-left-style", "border-right-style",
    "border-top-color", "border-bottom-color", "border-left-color", "border-right-color",
    "content", "list-style", "list-style-type", "letter-spacing", "word-break",
}
MAPPED_ELEMENTS = {"i", "b", "em", "strong", "u", "s", "small", "var", "sup", "sub", "section",
                   "h1", "h2", "h3", "h4", "h5", "h6"}
NAMED = {
    "black": (0, 0, 0), "white": (255, 255, 255), "red": (255, 0, 0), "blue": (0, 0, 255),
    "green": (0, 128, 0), "gray": (128, 128, 128), "grey": (128, 128, 128),
    "navy": (0, 0, 128), "maroon": (128, 0, 0), "purple": (128, 0, 128), "teal": (0, 128, 128),
    "orange": (255, 165, 0), "brown": (165, 42, 42), "darkred": (139, 0, 0),
    "darkblue": (0, 0, 139), "darkgreen": (0, 100, 0), "silver": (192, 192, 192),
}
COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)|\b(?:" + "|".join(NAMED) + r")\b", re.I)


def parse_color(tok: str):
    t = tok.strip().lower()
    if t in NAMED:
        return NAMED[t] + (1.0,)
    if t.startswith("#"):
        h = t[1:]
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) not in (6, 8):
            return None
        a = int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a
    m = re.match(r"rgba?\(([^)]*)\)", t)
    if m:
        p = [x.strip() for x in re.split(r"[,\s/]+", m.group(1)) if x.strip()]
        try:
            r, g, b = (float(x.rstrip("%")) * (2.55 if x.endswith("%") else 1) for x in p[:3])
            a = float(p[3].rstrip("%")) / (100 if p[3].endswith("%") else 1) if len(p) > 3 else 1.0
            return int(r), int(g), int(b), a
        except ValueError:
            return None
    return None


def lum(c) -> float:
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2])


def hexc(c) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in c[:3])


def tint_over_white(c) -> str:
    """Translucent colour that composites to `c` over white."""
    a = max(255 - v for v in c[:3]) / 255
    if a <= 0.004:
        return "transparent"
    s = [255 - (255 - v) / a for v in c[:3]]
    return "rgba(%d, %d, %d, %.3f)" % (*(round(v) for v in s), a * c[3])


def adapt(prop: str, value: str) -> list[str]:
    """Return one or more declarations for prop/value with theme-aware colours."""
    toks = COLOR_RE.findall(value)
    if not toks:
        return [f"{prop}: {value}"]
    if prop in ("background-color", "background"):
        c = parse_color(toks[0])
        if c is None or (prop == "background" and len(value.split()) > 1 and not value.strip().startswith(toks[0])):
            return []
        if c[3] < 1 or lum(c) < 0.45:
            return [f"background-color: {hexc(c) if c[3] == 1 else toks[0]}"]
        return [f"background-color: {tint_over_white(c)}"]
    # text / border / decoration colours
    static, mixed, drop_all = value, value, True
    for t in toks:
        c = parse_color(t)
        if c is None:
            continue
        L = lum(c)
        if L < 0.02:  # black-ish: follow the theme
            rep = "currentColor" if prop != "color" else None
            if rep is None:
                continue
            static = static.replace(t, rep)
            mixed = mixed.replace(t, rep)
            drop_all = False
        elif L > 0.85:  # white-ish: only meaningful on a coloured background, keep
            drop_all = False
        else:
            drop_all = False
            mixed = mixed.replace(t, f"color-mix(in srgb, {hexc(c)} 60%, var(--text-color, #000))")
    if prop == "color" and drop_all:
        return []
    out = [f"{prop}: {static}"]
    if mixed != static:
        out.append(f"{prop}: {mixed}")
    return out


def _blocks(css: str, i: int = 0, end: int | None = None):
    """Yield (prelude, body_text) for top-level blocks in css[i:end]."""
    end = len(css) if end is None else end
    while i < end:
        j = css.find("{", i)
        if j < 0 or j >= end:
            return
        prelude = css[i:j].strip()
        depth, k = 1, j + 1
        while k < end and depth:
            ch = css[k]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
            k += 1
        yield prelude, css[j + 1:k - 1]
        i = k


def _decode_class(m: re.Match) -> str:
    h = m.group(1)
    try:
        name = bytes.fromhex(h).decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        return None
    return f'[data-sc-class~="{name}"]'


def convert_selector(sel: str, roots: set[str]) -> str | None:
    sel = sel.strip().replace(":where(:not(.mk-ordered-styles))", "")  # newer style.css: light rules carry this guard
    if not any(f"mk-css-{r}" in sel for r in roots):
        return None
    if ":where(" in sel or "mk-native" in sel or "#" in sel or "mk-cascade" in sel:
        return None
    for r in roots:
        sel = sel.replace(f".monokakido.mk-css-{r}", '[data-sc-class~="mk-root"]')
        sel = sel.replace(f".mk-css-{r}", "")
    sel = sel.replace("a:not((.audio))", "a").replace(":not((.audio))", "")
    if "audio" in sel:
        return None
    bad = False

    def cls(m):
        nonlocal bad
        h = m.group(1)
        if re.fullmatch(r"[0-9a-f]+", h) and len(h) % 2 == 0:
            r = _decode_class(m)
            if r is None:
                bad = True
                return ""
            return r
        return f'[data-sc-class~="{h}"]'

    sel = re.sub(r"\.mk-([0-9a-f]+)\b", cls, sel)
    sel = re.sub(r"\.([A-Za-z_\u0080-￿][\w\-\u0080-￿]*)", lambda m: f'[data-sc-class~="{m.group(1)}"]', sel)
    # element names: span/div/section are interchangeable after conversion
    sel = re.sub(r"(?<![\w\-\[\"=])\b(span|div|p)\b(?=[\[:.\s>+~]|$)", "", sel)
    sel = re.sub(r"(?<![\w\-\[\"=~])\b(" + "|".join(MAPPED_ELEMENTS) + r")\b(?=[\[:.\s>+~]|$)",
                 lambda m: f'[data-sc-class~="{m.group(1)}"]', sel)
    # any remaining bare element names other than a / table parts / lists -> unsupported
    rest = re.sub(r'\[[^\]]*\]|::?[\w\-]+(\([^)]*\))?|[>+~,\s*]', " ", sel)
    for w in rest.split():
        if w not in {"a", "table", "tr", "td", "th", "tbody", "thead", "ul", "ol", "li", "br", "img"}:
            bad = True
    sel = re.sub(r"\s+", " ", sel).strip()
    if bad or not sel or sel.startswith((">", "+", "~")):
        return None
    return sel


def translate(css: str, roots: set[str]) -> str:
    rules: list[tuple[str, list[str]]] = []

    def visit(text: str, dark: bool):
        for prelude, body in _blocks(text):
            if prelude.startswith("@media"):
                visit(body, dark or "dark" in prelude)
                continue
            if prelude.startswith("@"):
                continue  # @supports (engine), @property, @font-face, @keyframes
            if dark:
                continue
            sels = [s for s in (convert_selector(x, roots) for x in prelude.split(",")) if s]
            if not sels:
                continue
            decls = []
            for d in re.sub(r"/\*.*?\*/", "", body, flags=re.S).split(";"):
                if ":" not in d:
                    continue
                p, v = d.split(":", 1)
                p, v = p.strip().lower(), v.strip()
                if p not in KEEP_PROPS or "var(--mk" in v or "!important" in v and "--" in v:
                    continue
                if p == "font-size" and v.endswith("px"):
                    continue
                if p == "display" and v not in {"block", "inline", "inline-block", "none", "list-item"}:
                    continue
                decls.extend(adapt(p, v))
            ti = next((d.split(":", 1)[1].strip() for d in decls if d.startswith("text-indent:")), "")
            if ti.startswith("-") and not any(d.startswith(("padding-left", "padding:", "margin-left", "margin:")) for d in decls):
                decls.append(f"padding-left: {ti[1:]}")  # hanging indent relied on the app's page inset
            if decls:
                rules.append((", ".join(dict.fromkeys(sels)), decls))

    visit(css, False)
    out = []
    for sel, decls in rules:
        out.append(sel + " {\n" + "".join(f"  {d};\n" for d in decls) + "}")
    return "\n".join(out) + "\n"
