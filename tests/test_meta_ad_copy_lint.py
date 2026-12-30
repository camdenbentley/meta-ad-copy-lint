import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from meta_ad_copy_lint.cli import main  # noqa: E402
from meta_ad_copy_lint.inputs import InputError, load_csv, load_json, load_path, load_text  # noqa: E402
from meta_ad_copy_lint.lint import Ad, Options, count_emoji, lint  # noqa: E402

EXAMPLES = ROOT / "examples"


def _has_toml():
    try:
        import tomllib  # noqa: F401
        return True
    except ModuleNotFoundError:
        try:
            import tomli  # noqa: F401
            return True
        except ModuleNotFoundError:
            return False


requires_toml = unittest.skipUnless(_has_toml(), "TOML parser is unavailable")


def run(*argv, cwd=None):
    out, err = io.StringIO(), io.StringIO()
    old = os.getcwd()
    try:
        if cwd:
            os.chdir(cwd)
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(argv))
    finally:
        os.chdir(old)
    return code, out.getvalue(), err.getvalue()


def rules_for(primary="", headline="", description="", opts=None):
    res = lint([Ad("t", primary, headline, description)], opts)[0]
    return [f.rule for f in res.findings], res


class PersonalAttributes(unittest.TestCase):
    def assertFlagged(self, text):
        rules, _ = rules_for(text)
        self.assertIn("personal-attribute", rules, text)

    def assertNotFlagged(self, text):
        rules, _ = rules_for(text)
        self.assertNotIn("personal-attribute", rules, text)

    def test_are_you_struggling(self):
        self.assertFlagged("Are you struggling with toenail fungus?")

    def test_do_you_suffer(self):
        self.assertFlagged("Do you suffer from back pain?")

    def test_struggling_with_debt(self):
        self.assertFlagged("Struggling with debt? We can help.")

    def test_your_condition(self):
        self.assertFlagged("Your acne ends here.")

    def test_are_you_over_50(self):
        self.assertFlagged("Are you over 50?")

    def test_are_you_diabetic(self):
        self.assertFlagged("Are you diabetic?")

    def test_are_you_in_debt(self):
        self.assertFlagged("Are you in debt?")

    def test_tired_of_your(self):
        self.assertFlagged("Tired of your acne?")

    def test_depression_getting_you_down(self):
        self.assertFlagged("Depression getting you down? Get help now.")

    def test_is_your_skin(self):
        self.assertFlagged("Is your skin dry and itchy?")

    def test_meet_other(self):
        self.assertFlagged("Meet other seniors today.")

    def test_case_insensitive(self):
        self.assertFlagged("ARE YOU STRUGGLING WITH ECZEMA")

    def test_product_statement_ok(self):
        self.assertNotFlagged("New diabetes treatment available.")

    def test_you_without_attribute_ok(self):
        self.assertNotFlagged("You deserve a better chair.")

    def test_condition_named_ok(self):
        self.assertNotFlagged("Depression counseling from licensed therapists.")

    def test_made_for_age_group_ok(self):
        self.assertNotFlagged("Joint-support supplement made for adults 50+.")

    def test_headline_is_checked_too(self):
        rules, res = rules_for("Shop our cream.", "Are you struggling with fungus?")
        self.assertIn("personal-attribute", rules)
        self.assertEqual([f.field for f in res.findings if f.rule == "personal-attribute"], ["headline"])

    def test_soft_signal(self):
        rules, res = rules_for("Ready to upgrade your skin to look younger?")
        self.assertIn("personal-attribute-soft", rules)

    def test_allow_phrase(self):
        rules, _ = rules_for("Are you struggling with toenail fungus?", opts=Options(allow=["are you struggling"]))
        self.assertNotIn("personal-attribute", rules)

    def test_personal_attribute_is_error(self):
        _, res = rules_for("Are you struggling with acne?")
        self.assertEqual(res.findings[0].severity, "error")


