"""Command-line interface for meta-ad-copy-lint."""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
from pathlib import Path

from . import __version__
from .inputs import InputError, load_path
from .lint import FIELDS, PLACEMENTS, RULES, SEVERITY_ORDER, Ad, Options, lint

CONFIG_NAMES = [".meta-ad-copy-lint.json", "meta-ad-copy-lint.json",
                ".meta-ad-copy-lint.toml", "meta-ad-copy-lint.toml"]

CONFIG_KEYS = {
    "placement", "ignore", "allow", "ban", "primary_max", "headline_max", "description_max",
    "emoji_threshold", "caps_threshold", "hype_threshold", "severity", "fail_on", "min_score",
    "strict",
}


class ConfigError(Exception):
    pass


def _load_toml(path: Path) -> dict:
    try:
        import tomllib  # Python 3.11+
    except ModuleNotFoundError:  # pragma: no cover
        try:
            import tomli as tomllib  # type: ignore
        except ModuleNotFoundError:
            raise ConfigError(f"{path}: TOML config needs Python 3.11+ (or the 'tomli' package); use JSON instead") from None
    with open(path, "rb") as fh:
        data = tomllib.load(fh)
    if "tool" in data and isinstance(data["tool"], dict):
        data = data["tool"].get("meta-ad-copy-lint", data["tool"].get("meta_ad_copy_lint", {}))
    return data


def find_config(explicit: str | None) -> tuple:
    if explicit:
        p = Path(explicit)
        if not p.is_file():
            raise ConfigError(f"{explicit}: config file not found")
        paths = [p]
    else:
        paths = [Path(n) for n in CONFIG_NAMES if Path(n).is_file()][:1]
        if not paths and Path("pyproject.toml").is_file():
            try:
                data = _load_toml(Path("pyproject.toml"))
            except ConfigError:
                data = {}
            if data:
                return data, "pyproject.toml"
            return {}, None
    if not paths:
        return {}, None
    p = paths[0]
    try:
        if p.suffix.lower() == ".json":
            data = json.loads(p.read_text(encoding="utf-8"))
        else:
            data = _load_toml(p)
    except (ValueError, OSError) as e:
        raise ConfigError(f"{p}: could not read config: {e}") from None
    if not isinstance(data, dict):
        raise ConfigError(f"{p}: config must be an object/table")
    unknown = sorted(set(data) - CONFIG_KEYS)
    if unknown:
        raise ConfigError(f"{p}: unknown config key(s): {', '.join(unknown)}")
    return data, str(p)


