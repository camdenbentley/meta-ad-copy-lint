import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from meta_ad_copy_lint.inputs import InputError, load_csv, load_json, load_path, load_string
from meta_ad_copy_lint.lint import Ad, Options, Variant, lint


def found(ad, opts=None):
    return lint([ad], opts)[0].findings


class MetaBulkTests(unittest.TestCase):
    def test_example_export(self):
        ads = load_path(str(ROOT / "examples" / "meta-bulk.csv"))
        self.assertEqual([a.id for a in ads], ["Socks A", "Caps B"])
        self.assertEqual(len(ads[0].variants), 2)
        results = lint(ads, Options())
        flagged = [f for f in results[0].findings if f.rule == "personal-attribute"]
        self.assertEqual(len(flagged), 1)
        self.assertEqual(flagged[0].field, "headline")
        self.assertEqual(flagged[0].to_dict()["variant"], "Additional Title 1")
        self.assertTrue(flagged[0].message.startswith("[Additional Title 1]"))
        self.assertIn("unused-variant", [f.rule for f in results[1].findings])
        self.assertNotIn("unused-variant", [f.rule for f in results[0].findings])
        self.assertEqual(len(results[0].to_dict()["variants"]), 2)

    def test_each_option_has_its_own_length_limit(self):
        text = "Short primary text."
        option = "A separate option about soft cotton socks."
        ad = Ad("a", text, "Cotton Socks", "Ships today",
                variants=[Variant("Additional Body 1", "primary_text", option),
                          Variant("Additional Title 1", "headline", "x" * 41),
                          Variant("Additional Link Description 1", "description", "y" * 26)])
        fs = found(ad, Options(limits={"primary_text": 35}))
        long = {(f.rule, f.variant) for f in fs if f.rule.endswith("-too-long")}
        self.assertEqual(long, {("primary-too-long", "Additional Body 1"),
                                ("headline-too-long", "Additional Title 1"),
                                ("description-too-long", "Additional Link Description 1")})

    def test_json_lists_are_separate_options(self):
        options = ["Soft cotton socks for everyday walking and standing.",
                   "Three pairs of cushioned socks in sizes small to large.",
                   "Cotton socks that are easy to wash and quick to dry."]
        ad = load_json(json.dumps({"id": "a", "body": options, "title": ["Cotton Socks", "Three Pair Pack"],
                                   "link description": ["Free returns", None, ""]}))[0]
        self.assertEqual(ad.primary_text, options[0])
        self.assertEqual([v.text for v in ad.variants], options[1:] + ["Three Pair Pack"])
        self.assertFalse([f for f in found(ad) if f.rule.endswith("-too-long")])

    def test_json_named_variants_and_errors(self):
        ad = load_json('{"body":"Cotton socks","title":"Socks","additional_body_2":"[insert benefit]"}')[0]
        self.assertIn("placeholder", [f.rule for f in found(ad)])
        with self.assertRaises(InputError):
            load_json('{"body":"Cotton socks","Additional Body 1":["a","b"]}')

    def test_duplicate_variants_and_ignore(self):
        ad = Ad("a", "Cotton socks are soft.", "Cotton Socks",
                variants=[Variant("Additional Body 1", "primary_text", "COTTON SOCKS ARE SOFT!"),
                          Variant("Additional Title 1", "headline", "Cotton Socks")])
        self.assertEqual(sum(f.rule == "duplicate-variant" for f in found(ad)), 2)
        ignored = found(ad, Options(ignore={"duplicate-variant"}))
        self.assertNotIn("duplicate-variant", [f.rule for f in ignored])

    def test_ads_with_different_variants_are_not_identical(self):
        a = Ad("a", "Cotton socks.", "Socks", variants=[Variant("v", "headline", "Warm Socks")])
        b = Ad("b", "Cotton socks.", "Socks", variants=[Variant("v", "headline", "Soft Socks")])
        c = Ad("c", "Cotton socks.", "Socks", variants=[Variant("v", "headline", "Soft Socks")])
        results = lint([a, b, c])
        self.assertEqual(["duplicate-ad" in [f.rule for f in r.findings] for r in results], [False, True, True])

    def test_skip_parent_rows_but_keep_empty_ads(self):
        csv_text = (
            "Campaign Name,Ad Set Name,Ad ID,Ad Name,Body,Title\n"
            "Spring,,,,,\n"
            "Spring,Ad set,, ,,\n"
            "Spring,Ad set,,Empty ad,,\n"
            "Spring,Ad set,123,Existing ad,Cotton socks,Socks\n"
        ).replace(", ,", ",,")
        ads = load_csv(csv_text)
        self.assertEqual([a.id for a in ads], ["Empty ad", "123"])
        self.assertIn("empty-ad", [f.rule for f in found(ads[0])])

    def test_variant_only_input_and_stdin_detection(self):
        ads = load_string("id,Additional Body 2\n1,Cotton socks\n", "<stdin>")
        self.assertEqual(len(ads), 1)
        rules = [f.rule for f in found(ads[0])]
        self.assertNotIn("empty-ad", rules)
        self.assertIn("missing-primary-text", rules)

    def test_explicit_column_mapping_does_not_duplicate_a_column(self):
        ads = load_csv("headline_2,body,Additional Image 1 Hash\nCustom headline,Cotton socks,abc\n",
                       columns={"headline": "headline_2", "id": ""})
        self.assertEqual(ads[0].headline, "Custom headline")
        self.assertEqual(ads[0].variants, [])

    def test_plain_ads_keep_json_shape(self):
        d = lint([Ad("a", "[insert text]", "Socks")])[0].to_dict()
        self.assertNotIn("variants", d)
        self.assertTrue(all("variant" not in f for f in d["findings"]))


if __name__ == "__main__":
    unittest.main()