class Claims(unittest.TestCase):
    def test_cure(self):
        rules, _ = rules_for("This cream will cure your problem.")
        self.assertIn("health-claim", rules)

    def test_incurable_disease_is_error(self):
        _, res = rules_for("Cures diabetes naturally.")
        hits = [f for f in res.findings if f.rule == "health-claim"]
        self.assertTrue(hits)
        self.assertEqual(hits[0].severity, "error")
        self.assertIn("diabetes", hits[0].message)

    def test_clinically_proven(self):
        rules, _ = rules_for("Clinically proven formula.")
        self.assertIn("health-claim", rules)

    def test_cure_inside_word_not_flagged(self):
        rules, _ = rules_for("Secure checkout and manicured nails.")
        self.assertNotIn("health-claim", rules)

    def test_weight_loss_amount(self):
        rules, _ = rules_for("Lose 20 lbs fast with our tea.")
        self.assertIn("weight-loss-claim", rules)

    def test_weight_timeframe(self):
        rules, _ = rules_for("Drop 10 pounds in 2 weeks.")
        self.assertIn("weight-loss-claim", rules)

    def test_appearance_attack(self):
        rules, _ = rules_for("Say no to flabby arms.")
        self.assertIn("weight-loss-claim", rules)

    def test_before_after(self):
        rules, _ = rules_for("See the before and after.")
        self.assertIn("before-after", rules)

    def test_before_after_headline(self):
        rules, _ = rules_for("Our cream.", "Before & After")
        self.assertIn("before-after", rules)

    def test_results_timeframe(self):
        rules, _ = rules_for("Results in just 7 days.")
        self.assertIn("before-after", rules)


class Style(unittest.TestCase):
    def test_all_caps(self):
        rules, _ = rules_for("HUGE SAVINGS today on boots.")
        self.assertIn("all-caps", rules)

    def test_single_caps_word_ok(self):
        rules, _ = rules_for("HUGE sale today on boots.")
        self.assertNotIn("all-caps", rules)

    def test_acronyms_ok(self):
        rules, _ = rules_for("SPF 50 sunscreen made in the USA with UV filters.")
        self.assertNotIn("all-caps", rules)

    def test_repeated_punctuation(self):
        rules, _ = rules_for("Shop now!!")
        self.assertIn("excess-punctuation", rules)

    def test_question_bang(self):
        rules, _ = rules_for("Really?! Yes.")
        self.assertIn("excess-punctuation", rules)

    def test_many_exclamations(self):
        rules, _ = rules_for("New! Fresh! Fast! Shop.")
        self.assertIn("excess-punctuation", rules)

    def test_ellipsis_ok(self):
        rules, _ = rules_for("Wait for it... our new drop.")
        self.assertNotIn("excess-punctuation", rules)

    def test_emoji_count(self):
        self.assertEqual(count_emoji("a🔥b🔥"), 2)
        rules, _ = rules_for("🔥🔥🔥🔥 Hot drop")
        self.assertIn("excess-emoji", rules)

    def test_sensational(self):
        rules, _ = rules_for("Doctors hate this one trick.")
        self.assertIn("sensational", rules)

    def test_engagement_bait_click_here(self):
        rules, _ = rules_for("Click here to learn more.")
        self.assertIn("engagement-bait", rules)

    def test_engagement_bait_share(self):
        rules, _ = rules_for("Share if you agree!")
        self.assertIn("engagement-bait", rules)

    def test_engagement_bait_comment(self):
        rules, _ = rules_for('Comment "YES" below.')
        self.assertIn("engagement-bait", rules)

    def test_profanity(self):
        rules, res = rules_for("This is damn good coffee.")
        self.assertIn("profanity", rules)

    def test_profanity_substring_ok(self):
        rules, _ = rules_for("Scunthorpe united shirts and classic cuts.")
        self.assertNotIn("profanity", rules)

    def test_placeholder(self):
        rules, _ = rules_for("Meet the {{product_name}} today.")
        self.assertIn("placeholder", rules)

    def test_chatbot_residue(self):
        rules, _ = rules_for("Sure! Here's an ad for your cream.")
        self.assertIn("placeholder", rules)

    def test_urgency(self):
        rules, _ = rules_for("Hurry, last chance to save.")
        self.assertIn("urgency", rules)

    def test_hype_stack(self):
        rules, _ = rules_for("The best, most amazing, incredible mug.")
        self.assertIn("hype-stack", rules)

    def test_custom_banned(self):
        rules, _ = rules_for("Our detox tea.", opts=Options(extra_banned=["detox tea"]))
        self.assertIn("custom-banned", rules)

    def test_zero_width_character(self):
        rules, _ = rules_for("Free\u200b shipping on socks.")
        self.assertIn("special-characters", rules)


