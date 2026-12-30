# meta-ad-copy-lint

Pre-check Meta (Facebook and Instagram) ad copy **before** you submit it for review.

`meta-ad-copy-lint` reads a batch of ads (CSV, JSON, plain text or stdin) and flags wording that commonly gets ads rejected or quietly cut off: personal-attribute phrasing like "Are you struggling with…", health and weight-loss claims, before/after framing, sensational or clickbait hooks, "click here"-style engagement bait, ALL CAPS and "!!!" punctuation, leftover placeholders, and primary text, headlines or descriptions that run past the length Meta shows before "See more". Every ad gets a score out of 100, each finding comes with a fix hint, and the exit code makes it easy to use in CI.

> **This is a heuristic pre-check, not an official Meta tool, and it is not affiliated with Meta.** It only reads text. It cannot see your images, video, targeting, landing page or account history, all of which Meta's review also looks at. A clean result does not guarantee approval, and a flag is a prompt to review the copy, not a ruling.

## Why

Ad rejections are slow and vague, and health, skin-care and wellness brands get hit hardest. Advertisers keep asking which line tripped the review:

- [r/FacebookAds: "Can someone tell me what part of this description made it so Facebook rejected it for the personal attributes violation."](https://www.reddit.com/r/FacebookAds/comments/fuyvq2/can_someone_tell_me_what_part_of_this_description/)
- [r/FacebookAds: "Instant Ad Rejection - Male Libido Product"](https://www.reddit.com/r/FacebookAds/comments/1ym7vaj/instant_ad_rejection_male_libido_product/), a supplement seller describing rejection after rejection and an eventual account restriction.
- [r/FacebookAds: a Shopify store flagged as "Health & wellness condition"](https://www.reddit.com/r/FacebookAds/comments/1w9b8uo/meta_flagged_my_dataset_as_health_wellness/) after rewriting copy across the site.
- ["I run Meta ads for health and wellness brands. Here's why yours keep getting rejected."](https://www.reddit.com/r/Google_Ads/comments/1wawa7l/i_run_meta_ads_for_health_and_wellness_brands/) lists personal attributes ("Are you struggling with belly fat?"), unrealistic outcomes, before-and-after imagery and landing-page claims as the top causes.

Most existing checkers are web forms where you paste one ad at a time, or AI tools that need an API key. This one is a free, offline command-line tool with no dependencies that checks a whole spreadsheet of ad variations at once, which suits teams testing many hooks per product.

## What it checks

| Rule | Default severity | What it looks for |
|---|---|---|
| `empty-ad` | error | all three text fields are empty |
| `placeholder` | error | `{{product_name}}`, `[insert …]`, "lorem ipsum", leftover AI chat text like "Sure! Here's an ad" |
| `personal-attribute` | error | "Are you struggling…", "Do you suffer…", "Struggling with…", "Tired of your…", "Is your gut…", "your acne", "Are you over 50?", "Are you in debt?", "Meet other seniors", "Depression getting you down?" |
| `personal-attribute-soft` | warning | softer second-person framing, e.g. "Ready to upgrade your skin to look younger?" |
| `health-claim` | warning (error for cure claims about listed incurable diseases) | cure, miracle, clinically proven, doctor recommended, FDA approved, no side effects, guaranteed results; info for treats/prevents/detox |
| `weight-loss-claim` | warning | "lose 20 lbs", "drop 10 pounds in 2 weeks", appearance attacks like "flabby arms" |
| `before-after` | warning | "before and after", "results in 7 days" |
| `profanity` | error | common profanity |
| `sensational` | warning | "doctors hate", "one weird trick", "you won't believe", "shocking", "the secret" |
| `engagement-bait` | warning | "click here", "share if", "like if", "tag a friend", "comment YES" |
| `all-caps` | warning | two or more words in ALL CAPS (common acronyms like SPF, USA are ignored) |
| `excess-punctuation` | warning | "!!", "?!", "!!!", "...!" runs, or three or more exclamation marks |
| `excess-emoji` | info | four or more emoji in one field |
| `primary-too-long` | warning | primary text longer than the placement shows (125 by default) |
| `headline-too-long` | warning | headline longer than the placement shows (40 by default, 27 for Feed) |
| `description-too-long` | info | description longer than the placement shows (25 by default) |
| `hook-after-cutoff` | info | offer wording ("20% off", "free", "code") that only appears after the cut-off |
| `missing-primary-text`, `missing-headline` | info | empty field |
| `url-in-primary-text` | info | a URL eating visible characters |
| `urgency` | info | "hurry", "last chance", "only 3 left" |
| `hype-stack` | info | three or more hype adjectives |
| `duplicate-ad` | warning | identical copy used by another ad in the batch |
| `duplicate-variant` | info | an additional text option repeats another option for the same field |
| `unused-variant` | warning | additional text options exist, but `Use Dynamic Creative` is No |
| `custom-banned` | warning | phrases you add with `--ban` |
| `special-characters` | info | invisible or unusual characters (sometimes used to disguise words) |

Run `meta-ad-copy-lint --list-rules` for this list in the terminal.

### Character lengths

Meta publishes **recommended** lengths, not hard caps: longer text is accepted but "may be truncated". The defaults follow Meta's general guidance of 125 characters of primary text, 40 for the headline and 25 for the description. Pick a placement preset with `--placement`:

| Preset | Primary text | Headline | Description |
|---|---:|---:|---:|
| `default` | 125 | 40 | 25 |
| `feed` (Facebook Feed) | 125 | 27 | 30 |
| `carousel` (Feed carousel card) | 80 | 20 | 18 |
| `reels` (Facebook Reels) | 40 | 55 | 25 |
| `stories` | 125 | 40 | 25 |

Lengths are counted in Unicode code points; line breaks count. Some emoji sequences (for example family emoji joined with zero-width joiners) count differently in Meta's own counter, so check the Ads Manager preview when you are right at the limit.

## Installation

Requires Python 3.9 or newer. No third-party dependencies.

```bash
pip install git+https://github.com/camdenbentley/meta-ad-copy-lint.git
# or, from a clone:
git clone https://github.com/camdenbentley/meta-ad-copy-lint.git
cd meta-ad-copy-lint
pip install .
```

You can also run it without installing: `PYTHONPATH=src python3 -m meta_ad_copy_lint ads.csv`.

## Usage

```bash
meta-ad-copy-lint ads.csv                  # a spreadsheet of ad variations
meta-ad-copy-lint ads.json                 # a list of ads
meta-ad-copy-lint ad.txt                   # plain text or labelled fields
meta-ad-copy-lint examples/                # every supported file in a folder
pbpaste | meta-ad-copy-lint -              # from the clipboard / stdin
meta-ad-copy-lint --text "Are you struggling with toenail fungus?" --headline "Clear nails"
```

### Sample output

Running it on [`examples/ads.csv`](examples/ads.csv) with `--show-clean`:

```text
fungus-hook-a (line 2)  score 11/100  [primary 140/125, headline 34/40, description 11/25]
  error   personal-attribute       primary_text: possible personal attribute: 'Are you struggling'
          > Are you struggling with toenail fungus? Our...
          fix: rewrite as a statement about the product, e.g. 'Relief for dry, itchy skin'
  warning before-after             headline: 'Before and After'
          > Before and After: Clear Nails Fast
          fix: before/after framing gets extra scrutiny in health, skin and weight ads; keep 18+ targeting and avoid appearance attacks
  warning all-caps                 primary_text: 2 words in ALL CAPS: CLINICALLY, PROVEN
          > CLINICALLY PROVEN
          fix: use normal sentence case; excessive caps can be treated as low-quality or disruptive
  warning before-after             primary_text: 'before and after'
          > ...s!! Shop now and see the before and after.
          fix: before/after framing gets extra scrutiny in health, skin and weight ads; keep 18+ targeting and avoid appearance attacks
  warning excess-punctuation       primary_text: repeated punctuation '!!'
          > ...OVEN to cure it in 7 days!! Shop now and see the bef...
          fix: use a single punctuation mark
  warning health-claim             primary_text: health claim: 'cure'
          > ...is CLINICALLY PROVEN to cure it in 7 days!! Shop now...
          fix: 'cure' is a treatment claim; say what the product helps with and keep proof on file
  warning health-claim             primary_text: health claim: 'miracle'
          > ...with toenail fungus? Our miracle cream is CLINICALLY PROV...
          fix: miracle claims read as exaggerated health promises
  warning health-claim             primary_text: health claim: 'CLINICALLY PROVEN'
          > ...us? Our miracle cream is CLINICALLY PROVEN to cure it in 7 days!! S...
          fix: only keep with a cited study
  warning primary-too-long         primary_text: primary text is 140 characters; about 125 show on default placements
          > Are you struggling with toenail fungus? Our miracle cream is CLINICALLY PROVEN to cure it in 7 days!! Shop now and see the be | fore and after.
          fix: put the hook and offer in the first 125 characters, or shorten to 125

fungus-hook-b (line 3)  score 89/100  [primary 148/125, headline 21/40, description 18/25]
  warning primary-too-long         primary_text: primary text is 148 characters; about 125 show on default placements
          > Thick, discolored toenails are stubborn. Our antifungal cream is made for nails and the skin around them. Apply twice daily.  | Free shipping over $30.
          fix: put the hook and offer in the first 125 characters, or shorten to 125
  info    hook-after-cutoff        primary_text: offer wording 'Free' only appears after character 125
          > Free shipping over $30.
          fix: move the offer or hook before the 'See more' cut-off

wellness-quiz (line 4)  score 56/100  [primary 237/125, headline 20/40, description 13/25]
  error   personal-attribute       primary_text: possible personal attribute: 'Is your gut'
          > ...ling tired all the time? Is your gut bloated? Click here to t...
          fix: asking about the reader's body implies a condition; describe the product
  warning engagement-bait          primary_text: 'Click here'
          > ...me? Is your gut bloated? Click here to take our 2-minute qui...
          fix: 'click here' adds nothing; use the CTA button or name the action
  warning primary-too-long         primary_text: primary text is 237 characters; about 125 show on default placements
          > Feeling tired all the time? Is your gut bloated? Click here to take our 2-minute quiz and find the supplement that fits your  | routine. Thousands of customer...
          fix: put the hook and offer in the first 125 characters, or shorten to 125
  info    hook-after-cutoff        primary_text: offer wording 'code' only appears after character 125
          > ...think you will too. Use code QUIZ15 for 15% off your...
          fix: move the offer or hook before the 'See more' cut-off

cap-sale (line 5)  score 73/100  [primary 106/125, headline 55/40, description 13/25]
  warning headline-too-long        headline: headline is 55 characters; about 40 show on default placements
          > Leggings Sale: Up To 40% Off Sitewide Th | is Weekend Only
          fix: put the hook and offer in the first 40 characters, or shorten to 40
  warning all-caps                 primary_text: 6 words in ALL CAPS: HUGE, ENDS, TONIGHT, BEST, AMAZING
          > HUGE ENDS TONIGHT BEST AMAZING INCREDIBLE
          fix: use normal sentence case; excessive caps can be treated as low-quality or disruptive
  warning excess-punctuation       primary_text: repeated punctuation '!!!'
          > HUGE SALE ENDS TONIGHT!!! The BEST, most AMAZING,...
          fix: use a single punctuation mark
  info    hype-stack               primary_text: 3 hype words: best, amazing, incredible
          fix: replace hype with a concrete benefit or proof

socks-clean (line 6)  score 100/100  [primary 84/125, headline 27/40, description 15/25]
  clean

placeholder (line 7)  score 75/100  [primary 60/125, headline 11/40, description 0/25]
  error   placeholder              primary_text: placeholder or leftover text '{{product_name}}'
          > Meet the {{product_name}} - [insert benefit here]....
          fix: fill in or delete the placeholder before publishing

6 ad(s): 3 error(s), 14 warning(s), 3 info; 1 clean; average score 67/100
```

The exit code is 1 because the batch contains errors. For length findings, the excerpt shows the visible part, a `|` where the text is likely cut, and what follows.

### Input formats

**CSV.** One ad per row. Column names are matched loosely (case, spaces, hyphens and underscores don't matter):

| Field | Recognized column names |
|---|---|
| primary text | `primary_text`, `primary text`, `body`, `text`, `message`, `ad copy`, `copy`, `caption` |
| headline | `headline`, `title`, `ad headline`, `link title` |
| description | `description`, `link description`, `ad description` |
| id (optional) | `id`, `ad_id`, `ad name`, `name`, `variant`, `label` |

**Meta Ads Manager bulk sheets.** Save the export as CSV and pass it in directly (see [`examples/meta-bulk.csv`](examples/meta-bulk.csv)). Besides `Body`, `Title` and `Link Description`, the linter reads `Additional Body 1`–`4`, `Additional Title 1`–`4` and `Additional Link Description 1`–`4` (any number is accepted). Generic numbered columns such as `primary_text_2` and `headline_2` also work. Each option is checked separately, including its length, and findings name the column. Ads use `Ad Name` when a new ad has no `Ad ID`, and campaign-only or ad-set-only rows are skipped.

Comma, semicolon and tab delimiters are detected automatically. Use `--primary-column`, `--headline-column`, `--description-column` and `--id-column` for unusual headers.

**JSON.** A list of ad objects, an object with an `ads` list, or a single ad object. If a field holds a list (Meta lets you enter several text options), the first option is the main text and each remaining option is checked separately. JSON objects may also use the same additional-option column names as CSV.

**Plain text.** The whole file is treated as one ad's primary text. If it contains labelled lines, they are split into fields:

```text
Primary text: Thick, discolored toenails are stubborn. Our antifungal cream is made for nails.
Headline: Antifungal Nail Cream
Description: Free shipping $30+
```

Separate several ads in one text file with a line containing only `---`.

### Output formats

- `--format text` (default): human-readable, colored when writing to a terminal.
- `--format json`: full results with scores, lengths, limits and findings, for scripts.
- `--format csv`: one row per finding (clean ads get one row), easy to open in a spreadsheet.
- `--format markdown`: a summary table plus per-ad tables, handy for sharing with a copywriter.

Use `-o report.md` to write to a file.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | no findings at or above the failure level |
| 1 | findings at or above the failure level (errors by default), or an ad scored below `--min-score` |
| 2 | usage, input or config error |

`--strict` makes warnings fail too. `--fail-on info` fails on anything; `--fail-on never` always exits 0 so you can collect reports.

### Options

```text
--text TEXT               lint this primary text directly (repeatable)
--headline TEXT           headline to pair with --text
--description TEXT        description to pair with --text
--input-format csv|json|text   force the input type
--primary-column NAME     CSV column for primary text (also --headline-column, --description-column, --id-column)
--placement NAME          default | feed | carousel | reels | stories
--primary-max N           override the visible length for primary text (also --headline-max, --description-max)
--format text|json|csv|markdown
-o, --output FILE         write the report to a file
--ignore RULE             disable a rule (repeatable or comma-separated)
--allow PHRASE            never flag matches inside this phrase
--ban PHRASE              flag this phrase as custom-banned
--severity RULE=LEVEL     change a rule's severity (error, warning, info)
--emoji-threshold N       emoji count that triggers excess-emoji (default 4)
--caps-threshold N        ALL-CAPS words that trigger all-caps (default 2)
--hype-threshold N        hype words that trigger hype-stack (default 3)
--min-score N             fail if any ad scores below N
--fail-on LEVEL           error (default) | warning | info | never
--strict                  same as --fail-on warning
--sort input|score        order ads in the report
--show-clean              also list ads with no findings
--summary-only            print only the summary line
--no-color                disable colored output
--config FILE             config file to use
--no-config               ignore config files
--list-rules              list all rules
--list-placements         list placement presets
--version
```

### Config file

Put settings you always use in `.meta-ad-copy-lint.toml` or `.meta-ad-copy-lint.json` in the folder you run from, or in `[tool.meta-ad-copy-lint]` in `pyproject.toml`. Command-line options win over the config. See [`examples/meta-ad-copy-lint.toml`](examples/meta-ad-copy-lint.toml):

```toml
placement = "feed"
ignore = ["urgency"]
allow = ["Secure checkout"]
ban = ["game changer"]

[severity]
before-after = "info"
```

TOML config needs Python 3.11+ (or the `tomli` package); JSON config works on every supported version.

### Use in CI

Check a sheet of ad drafts on every pull request:

```yaml
- run: pip install git+https://github.com/camdenbentley/meta-ad-copy-lint.git
- run: meta-ad-copy-lint ads/drafts.csv --strict --format markdown -o ad-lint-report.md
```

### Library use

```python
from meta_ad_copy_lint.inputs import load_path
from meta_ad_copy_lint.lint import Options, lint

for result in lint(load_path("examples/ads.csv"), Options(placement="reels")):
    print(result.ad.id, result.score, [f.rule for f in result.findings])
```

## Scoring

Each ad starts at 100. Errors subtract 25, warnings 8 and info 3. Repeated hits of the same rule count at most three times, so one noisy rule cannot zero the score by itself. The score is a rough way to rank drafts, not a probability of approval.

## Limitations

- English only. Phrase lists are English.
- Text only. Images, video, overlays, targeting, landing pages and account history are outside its view, and landing-page claims are a common rejection cause.
- Pattern matching cannot understand context. "Are you struggling to find jeans that fit?" is fine but similar wording about a condition is not; review flags yourself.
- Meta changes its policies and placement specs. Check the sources below for the current rules.

## Sources

- Meta, [Privacy Violations and Personal Attributes](https://transparency.meta.com/policies/ad-standards/objectionable-content/privacy-violations-personal-attributes): ads "must not contain content that asserts or implies personal attributes", including health, age and financial status; "you/your" is allowed without a personal attribute.
- Meta, [Health and Wellness](https://transparency.meta.com/policies/ad-standards/restricted-goods-services/health-wellness/): 18+ targeting, statements of inferiority about appearance, claims to cure listed incurable diseases, clickbait in a health or weight-loss context, and when before-and-after depictions are allowed.
- Meta, [Profanity](https://transparency.meta.com/policies/ad-standards/objectionable-content/profanity/): profanity, and symbols or letters used to get around review.
- Meta, [Introduction to the Advertising Standards](https://transparency.meta.com/policies/ad-standards/).
- [Facebook Ad Character Limits for Text and Headlines](https://www.wittelsbach.ai/blog/facebook-ad-character-limits/): Meta's 125/40/25 recommendations and per-placement figures from the Ads Guide.
- [Meta Ads Character Limits (FB + IG), 2026 reference](https://adplus.com/tools/ad-specs-validator/meta-ads-character-limits): truncation on mobile and counting details.
- [Meta's personal attributes rule: why "Are you…?" ads get rejected](https://copy-forge-ai.com/meta-ads-personal-attributes): Meta's allowed and rejected examples.
- [Are Before-and-After Photos Allowed in Facebook Ads?](https://www.wittelsbach.ai/blog/are-before-and-after-photos-allowed-in-facebook-ads/)
- [Low-Quality Ad Content and Post-Click Experiences](https://www.jonloomer.com/low-quality-ad-content-and-post-click-experiences/) (Jon Loomer): clickbait, sensational language and engagement bait.

Some phrase ideas (hype words, risky claims, leftover chatbot text) are adapted from [product-copy-lint](https://github.com/camdenbentley/product-copy-lint).

## Development

```bash
pip install .
python -m unittest discover -s tests -v
```

## Contributing

Issues and pull requests are welcome: new phrase patterns, other languages, false positives you hit in real accounts, and placement specs with a source link. Please add a test for each new pattern, including an example that should **not** be flagged.

## License

[MIT](LICENSE) © 2026 Camden Bentley