class _Style:
    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def __call__(self, text: str, code: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.enabled else text


SEV_COLOR = {"error": "31;1", "warning": "33", "info": "36"}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="meta-ad-copy-lint",
        description="Pre-check Meta (Facebook/Instagram) ad copy for likely policy problems and truncation: "
                    "personal attributes, health and weight-loss claims, before/after framing, sensational "
                    "language, engagement bait, caps/punctuation, and length limits. Heuristic only; not a Meta tool.",
        epilog="Exit codes: 0 = nothing at or above --fail-on, 1 = findings at or above --fail-on "
               "(or a score below --min-score), 2 = usage/input/config error.",
    )
    p.add_argument("paths", nargs="*", help="CSV, JSON, .txt/.md file, directory, or - for stdin")
    p.add_argument("--text", action="append", default=[], metavar="TEXT",
                   help="lint this primary text directly (repeatable)")
    p.add_argument("--headline", metavar="TEXT", help="headline to pair with --text")
    p.add_argument("--description", metavar="TEXT", help="description to pair with --text")
    p.add_argument("--input-format", choices=["csv", "json", "text"],
                   help="force the input type (auto-detected by default)")
    p.add_argument("--primary-column", help="CSV column for primary text")
    p.add_argument("--headline-column", help="CSV column for the headline")
    p.add_argument("--description-column", help="CSV column for the description")
    p.add_argument("--id-column", help="CSV column for the ad id/name")
    p.add_argument("--placement", choices=sorted(PLACEMENTS), default=None,
                   help="placement whose visible lengths to use (default: default = 125/40/25)")
    p.add_argument("--primary-max", type=int, help="override visible length for primary text")
    p.add_argument("--headline-max", type=int, help="override visible length for the headline")
    p.add_argument("--description-max", type=int, help="override visible length for the description")
    p.add_argument("--format", choices=["text", "json", "csv", "markdown"], default="text",
                   help="output format (default: text)")
    p.add_argument("-o", "--output", help="write the report to this file instead of stdout")
    p.add_argument("--ignore", action="append", default=[], metavar="RULE",
                   help="disable a rule (repeatable or comma-separated)")
    p.add_argument("--allow", action="append", default=[], metavar="PHRASE",
                   help="never flag matches inside this phrase (repeatable)")
    p.add_argument("--ban", action="append", default=[], metavar="PHRASE",
                   help="flag this phrase as custom-banned (repeatable)")
    p.add_argument("--severity", action="append", default=[], metavar="RULE=LEVEL",
                   help="change a rule's severity: error, warning or info (repeatable)")
    p.add_argument("--emoji-threshold", type=int, default=None, help="emoji count that triggers excess-emoji (default: 4)")
    p.add_argument("--caps-threshold", type=int, default=None, help="ALL-CAPS words that trigger all-caps (default: 2)")
    p.add_argument("--hype-threshold", type=int, default=None, help="hype words that trigger hype-stack (default: 3)")
    p.add_argument("--min-score", type=int, default=None, metavar="N",
                   help="also fail (exit 1) if any ad scores below N")
    p.add_argument("--fail-on", choices=["error", "warning", "info", "never"], default=None,
                   help="lowest severity that makes the exit code 1 (default: error)")
    p.add_argument("--strict", action="store_true", help="same as --fail-on warning")
    p.add_argument("--sort", choices=["input", "score"], default="input", help="order ads in the report")
    p.add_argument("--show-clean", action="store_true", help="also list ads with no findings (text output)")
    p.add_argument("--summary-only", action="store_true", help="print only the summary line (text output)")
    p.add_argument("--no-color", action="store_true", help="disable colored output")
    p.add_argument("--config", metavar="FILE", help="config file (default: .meta-ad-copy-lint.json/.toml in cwd)")
    p.add_argument("--no-config", action="store_true", help="do not read any config file")
    p.add_argument("--list-rules", action="store_true", help="list all rules and exit")
    p.add_argument("--list-placements", action="store_true", help="list placement length presets and exit")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def _split(values) -> list:
    if isinstance(values, str):
        values = [values]
    out: list = []
    for v in values or []:
        out.extend(x.strip() for x in str(v).split(",") if x.strip())
    return out


def _as_list(v) -> list:
    if v is None:
        return []
    if isinstance(v, (str, dict)):
        return [v]
    return list(v)


def summary(results: list) -> str:
    counts = {"error": 0, "warning": 0, "info": 0}
    for r in results:
        for f in r.findings:
            counts[f.severity] += 1
    clean = sum(1 for r in results if not r.findings)
    avg = round(sum(r.score for r in results) / len(results)) if results else 0
    return (f"{len(results)} ad(s): {counts['error']} error(s), {counts['warning']} warning(s), "
            f"{counts['info']} info; {clean} clean; average score {avg}/100")


def render_text(results: list, style: _Style, show_clean: bool, summary_only: bool, limits: dict) -> str:
    lines: list = []
    if not summary_only:
        for r in results:
            if not r.findings and not show_clean:
                continue
            loc = f" (line {r.ad.line})" if r.ad.line else ""
            lens = ", ".join(f"{k.replace('_text', '')} {r.lengths[k]}/{limits[k]}" for k in FIELDS)
            lines.append(style(f"{r.ad.id}", "1") + loc + f"  score {r.score}/100  [{lens}]")
            if not r.findings:
                lines.append("  " + style("clean", "32"))
            for f in r.findings:
                tag = style(f"{f.severity:<7}", SEV_COLOR[f.severity])
                lines.append(f"  {tag} {f.rule:<24} {f.field}: {f.message}")
                if f.excerpt:
                    lines.append(f"          {style('> ' + f.excerpt, '2')}")
                if f.suggestion:
                    lines.append(f"          {style('fix: ' + f.suggestion, '2')}")
            lines.append("")
    lines.append(summary(results))
    return "\n".join(lines) + "\n"