class Lengths(unittest.TestCase):
    def test_primary_too_long(self):
        rules, res = rules_for("word " * 40, "Headline")
        self.assertIn("primary-too-long", rules)

    def test_primary_exactly_125_ok(self):
        rules, _ = rules_for("a" * 125, "Headline")
        self.assertNotIn("primary-too-long", rules)

    def test_headline_too_long(self):
        rules, _ = rules_for("Short copy.", "H" * 41)
        self.assertIn("headline-too-long", rules)

    def test_description_too_long_is_info(self):
        _, res = rules_for("Short copy.", "Head", "d" * 30)
        hits = [f for f in res.findings if f.rule == "description-too-long"]
        self.assertEqual(hits[0].severity, "info")

    def test_feed_headline_limit_27(self):
        rules, _ = rules_for("Short copy.", "x" * 30, opts=Options(placement="feed"))
        self.assertIn("headline-too-long", rules)
        rules, _ = rules_for("Short copy.", "x" * 30)
        self.assertNotIn("headline-too-long", rules)

    def test_reels_primary_limit_40(self):
        rules, _ = rules_for("x" * 45, "Head", opts=Options(placement="reels"))
        self.assertIn("primary-too-long", rules)

    def test_custom_limit(self):
        rules, _ = rules_for("x" * 60, "Head", opts=Options(limits={"primary_text": 50}))
        self.assertIn("primary-too-long", rules)

    def test_truncation_marker_in_excerpt(self):
        _, res = rules_for("word " * 40, "Headline")
        f = [f for f in res.findings if f.rule == "primary-too-long"][0]
        self.assertIn(" | ", f.excerpt)

    def test_hook_after_cutoff(self):
        text = "Our linen shirts are woven in Portugal from European flax and washed for softness before they ship to you this season. " + \
               "Use code SUMMER for 20% off."
        rules, _ = rules_for(text, "Linen")
        self.assertIn("hook-after-cutoff", rules)

    def test_offer_visible_no_hook_warning(self):
        text = "20% off linen shirts woven in Portugal from European flax and washed for softness before shipping to you today. " + \
               "More colors online."
        rules, _ = rules_for(text, "Linen")
        self.assertNotIn("hook-after-cutoff", rules)

    def test_missing_headline(self):
        rules, _ = rules_for("Some primary text.")
        self.assertIn("missing-headline", rules)

    def test_missing_primary(self):
        rules, _ = rules_for("", "Headline only")
        self.assertIn("missing-primary-text", rules)

    def test_empty_ad(self):
        rules, res = rules_for("")
        self.assertEqual(rules, ["empty-ad"])

    def test_url_in_primary(self):
        rules, _ = rules_for("Shop at https://example.com/shop today.", "Head")
        self.assertIn("url-in-primary-text", rules)


class Scoring(unittest.TestCase):
    def test_clean_scores_100(self):
        _, res = rules_for("Soft cotton socks in three colors.", "Cotton Socks")
        self.assertEqual(res.score, 100)
        self.assertEqual(res.findings, [])

    def test_score_drops_and_floors_at_zero(self):
        text = ("Are you struggling with acne? Do you suffer from eczema? Miracle cure! CLINICALLY PROVEN!! "
                "Before and after. Click here. Doctors hate this. ") * 3
        _, res = rules_for(text)
        self.assertGreaterEqual(res.score, 0)
        self.assertLess(res.score, 50)

    def test_ignore_rule(self):
        rules, _ = rules_for("Are you struggling with acne?", "Head", opts=Options(ignore={"personal-attribute"}))
        self.assertNotIn("personal-attribute", rules)

    def test_severity_override(self):
        _, res = rules_for("Shop now!!", "Head", opts=Options(severity_overrides={"excess-punctuation": "error"}))
        f = [f for f in res.findings if f.rule == "excess-punctuation"][0]
        self.assertEqual(f.severity, "error")

    def test_duplicates(self):
        res = lint([Ad("a", "Same copy", "H"), Ad("b", "same  copy!", "h"), Ad("c", "Other", "H")])
        self.assertIn("duplicate-ad", [f.rule for f in res[0].findings])
        self.assertIn("duplicate-ad", [f.rule for f in res[1].findings])
        self.assertNotIn("duplicate-ad", [f.rule for f in res[2].findings])

    def test_findings_sorted_by_severity(self):
        _, res = rules_for("Are you struggling with acne? Shop now!!", "Head")
        sev = [f.severity for f in res.findings]
        order = {"error": 0, "warning": 1, "info": 2}
        self.assertEqual(sev, sorted(sev, key=order.get))


