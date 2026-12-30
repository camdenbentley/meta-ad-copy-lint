"""Core checks for Meta (Facebook/Instagram) ad copy."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from . import phrases as P

SEVERITY_ORDER = {"error": 0, "warning": 1, "info": 2}
SEVERITY_WEIGHT = {"error": 25, "warning": 8, "info": 3}

FIELDS = ("primary_text", "headline", "description")

# Recommended visible lengths (characters) per placement. Meta treats these as
# recommendations; longer text is accepted but may be truncated ("See more").
PLACEMENTS = {
    "default": {"primary_text": 125, "headline": 40, "description": 25},
    "feed": {"primary_text": 125, "headline": 27, "description": 30},
    "carousel": {"primary_text": 80, "headline": 20, "description": 18},
    "reels": {"primary_text": 40, "headline": 55, "description": 25},
    "stories": {"primary_text": 125, "headline": 40, "description": 25},
}

# rule code -> (default severity, short description)
RULES = {
    "empty-ad": ("error", "all three text fields are empty"),
    "placeholder": ("error", "unfilled template placeholder or leftover AI chat text"),
    "personal-attribute": ("error", "asserts or implies a personal attribute of the reader"),
    "personal-attribute-soft": ("warning", "second-person wording that may imply a condition"),
    "health-claim": ("warning", "health claim that may need substantiation or is prohibited"),
    "weight-loss-claim": ("warning", "weight-loss outcome, timeframe or appearance-attack wording"),
    "before-after": ("warning", "before/after or timeframe result framing"),
    "profanity": ("error", "profanity"),
    "sensational": ("warning", "sensational or clickbait language"),
    "engagement-bait": ("warning", "asks for clicks, likes, shares, tags or comments"),
    "all-caps": ("warning", "words in ALL CAPS"),
    "excess-punctuation": ("warning", "repeated punctuation such as '!!' or '???'"),
    "excess-emoji": ("info", "many emoji in one field"),
    "primary-too-long": ("warning", "primary text longer than the placement's visible length"),
    "headline-too-long": ("warning", "headline longer than the placement's visible length"),
    "description-too-long": ("info", "description longer than the placement's visible length"),
    "hook-after-cutoff": ("info", "offer or key message may sit behind the 'See more' cut-off"),
    "missing-primary-text": ("info", "no primary text"),
    "missing-headline": ("info", "no headline"),
    "url-in-primary-text": ("info", "URL in primary text uses up visible characters"),
    "urgency": ("info", "urgency or scarcity wording"),
    "hype-stack": ("info", "several hype adjectives piled together"),
    "duplicate-ad": ("warning", "same copy as another ad in the batch"),
    "duplicate-variant": ("info", "additional text option repeats another option for the same field"),
    "unused-variant": ("warning", "additional text options are present but dynamic creative is disabled"),
    "custom-banned": ("warning", "phrase from your own banned list (--ban)"),
    "special-characters": ("info", "unusual symbols or invisible characters"),
}


@dataclass
class Variant:
    label: str
    field: str
    text: str


@dataclass
class Ad:
    id: str
    primary_text: str = ""
    headline: str = ""
    description: str = ""
    line: int | None = None
    source: str = ""
    variants: list = field(default_factory=list)
    dynamic_creative: str = ""

    def fields(self):
        for name in FIELDS:
            yield name, getattr(self, name) or ""


@dataclass
class Finding:
    rule: str
    severity: str
    field: str
    message: str
    excerpt: str = ""
    suggestion: str = ""

    variant: str = ""

    def to_dict(self) -> dict:
        d = {
            "rule": self.rule,
            "severity": self.severity,
            "field": self.field,
            "message": self.message,
            "excerpt": self.excerpt,
            "suggestion": self.suggestion,
        }
        if self.variant:
            d["variant"] = self.variant
        return d


@dataclass
class Result:
    ad: Ad
    findings: list = field(default_factory=list)
    score: int = 100
    lengths: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = self._dict()
        if self.ad.variants:
            d["variants"] = [
                {"label": v.label, "field": v.field, "text": v.text, "length": len(v.text)}
                for v in self.ad.variants
            ]
        return d

    def _dict(self) -> dict:
        return {
            "id": self.ad.id,
            "source": self.ad.source,
            "line": self.ad.line,
            "score": self.score,
            "lengths": self.lengths,
            "primary_text": self.ad.primary_text,
            "headline": self.ad.headline,
            "description": self.ad.description,
            "findings": [f.to_dict() for f in self.findings],
        }


@dataclass
class Options:
    placement: str = "default"
    limits: dict = field(default_factory=dict)  # overrides per field
    ignore: set = field(default_factory=set)
    allow: list = field(default_factory=list)  # phrases never flagged
    extra_banned: list = field(default_factory=list)  # brand/category phrases to flag
    emoji_threshold: int = 4
    caps_threshold: int = 2
    hype_threshold: int = 3
    severity_overrides: dict = field(default_factory=dict)

    def limit(self, name: str) -> int:
        if name in self.limits:
            return self.limits[name]
        return PLACEMENTS.get(self.placement, PLACEMENTS["default"])[name]

    def severity(self, rule: str) -> str:
        return self.severity_overrides.get(rule, RULES[rule][0])


def _compile(patterns):
    out = []
    for item in patterns:
        out.append((re.compile(item[0], re.IGNORECASE),) + tuple(item[1:]))
    return out


_PA = _compile(P.PERSONAL_ATTRIBUTE_PATTERNS)
_PA_SOFT = _compile(P.PERSONAL_ATTRIBUTE_SOFT_PATTERNS)
_HEALTH = _compile(P.HEALTH_CLAIM_PATTERNS)
_WEIGHT = _compile(P.WEIGHT_LOSS_PATTERNS)
_BA = _compile(P.BEFORE_AFTER_PATTERNS)
_BAIT = _compile(P.ENGAGEMENT_BAIT_PATTERNS)
_URGENCY = _compile(P.URGENCY_PATTERNS)
_PLACEHOLDER = [re.compile(p, re.IGNORECASE) for p in P.PLACEHOLDER_PATTERNS]
_SENSATIONAL = [(p.lower(), hint) for p, hint in P.SENSATIONAL_PHRASES]
_PROFANITY = re.compile(r"\b(?:" + "|".join(re.escape(w) for w in P.PROFANITY) + r")\b", re.IGNORECASE)
_URL = re.compile(r"(?:https?://|www\.)\S+|\b[a-z0-9-]+\.(?:com|co|net|org|io|shop|store)\b(?:/\S*)?", re.IGNORECASE)
_REPEAT_PUNCT = re.compile(r"([!?])\1+|[!?]{2,}|\.{4,}")
_WORD = re.compile(r"[A-Za-z][A-Za-z'\u2019-]*")
_OFFER = re.compile(r"\d+\s*%|\bfree\b|\bsale\b|\bshop\b|\bsave\b|\boff\b|\bcode\b|\bnew\b|\btry\b|\bget\b|\$", re.IGNORECASE)


def _is_emoji(ch: str) -> bool:
    cp = ord(ch)
    return (
        0x1F300 <= cp <= 0x1FAFF
        or 0x2600 <= cp <= 0x27BF
        or 0x1F000 <= cp <= 0x1F2FF
        or cp in (0x2764, 0x2B50, 0x2705, 0x274C)
    )


def count_emoji(text: str) -> int:
    return sum(1 for ch in text if _is_emoji(ch))


def _excerpt(text: str, start: int, end: int, pad: int = 25) -> str:
    a = max(0, start - pad)
    b = min(len(text), end + pad)
    s = text[a:b].replace("\n", " ")
    return ("..." if a > 0 else "") + s.strip() + ("..." if b < len(text) else "")


def _allowed_spans(text: str, allow: list) -> list:
    spans = []
    low = text.lower()
    for phrase in allow:
        p = phrase.lower().strip()
        if not p:
            continue
        i = low.find(p)
        while i != -1:
            spans.append((i, i + len(p)))
            i = low.find(p, i + 1)
    return spans


def _in_allowed(start: int, end: int, spans: list) -> bool:
    return any(a <= start and end <= b for a, b in spans)


def _caps_words(text: str) -> list:
    words = []
    for m in _WORD.finditer(text):
        w = m.group(0)
        letters = [c for c in w if c.isalpha()]
        if len(letters) >= 3 and all(c.isupper() for c in letters) and w.upper() not in P.CAPS_ALLOWLIST:
            words.append(w)
    return words


def _phrase_regex(phrase: str) -> re.Pattern:
    return re.compile(r"(?<!\w)" + re.escape(phrase.strip()) + r"(?!\w)", re.IGNORECASE)


def check_field(name: str, text: str, opts: Options) -> list:
    findings: list = []
    if not text.strip():
        return findings
    allowed = _allowed_spans(text, opts.allow)

    def add(rule, message, m=None, suggestion="", severity=None, excerpt=None):
        if rule in opts.ignore:
            return
        if m is not None and _in_allowed(m.start(), m.end(), allowed):
            return
        ex = excerpt if excerpt is not None else (_excerpt(text, m.start(), m.end()) if m is not None else "")
        findings.append(Finding(rule, severity or opts.severity(rule), name, message, ex, suggestion))

    for rx in _PLACEHOLDER:
        m = rx.search(text)
        if m:
            add("placeholder", f"placeholder or leftover text '{m.group(0)}'", m,
                "fill in or delete the placeholder before publishing")
            break

    seen_pa = []
    for rx, hint in _PA:
        for m in rx.finditer(text):
            if any(a <= m.start() < b or a < m.end() <= b for a, b in seen_pa):
                continue
            seen_pa.append((m.start(), m.end()))
            add("personal-attribute", f"possible personal attribute: '{m.group(0)}'", m, hint)
    if not seen_pa:
        for rx, hint in _PA_SOFT:
            m = rx.search(text)
            if m:
                add("personal-attribute-soft", f"second-person wording: '{m.group(0)}'", m, hint)
                break

    seen_health = []
    for rx, sev, hint in _HEALTH:
        for m in rx.finditer(text):
            if any(a <= m.start() and m.end() <= b for a, b in seen_health):
                continue
            seen_health.append((m.start(), m.end()))
            severity = sev if rule_default_unchanged(opts, "health-claim") else opts.severity("health-claim")
            add("health-claim", f"health claim: '{m.group(0)}'", m, hint, severity=severity)

    for rx, sev, hint in _WEIGHT:
        m = rx.search(text)
        if m:
            sev2 = sev if rule_default_unchanged(opts, "weight-loss-claim") else opts.severity("weight-loss-claim")
            add("weight-loss-claim", f"weight-loss/appearance wording: '{m.group(0)}'", m, hint, severity=sev2)

    for rx, hint in _BA:
        m = rx.search(text)
        if m:
            add("before-after", f"'{m.group(0)}'", m, hint + "; keep 18+ targeting and avoid appearance attacks")
            break

    m = _PROFANITY.search(text)
    if m:
        add("profanity", f"profanity: '{m.group(0)}'", m, "remove the profanity; Meta does not allow it in ads")

    low = text.lower()
    for phrase, hint in _SENSATIONAL:
        i = low.find(phrase)
        if i != -1:
            add("sensational", f"sensational phrase: '{text[i:i + len(phrase)]}'", None, hint,
                excerpt=_excerpt(text, i, i + len(phrase)))
            # allowed check for excerpt-based findings
            if _in_allowed(i, i + len(phrase), allowed) and findings and findings[-1].rule == "sensational":
                findings.pop()

    for rx, hint in _BAIT:
        m = rx.search(text)
        if m:
            add("engagement-bait", f"'{m.group(0)}'", m, hint)

    caps = _caps_words(text)
    if len(caps) >= opts.caps_threshold and "all-caps" not in opts.ignore:
        add("all-caps", f"{len(caps)} words in ALL CAPS: {', '.join(caps[:5])}", None,
            "use normal sentence case; excessive caps can be treated as low-quality or disruptive",
            excerpt=" ".join(caps[:8]))

    m = _REPEAT_PUNCT.search(text)
    if m:
        add("excess-punctuation", f"repeated punctuation '{m.group(0)}'", m,
            "use a single punctuation mark")
    elif text.count("!") >= 3:
        add("excess-punctuation", f"{text.count('!')} exclamation marks", None,
            "keep at most one or two exclamation marks")

    n_emoji = count_emoji(text)
    if n_emoji >= opts.emoji_threshold:
        add("excess-emoji", f"{n_emoji} emoji", None, "use emoji sparingly so the message stays readable")

    for rx, hint in _URGENCY:
        m = rx.search(text)
        if m:
            add("urgency", f"urgency wording: '{m.group(0)}'", m, hint)
            break

    hype = [w for w in (x.group(0).lower() for x in _WORD.finditer(text)) if w in P.HYPE_WORDS]
    if len(hype) >= opts.hype_threshold:
        add("hype-stack", f"{len(hype)} hype words: {', '.join(hype[:6])}", None,
            "replace hype with a concrete benefit or proof")

    for phrase in opts.extra_banned:
        m = _phrase_regex(phrase).search(text)
        if m:
            add("custom-banned", f"custom banned phrase: '{m.group(0)}'", m, "remove or rephrase")

    weird = [ch for ch in text if unicodedata.category(ch) in ("Cf", "Co") or ch == "\ufffd"]
    if weird:
        add("special-characters", f"{len(weird)} invisible or unusual character(s)", None,
            "remove hidden characters; symbols used to disguise words can look like review evasion",
            excerpt=" ".join(f"U+{ord(c):04X}" for c in weird[:5]))

    return findings


def rule_default_unchanged(opts: Options, rule: str) -> bool:
    return rule not in opts.severity_overrides


def check_lengths(ad: Ad, opts: Options) -> list:
    findings: list = []
    labels = {
        "primary_text": ("primary-too-long", "primary text"),
        "headline": ("headline-too-long", "headline"),
        "description": ("description-too-long", "description"),
    }
    for name, (rule, label) in labels.items():
        text = getattr(ad, name) or ""
        limit = opts.limit(name)
        n = len(text)
        if n > limit and rule not in opts.ignore:
            cut = text[:limit].replace("\n", " ")
            findings.append(Finding(
                rule, opts.severity(rule), name,
                f"{label} is {n} characters; about {limit} show on {opts.placement} placements",
                cut + " | " + text[limit:limit + 30].replace("\n", " ") + ("..." if n > limit + 30 else ""),
                f"put the hook and offer in the first {limit} characters, or shorten to {limit}",
            ))
    primary = ad.primary_text or ""
    limit = opts.limit("primary_text")
    if len(primary) > limit and "hook-after-cutoff" not in opts.ignore:
        visible, hidden = primary[:limit], primary[limit:]
        if not _OFFER.search(visible) and _OFFER.search(hidden):
            m = _OFFER.search(hidden)
            findings.append(Finding(
                "hook-after-cutoff", opts.severity("hook-after-cutoff"), "primary_text",
                f"offer wording '{m.group(0).strip()}' only appears after character {limit}",
                _excerpt(hidden, m.start(), m.end()),
                "move the offer or hook before the 'See more' cut-off",
            ))
    if not primary.strip() and (ad.headline.strip() or ad.description.strip()) and "missing-primary-text" not in opts.ignore:
        findings.append(Finding("missing-primary-text", opts.severity("missing-primary-text"), "primary_text",
                                "no primary text", "", "add primary text; Meta may otherwise pull text from the link"))
    if not (ad.headline or "").strip() and primary.strip() and "missing-headline" not in opts.ignore:
        findings.append(Finding("missing-headline", opts.severity("missing-headline"), "headline",
                                "no headline", "", "add a short headline with the product or offer"))
    m = _URL.search(primary)
    if m and "url-in-primary-text" not in opts.ignore:
        findings.append(Finding("url-in-primary-text", opts.severity("url-in-primary-text"), "primary_text",
                                f"URL '{m.group(0)}' in primary text", _excerpt(primary, m.start(), m.end()),
                                "the link is already on the ad; spend the characters on the message"))
    return findings


def _norm(ad: Ad) -> str:
    text = " ".join(getattr(ad, f) or "" for f in FIELDS).lower()
    return re.sub(r"\W+", " ", text).strip()


def _ad_key(ad: Ad) -> str:
    key = _norm(ad)
    if ad.variants:
        parts = [key] + sorted(v.field + ":" + re.sub(r"\W+", " ", v.text.lower()).strip() for v in ad.variants)
        return "|".join(parts)
    return key


def _variant_findings(ad: Ad, opts: Options) -> list:
    findings = []
    normalize = lambda s: re.sub(r"\W+", " ", (s or "").lower()).strip()
    seen = {f: {normalize(getattr(ad, f))} - {""} for f in FIELDS}
    for v in ad.variants:
        single = Ad(id=ad.id)
        setattr(single, v.field, v.text)
        found = check_field(v.field, v.text, opts)
        found += [f for f in check_lengths(single, opts)
                  if f.field == v.field and f.rule not in ("missing-primary-text", "missing-headline")]
        key = normalize(v.text)
        if key and key in seen[v.field] and "duplicate-variant" not in opts.ignore:
            found.append(Finding("duplicate-variant", opts.severity("duplicate-variant"), v.field,
                                 "additional option repeats another option for this field", v.text[:100],
                                 "write a different angle for each option"))
        if key:
            seen[v.field].add(key)
        for f in found:
            f.variant = v.label
            f.message = f"[{v.label}] {f.message}"
        findings.extend(found)
    if (ad.variants and ad.dynamic_creative.strip().lower() in ("no", "false", "0", "disabled", "off")
            and "unused-variant" not in opts.ignore):
        findings.append(Finding(
            "unused-variant", opts.severity("unused-variant"), ad.variants[0].field,
            "additional text options are present, but Use Dynamic Creative is disabled", "",
            "enable dynamic creative or remove the extra options; Meta may ignore them on import"))
    return findings


def lint(ads: list, opts: Options | None = None) -> list:
    opts = opts or Options()
    if "custom-banned" not in RULES and opts.extra_banned:
        RULES["custom-banned"] = ("warning", "phrase from your own banned list")
    results = []
    for ad in ads:
        findings: list = []
        if not any((getattr(ad, f) or "").strip() for f in FIELDS):
            if ad.variants:
                for f in ("primary_text", "headline"):
                    rule = "missing-primary-text" if f == "primary_text" else "missing-headline"
                    if rule not in opts.ignore:
                        findings.append(Finding(rule, opts.severity(rule), f,
                                                "no main " + f.replace("_", " "), "",
                                                "fill in the main field as well as the additional options"))
            elif "empty-ad" not in opts.ignore:
                findings.append(Finding("empty-ad", opts.severity("empty-ad"), "primary_text",
                                        "ad has no text", "", "add primary text, headline or description"))
        else:
            for name, text in ad.fields():
                findings.extend(check_field(name, text, opts))
            findings.extend(check_lengths(ad, opts))
        if ad.variants:
            findings.extend(_variant_findings(ad, opts))
        lengths = {f: len(getattr(ad, f) or "") for f in FIELDS}
        results.append(Result(ad, findings, 100, lengths))

    if "duplicate-ad" not in opts.ignore:
        groups: dict = {}
        for r in results:
            key = _ad_key(r.ad)
            if key:
                groups.setdefault(key, []).append(r)
        for key, group in groups.items():
            if len(group) > 1:
                ids = [g.ad.id for g in group]
                for g in group:
                    others = [i for i in ids if i != g.ad.id] or ids[1:]
                    g.findings.append(Finding(
                        "duplicate-ad", opts.severity("duplicate-ad"), "primary_text",
                        "identical copy to " + ", ".join(others[:5]), "",
                        "vary the hook or angle so each ad tests something different"))

    for r in results:
        r.findings.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.field, f.rule))
        score = 100
        per_rule: dict = {}
        for f in r.findings:
            per_rule[f.rule] = per_rule.get(f.rule, 0) + 1
            # Cap repeated hits of one rule so a single noisy rule can't zero the score alone.
            if per_rule[f.rule] <= 3:
                score -= SEVERITY_WEIGHT[f.severity]
        r.score = max(0, score)
    return results