def render_json(results: list, placement: str, limits: dict) -> str:
    return json.dumps({
        "tool": "meta-ad-copy-lint",
        "version": __version__,
        "placement": placement,
        "limits": limits,
        "summary": {
            "ads": len(results),
            "errors": sum(1 for r in results for f in r.findings if f.severity == "error"),
            "warnings": sum(1 for r in results for f in r.findings if f.severity == "warning"),
            "info": sum(1 for r in results for f in r.findings if f.severity == "info"),
        },
        "ads": [r.to_dict() for r in results],
    }, indent=2, ensure_ascii=False) + "\n"


def render_csv(results: list) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["id", "score", "severity", "rule", "field", "message", "excerpt", "suggestion", "line", "source"])
    for r in results:
        if not r.findings:
            w.writerow([r.ad.id, r.score, "", "", "", "", "", "", r.ad.line or "", r.ad.source])
        for f in r.findings:
            w.writerow([r.ad.id, r.score, f.severity, f.rule, f.field, f.message, f.excerpt,
                        f.suggestion, r.ad.line or "", r.ad.source])
    return buf.getvalue()


def _md(s: str) -> str:
    return (s or "").replace("|", "\\|").replace("\n", " ")


def render_markdown(results: list, placement: str) -> str:
    lines = ["# Meta ad copy lint report", "", f"Placement preset: {placement}. "
             "Heuristic pre-check, not an official Meta review.", "",
             "| Ad | Score | Errors | Warnings | Info |", "|---|---:|---:|---:|---:|"]
    for r in results:
        c = {s: sum(1 for f in r.findings if f.severity == s) for s in SEVERITY_ORDER}
        lines.append(f"| {_md(r.ad.id)} | {r.score} | {c['error']} | {c['warning']} | {c['info']} |")
    lines.append("")
    for r in results:
        if not r.findings:
            continue
        lines += [f"## {_md(r.ad.id)} (score {r.score}/100)", "",
                  "| Severity | Rule | Field | Finding | Fix |", "|---|---|---|---|---|"]
        for f in r.findings:
            lines.append(f"| {f.severity} | {f.rule} | {f.field} | {_md(f.message)} | {_md(f.suggestion)} |")
        lines.append("")
    lines.append(summary(results))
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_rules:
        for code, (sev, desc) in RULES.items():
            print(f"{code:<24} {sev:<8} {desc}")
        return 0
    if args.list_placements:
        for name in sorted(PLACEMENTS):
            lim = PLACEMENTS[name]
            print(f"{name:<10} primary {lim['primary_text']:>3}  headline {lim['headline']:>3}  "
                  f"description {lim['description']:>3}")
        return 0

    try:
        cfg, cfg_path = ({}, None) if args.no_config else find_config(args.config)
    except ConfigError as e:
        print(f"meta-ad-copy-lint: {e}", file=sys.stderr)
        return 2

    def pick(cli_value, key, default=None):
        return cli_value if cli_value is not None else cfg.get(key, default)

    placement = pick(args.placement, "placement", "default")
    if placement not in PLACEMENTS:
        print(f"meta-ad-copy-lint: unknown placement '{placement}' (choose from {', '.join(sorted(PLACEMENTS))})",
              file=sys.stderr)
        return 2

    ignore = set(_split(args.ignore) + _split(_as_list(cfg.get("ignore"))))
    unknown = sorted(ignore - set(RULES))
    if unknown:
        print(f"meta-ad-copy-lint: unknown rule(s) in --ignore: {', '.join(unknown)} (see --list-rules)",
              file=sys.stderr)
        return 2

    overrides = {}
    sev_cfg = cfg.get("severity")
    sev_items = [f"{k}={v}" for k, v in sev_cfg.items()] if isinstance(sev_cfg, dict) else _as_list(sev_cfg)
    for item in _split(sev_items) + _split(args.severity):
        rule, sep, level = item.partition("=")
        rule, level = rule.strip(), level.strip().lower()
        if not sep or rule not in RULES or level not in SEVERITY_ORDER:
            print(f"meta-ad-copy-lint: bad --severity '{item}' (use RULE=error|warning|info)", file=sys.stderr)
            return 2
        overrides[rule] = level

    limits = {}
    for field_name, cli_value, key in (("primary_text", args.primary_max, "primary_max"),
                                       ("headline", args.headline_max, "headline_max"),
                                       ("description", args.description_max, "description_max")):
        v = pick(cli_value, key)
        if v is not None:
            try:
                v = int(v)
            except (TypeError, ValueError):
                print(f"meta-ad-copy-lint: {key} must be an integer", file=sys.stderr)
                return 2
            if v < 1:
                print(f"meta-ad-copy-lint: {key} must be at least 1", file=sys.stderr)
                return 2
            limits[field_name] = v

    try:
        opts = Options(
            placement=placement,
            limits=limits,
            ignore=ignore,
            allow=_split(args.allow) + _split(_as_list(cfg.get("allow"))),
            extra_banned=_split(args.ban) + _split(_as_list(cfg.get("ban"))),
            emoji_threshold=int(pick(args.emoji_threshold, "emoji_threshold", 4)),
            caps_threshold=int(pick(args.caps_threshold, "caps_threshold", 2)),
            hype_threshold=int(pick(args.hype_threshold, "hype_threshold", 3)),
            severity_overrides=overrides,
        )
    except (TypeError, ValueError):
        print("meta-ad-copy-lint: thresholds in config must be integers", file=sys.stderr)
        return 2

    if not args.paths and not args.text:
        if not sys.stdin.isatty():
            args.paths = ["-"]
        else:
            parser.print_help(sys.stderr)
            return 2

    columns = {k: v for k, v in (("primary_text", args.primary_column), ("headline", args.headline_column),
                                 ("description", args.description_column), ("id", args.id_column)) if v}
    ads = []
    try:
        for path in args.paths:
            ads.extend(load_path(path, args.input_format, columns))
    except InputError as e:
        print(f"meta-ad-copy-lint: {e}", file=sys.stderr)
        return 2
    except (OSError, UnicodeError) as e:
        print(f"meta-ad-copy-lint: could not read input: {e}", file=sys.stderr)
        return 2
    for i, t in enumerate(args.text, start=1):
        ads.append(Ad(id=f"--text {i}" if len(args.text) > 1 else "--text", primary_text=t,
                      headline=args.headline or "", description=args.description or "", source="--text"))

    if not ads:
        print("meta-ad-copy-lint: no ads found in input", file=sys.stderr)
        return 2

    results = lint(ads, opts)
    if args.sort == "score":
        results.sort(key=lambda r: (r.score, r.ad.id))

    all_limits = {f: opts.limit(f) for f in FIELDS}
    if args.format == "json":
        out = render_json(results, placement, all_limits)
    elif args.format == "csv":
        out = render_csv(results)
    elif args.format == "markdown":
        out = render_markdown(results, placement)
    else:
        color = (not args.no_color and not args.output and sys.stdout.isatty()
                 and not os.environ.get("NO_COLOR"))
        out = render_text(results, _Style(color), args.show_clean, args.summary_only, all_limits)

    try:
        if args.output:
            with open(args.output, "w", encoding="utf-8", newline="") as fh:
                fh.write(out)
        else:
            sys.stdout.write(out)
    except BrokenPipeError:
        return 0
    except OSError as e:
        print(f"meta-ad-copy-lint: could not write output: {e}", file=sys.stderr)
        return 2

    strict = args.strict or bool(cfg.get("strict"))
    fail_on = "warning" if strict else (args.fail_on or cfg.get("fail_on") or "error")
    if fail_on not in ("error", "warning", "info", "never"):
        print(f"meta-ad-copy-lint: bad fail_on '{fail_on}' in config", file=sys.stderr)
        return 2
    min_score = args.min_score if args.min_score is not None else cfg.get("min_score")
    if min_score is not None:
        try:
            if any(r.score < int(min_score) for r in results):
                return 1
        except (TypeError, ValueError):
            print("meta-ad-copy-lint: min_score must be an integer", file=sys.stderr)
            return 2
    if fail_on != "never":
        limit = SEVERITY_ORDER[fail_on]
        if any(SEVERITY_ORDER[f.severity] <= limit for r in results for f in r.findings):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