class Inputs(unittest.TestCase):
    def test_csv_example(self):
        ads = load_path(str(EXAMPLES / "ads.csv"))
        self.assertEqual(len(ads), 6)
        self.assertEqual(ads[0].id, "fungus-hook-a")
        self.assertEqual(ads[0].line, 2)
        self.assertTrue(ads[0].headline.startswith("Before and After"))

    def test_csv_aliases_and_semicolon(self):
        ads = load_csv("Ad Name;Body;Title\nx;Hello there;Hi\n")
        self.assertEqual(ads[0].id, "x")
        self.assertEqual(ads[0].primary_text, "Hello there")
        self.assertEqual(ads[0].headline, "Hi")

    def test_csv_custom_columns(self):
        ads = load_csv("k,copy_a,hl\n1,Text,Head\n", columns={"primary_text": "copy_a", "headline": "hl"})
        self.assertEqual(ads[0].primary_text, "Text")
        self.assertEqual(ads[0].headline, "Head")

    def test_csv_missing_column_error(self):
        with self.assertRaises(InputError):
            load_csv("a,b\n1,2\n")
        with self.assertRaises(InputError):
            load_csv("primary_text\nx\n", columns={"headline": "nope"})

    def test_csv_blank_rows_skipped(self):
        ads = load_csv("id,primary_text\n1,Hello\n,\n2,World\n")
        self.assertEqual([a.id for a in ads], ["1", "2"])

    def test_json_variants(self):
        ads = load_json('[{"id": "a", "primary_text": "Hi", "headline": "H"}]')
        self.assertEqual(ads[0].headline, "H")
        ads = load_json('{"ads": [{"primaryText": "Hi"}]}')
        self.assertEqual(ads[0].primary_text, "Hi")
        ads = load_json('{"primary_text": ["One", "Two"], "headline": "H"}')
        self.assertEqual(ads[0].primary_text, "One")
        self.assertEqual([v.text for v in ads[0].variants], ["Two"])
        ads = load_json('["Just text"]')
        self.assertEqual(ads[0].primary_text, "Just text")

    def test_json_invalid(self):
        with self.assertRaises(InputError):
            load_json("{nope")

    def test_json_example(self):
        ads = load_path(str(EXAMPLES / "ads.json"))
        self.assertEqual(len(ads), 4)

    def test_text_plain(self):
        ads = load_text("Just a primary text.")
        self.assertEqual(len(ads), 1)
        self.assertEqual(ads[0].primary_text, "Just a primary text.")

    def test_text_labelled(self):
        ads = load_path(str(EXAMPLES / "single-ad.txt"))
        self.assertEqual(ads[0].headline, "Urea Foot Cream")
        self.assertTrue(ads[0].primary_text.startswith("Struggling"))

    def test_text_blocks(self):
        ads = load_text("First ad\n---\nSecond ad\n---\nThird", name="f.txt")
        self.assertEqual(len(ads), 3)
        self.assertEqual(ads[1].id, "f.txt #2")

    def test_directory(self):
        ads = load_path(str(EXAMPLES))
        self.assertEqual(len(ads), 13)

    def test_missing_path(self):
        with self.assertRaises(InputError):
            load_path("/nonexistent/ads.csv")


class CLI(unittest.TestCase):
    def test_example_csv_fails_on_errors(self):
        code, out, _ = run(str(EXAMPLES / "ads.csv"), "--no-color")
        self.assertEqual(code, 1)
        self.assertIn("personal-attribute", out)
        self.assertIn("average score", out)

    def test_clean_text_exit_zero(self):
        code, out, _ = run("--text", "Soft cotton socks for everyday wear.", "--headline", "Cotton Socks")
        self.assertEqual(code, 0)

    def test_strict_fails_on_warning(self):
        code, _, _ = run("--text", "Shop our socks now!!", "--headline", "Socks")
        self.assertEqual(code, 0)
        code, _, _ = run("--text", "Shop our socks now!!", "--headline", "Socks", "--strict")
        self.assertEqual(code, 1)

    def test_fail_on_never(self):
        code, _, _ = run("--text", "Are you struggling with acne?", "--fail-on", "never")
        self.assertEqual(code, 0)

    def test_min_score(self):
        code, _, _ = run("--text", "Soft cotton socks.", "--headline", "Socks", "--min-score", "101")
        self.assertEqual(code, 1)

    def test_ignore(self):
        code, out, _ = run("--text", "Are you struggling with acne?", "--headline", "Cream", "--ignore", "personal-attribute")
        self.assertEqual(code, 0)
        self.assertNotIn("personal-attribute ", out)

    def test_unknown_ignore_is_usage_error(self):
        code, _, err = run("--text", "x", "--ignore", "nope")
        self.assertEqual(code, 2)
        self.assertIn("unknown rule", err)

    def test_bad_severity(self):
        code, _, err = run("--text", "x", "--severity", "profanity=loud")
        self.assertEqual(code, 2)

    def test_missing_file(self):
        code, _, err = run("/nonexistent/file.csv")
        self.assertEqual(code, 2)
        self.assertIn("no such file", err)

    def test_json_output(self):
        code, out, _ = run(str(EXAMPLES / "ads.csv"), "--format", "json")
        data = json.loads(out)
        self.assertEqual(data["summary"]["ads"], 6)
        self.assertEqual(data["limits"]["primary_text"], 125)
        self.assertIn("score", data["ads"][0])

    def test_csv_output(self):
        code, out, _ = run(str(EXAMPLES / "ads.csv"), "--format", "csv")
        lines = out.splitlines()
        self.assertTrue(lines[0].startswith("id,score,severity,rule"))
        self.assertTrue(any(l.startswith("socks-clean,100,") for l in lines))

    def test_markdown_output(self):
        code, out, _ = run(str(EXAMPLES / "ads.csv"), "--format", "markdown")
        self.assertIn("# Meta ad copy lint report", out)
        self.assertIn("| Severity | Rule |", out)

    def test_placement_reels(self):
        code, out, _ = run(str(EXAMPLES / "ads.csv"), "--placement", "reels", "--format", "json")
        self.assertEqual(json.loads(out)["limits"]["primary_text"], 40)

    def test_output_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "report.md"
            code, out, _ = run(str(EXAMPLES / "ads.csv"), "--format", "markdown", "-o", str(p))
            self.assertEqual(out, "")
            self.assertIn("Meta ad copy lint report", p.read_text())

    def test_list_rules_and_placements(self):
        code, out, _ = run("--list-rules")
        self.assertEqual(code, 0)
        self.assertIn("personal-attribute", out)
        code, out, _ = run("--list-placements")
        self.assertIn("reels", out)

    def test_stdin_csv(self):
        proc = subprocess.run([sys.executable, "-m", "meta_ad_copy_lint", "-", "--format", "json"],
                              input="id,primary_text,headline\na,Are you struggling with acne?,X\n",
                              capture_output=True, text=True, cwd=ROOT,
                              env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(json.loads(proc.stdout)["ads"][0]["id"], "a")

    def test_stdin_text(self):
        proc = subprocess.run([sys.executable, "-m", "meta_ad_copy_lint", "--summary-only"],
                              input="Soft cotton socks.", capture_output=True, text=True, cwd=ROOT,
                              env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
        self.assertEqual(proc.returncode, 0)
        self.assertIn("1 ad(s)", proc.stdout)

    def test_sort_by_score(self):
        code, out, _ = run(str(EXAMPLES / "ads.csv"), "--format", "json", "--sort", "score")
        scores = [a["score"] for a in json.loads(out)["ads"]]
        self.assertEqual(scores, sorted(scores))

    def test_config_file_json(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, ".meta-ad-copy-lint.json").write_text(json.dumps({"ignore": ["personal-attribute"], "placement": "reels"}))
            code, out, _ = run("--text", "Are you struggling with acne?", "--headline", "Cream", "--format", "json", cwd=d)
            data = json.loads(out)
            self.assertEqual(code, 0)
            self.assertEqual(data["placement"], "reels")

    @requires_toml
    def test_config_file_toml_and_strict(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "cfg.toml").write_text('strict = true\nseverity = { excess-punctuation = "error" }\n')
            code, out, _ = run("--text", "Shop socks now!!", "--headline", "Socks", "--config", str(Path(d, "cfg.toml")), cwd=d)
            self.assertEqual(code, 1)

    def test_config_unknown_key(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "c.json")
            p.write_text('{"colour": 1}')
            code, _, err = run("--text", "x", "--config", str(p))
            self.assertEqual(code, 2)
            self.assertIn("unknown config key", err)

    def test_config_missing(self):
        code, _, err = run("--text", "x", "--config", "/nonexistent/c.json")
        self.assertEqual(code, 2)

    @requires_toml
    def test_pyproject_config(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "pyproject.toml").write_text('[project]\nname = "x"\n\n[tool.meta-ad-copy-lint]\nignore = ["missing-headline"]\n')
            code, out, _ = run("--text", "Soft cotton socks.", cwd=d)
            self.assertNotIn("missing-headline", out)

    def test_ban_and_allow(self):
        code, out, _ = run("--text", "Our detox tea.", "--headline", "Tea", "--ban", "detox")
        self.assertIn("custom-banned", out)
        code, out, _ = run("--text", "Are you struggling with acne?", "--headline", "X", "--allow", "Are you struggling")
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
