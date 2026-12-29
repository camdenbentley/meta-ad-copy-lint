"""Phrase and pattern lists used by the linter.

These are heuristics drawn from Meta's published Advertising Standards and from
common rejection reports. They are prompts for a human review, not rulings.
Patterns are regular expressions matched case-insensitively unless noted.
"""

# --- Personal attributes -------------------------------------------------
# Meta: ads "must not contain content that asserts or implies personal
# attributes" (health, age, finances, religion, ...). The classic trigger is a
# second-person question or statement about the reader's condition.

# Sensitive attributes grouped by kind. Used after "you/your" constructions.
HEALTH_TERMS = [
    r"fungus", r"fungal", r"athlete'?s foot", r"jock itch", r"ringworm", r"toenails?",
    r"acne", r"pimples?", r"breakouts?", r"eczema", r"psoriasis", r"rosacea", r"rashes?",
    r"dandruff", r"warts?", r"cold sores?", r"herpes", r"hemorrhoids?", r"varicose veins?",
    r"cellulite", r"stretch marks?", r"dark spots?", r"wrinkles?", r"fine lines",
    r"hair loss", r"bald(?:ing|ness)?", r"thinning hair", r"gray hair", r"grey hair",
    r"belly fat", r"belly", r"love handles", r"weight", r"overweight", r"obese", r"obesity",
    r"diabetes", r"diabetic", r"blood sugar", r"cholesterol", r"blood pressure",
    r"arthritis", r"joint pain", r"back pain", r"knee pain", r"neck pain", r"pain",
    r"inflammation", r"bloating", r"bloated", r"constipation", r"ibs", r"acid reflux",
    r"insomnia", r"can'?t sleep", r"sleep problems?", r"fatigue", r"tired all the time",
    r"anxiety", r"anxious", r"depress(?:ed|ion)", r"stress(?:ed)?", r"adhd",
    r"migraines?", r"headaches?", r"allergies", r"asthma", r"snoring", r"sleep apnea",
    r"menopause", r"hot flashes", r"pms", r"period pain", r"cramps", r"low testosterone",
    r"erectile dysfunction", r"\bed\b", r"libido", r"infertility", r"incontinence",
    r"yeast infections?", r"uti", r"gum disease", r"bad breath", r"yellow teeth",
    r"sweating", r"body odor", r"hyperhidrosis", r"dry skin", r"itchy skin", r"itching",
    r"tinnitus", r"hearing loss", r"vision loss", r"memory loss", r"brain fog",
    r"thyroid", r"cancer", r"hiv", r"addiction", r"addicted", r"alcoholism",
    r"condition", r"disease", r"illness", r"symptoms?", r"infection", r"disorder",
    r"disability", r"disabled", r"chronic", r"diagnos(?:ed|is)",
]
FINANCE_TERMS = [
    r"debt", r"in debt", r"broke", r"bankrupt", r"bankruptcy", r"bad credit", r"poor credit",
    r"struggling financially", r"behind on (?:your )?(?:bills|payments|rent|mortgage)",
    r"unemployed", r"foreclosure", r"collections",
]
IDENTITY_TERMS = [
    r"christian", r"muslim", r"jewish", r"buddhist", r"hindu", r"catholic", r"atheist",
    r"gay", r"lesbian", r"bisexual", r"transgender", r"queer", r"single", r"divorced",
    r"pregnant", r"veteran", r"immigrant", r"unemployed", r"retired",
]
AGE_TERMS = [
    r"over \d{2}", r"under \d{2}", r"\d{2}\+?", r"\d{2} years old", r"old", r"older",
    r"aging", r"ageing", r"getting older", r"senior", r"middle[- ]aged",
]

SENSITIVE_TERMS = HEALTH_TERMS + FINANCE_TERMS + IDENTITY_TERMS

# (regex, hint). Each is a strong personal-attribute signal on its own.
PERSONAL_ATTRIBUTE_PATTERNS = [
    (r"\b(?:are|were) you (?:still )?(?:struggling|suffering|dealing|battling|living|coping)\b",
     "rewrite as a statement about the product, e.g. 'Relief for dry, itchy skin'"),
    (r"\bdo you (?:still )?(?:suffer|struggle|have trouble|have problems?)\b",
     "describe the product instead of asking about the reader's condition"),
    (r"\b(?:struggling|suffering|dealing|battling) with\b",
     "drop the 'struggling with' framing; name what the product does"),
    (r"\btired of (?:being|feeling|your|the|looking|dealing|hiding)\b",
     "avoid implying the reader has a problem; describe the benefit"),
    (r"\b(?:sick|fed up) of (?:being|feeling|your|dealing|hiding)\b",
     "avoid implying the reader has a problem; describe the benefit"),
    (r"\b(?:embarrassed|ashamed|self[- ]conscious|insecure) (?:about|by|of) (?:your|their)\b",
     "negative self-perception framing; describe the product benefit instead"),
    (r"\b(?:meet|for|calling all) other (?:seniors|moms|dads|diabetics|christians|singles|veterans|people)\b",
     "'other X' implies the reader is an X; say 'for seniors' or name the product"),
    (r"\b(?:is|are) your (?:skin|nails?|feet|foot|hair|body|face|scalp|gut|joints?|knees?|back)\b",
     "asking about the reader's body implies a condition; describe the product"),
    (r"\b(?:your|you have|you've got|you suffer from) (?:a |an )?(?:" + "|".join(HEALTH_TERMS) + r")\b",
     "links 'you/your' to a health condition; talk about the product, not the reader"),
    (r"\b(?:are|were) you (?:" + "|".join(SENSITIVE_TERMS + AGE_TERMS) + r")\b",
     "asks about a personal attribute; make it a statement about the offer"),
    (r"\b(?:are you|do you) (?:in debt|broke|bankrupt|struggling financially|behind on)\b",
     "implies knowledge of the reader's finances"),
    (r"\b(?:you|your) (?:debt|bad credit|poor credit|finances)\b",
     "implies knowledge of the reader's finances"),
    (r"\b(?:depression|anxiety|debt|diabetes|acne|pain|stress|insomnia) (?:getting|bringing|weighing) you down\b",
     "Meta's own rejected example pattern ('Depression getting you down?')"),
]

# Softer signals: second-person questions about appearance or feelings.
PERSONAL_ATTRIBUTE_SOFT_PATTERNS = [
    (r"\b(?:do|does) your \w+ (?:look|feel|smell|itch|hurt|ache)\b",
     "may imply a condition of the reader; consider describing the product"),
    (r"\b(?:hate|unhappy with|not happy with|don'?t like|dislike) (?:your|the way you)\b",
     "negative framing about the reader; focus on the product"),
    (r"\blook(?:ing)? (?:older|younger) than you\b",
     "age-related appearance framing aimed at the reader"),
    (r"\bready to (?:upgrade|change|transform) your (?:skin|body|look)\b",
     "Meta lists 'Ready to upgrade your skin to look younger?' as not allowed"),
]

# --- Health and wellness claims ------------------------------------------
INCURABLE_DISEASES = [
    "diabetes", "herpes", "thyroid", "psoriasis", "ebola", "cancer", "autism",
    "alzheimer'?s", "parkinson'?s", "als", "amyotrophic lateral sclerosis", "hiv",
]

HEALTH_CLAIM_PATTERNS = [
    (r"\b(?:cure[sd]?|curing|heal(?:s|ed|ing)?|eliminate[sd]?)\b[^.!?\n]{0,40}\b(?:"
     + "|".join(INCURABLE_DISEASES) + r")\b",
     "error", "Meta prohibits claims to cure, heal or eliminate listed incurable diseases"),
    (r"\b(?:" + "|".join(INCURABLE_DISEASES)
     + r")\b[^.!?\n]{0,30}\b(?:cure[sd]?|gone forever|eliminated)\b",
     "error", "Meta prohibits claims to cure, heal or eliminate listed incurable diseases"),
    (r"\b(?:cure[sd]?|curing)\b", "warning",
     "'cure' is a treatment claim; say what the product helps with and keep proof on file"),
    (r"\bmiracle\b", "warning", "miracle claims read as exaggerated health promises"),
    (r"\bclinically proven\b", "warning", "only keep with a cited study"),
    (r"\bdoctor[- ]recommended\b", "warning", "only keep with documented endorsements"),
    (r"\bfda[- ]approved\b", "warning", "only keep if literally true for this product"),
    (r"\b(?:100%|completely|totally) safe\b", "warning", "absolute safety claims are hard to defend"),
    (r"\bno side effects\b", "warning", "absolute safety claims are hard to defend"),
    (r"\bguarantee[sd]? (?:results|to work)\b", "warning", "guaranteed outcomes are treated as exaggerated claims"),
    (r"\b(?:reverse[sd]?|reversing) (?:aging|ageing|diabetes|hair loss|gray hair|grey hair)\b", "warning",
     "reversal claims are unrealistic-outcome claims"),
    (r"\bdetox(?:es|ify|ifies)?\b", "info", "vague health claim; describe what it does"),
    (r"\b(?:boosts?|strengthens?) (?:your )?immun(?:e|ity)\b", "info", "immunity claims need substantiation"),
    (r"\b(?:treat(?:s|ed|ing)?(?!\s+(?:yourself|yourselves))|prevents?|heals?)\b", "info", "treatment/prevention wording may get extra health review"),
]

# Weight loss: outcome + timeframe promises and appearance attacks.
WEIGHT_LOSS_PATTERNS = [
    (r"\b(?:lose|drop|shed|burn|melt)\b[^.!?\n]{0,20}\b\d+\s*(?:lbs?|pounds|kg|kilos|kilograms|inches)\b",
     "warning", "specific weight-loss outcomes are clickbait-style claims unless qualified"),
    (r"\b\d+\s*(?:lbs?|pounds|kg|kilos)\b[^.!?\n]{0,20}\bin\b[^.!?\n]{0,12}\b(?:\d+|a|one|two|three)\s*(?:days?|weeks?|months?)\b",
     "warning", "promises of results within a set timeframe are restricted for weight-loss ads"),
    (r"\b(?:lose|burn|melt) (?:weight|fat|belly fat)\b[^.!?\n]{0,15}\b(?:fast|quickly|overnight|in days)\b",
     "warning", "fast weight-loss promises are restricted"),
    (r"\b(?:fat|ugly|flabby|gross|disgusting|hideous|embarrassing)\s+(?:belly|stomach|thighs|arms|body|gut|rolls|skin|feet|toes|nails)\b",
     "warning", "statements of inferiority about appearance are not allowed for health/weight/cosmetic ads"),
    (r"\b(?:belly|stomach|thighs|arms|gut) (?:fat )?(?:is|looks) (?:gross|disgusting|ugly)\b",
     "warning", "statements of inferiority about appearance are not allowed"),
]

BEFORE_AFTER_PATTERNS = [
    (r"\bbefore\s*(?:and|&|/)\s*after\b", "before/after framing gets extra scrutiny in health, skin and weight ads"),
    (r"\bbefore\s*(?:/|->|\u2192|vs\.?)\s*after\b", "before/after framing gets extra scrutiny"),
    (r"\bresults? in (?:just )?\d+ (?:days?|hours?|weeks?)\b", "timeframe result promises need qualifiers"),
    (r"\bsee (?:the )?results? in\b", "timeframe result promises need qualifiers"),
]

# --- Sensational / clickbait / engagement bait ---------------------------
SENSATIONAL_PHRASES = [
    ("you won't believe", "state the actual benefit"),
    ("you wont believe", "state the actual benefit"),
    ("doctors hate", "drop the clickbait hook"),
    ("one weird trick", "drop the clickbait hook"),
    ("this one trick", "drop the clickbait hook"),
    ("shocking", "use a concrete claim"),
    ("mind-blowing", "use a concrete claim"),
    ("mind blowing", "use a concrete claim"),
    ("insane deal", "state the offer plainly"),
    ("what happens next", "say what the offer is"),
    ("the secret", "say what it is"),
    ("they don't want you to know", "drop the conspiracy framing"),
    ("this is not a drill", "drop the urgency gimmick"),
    ("gone wrong", "drop the clickbait hook"),
    ("jaw-dropping", "use a concrete claim"),
    ("unbelievable", "use a concrete claim"),
    ("life-changing", "say what changes"),
    ("life changing", "say what changes"),
]

ENGAGEMENT_BAIT_PATTERNS = [
    (r"\bclick here\b", "'click here' adds nothing; use the CTA button or name the action"),
    (r"\b(?:like|share|comment|love|react) if\b", "engagement bait: asking for reactions"),
    (r"\bshare (?:this|with) (?:a friend|someone|your friends)\b", "engagement bait: asking for shares"),
    (r"\btag (?:a|your) (?:friend|someone|bestie)\b", "engagement bait: asking for tags"),
    (r"\bcomment [\"\u201c']?(?:yes|done|me|want)[\"\u201d']?\b", "engagement bait: asking for comments"),
    (r"\bdrop a (?:comment|like|heart|\W)\b", "engagement bait: asking for comments"),
    (r"\bdouble tap if\b", "engagement bait"),
    (r"\btype [\"\u201c']?yes[\"\u201d']?\b", "engagement bait"),
]

URGENCY_PATTERNS = [
    (r"\b(?:hurry|act now|last chance|ending soon|only \d+ left|selling out fast|almost gone)\b",
     "urgency is fine if true; fake scarcity hurts trust and ad quality"),
]

# --- Leftovers and placeholders ------------------------------------------
PLACEHOLDER_PATTERNS = [
    r"\{\{[^}]*\}\}", r"\{\w+\}", r"\[(?:insert|product|brand|name|your)[^\]]*\]",
    r"\blorem ipsum\b", r"\btodo\b", r"\btbd\b", r"\bxxx+\b", r"\bplaceholder\b",
    r"\bas an ai\b", r"\bhere(?:'s| is) (?:a|the|your) (?:ad|copy|caption)\b",
    r"\bsure! here\b", r"\bcertainly!", r"\bi hope this helps\b",
]

# Hype adjectives: fine alone, noisy when stacked. Adapted from product-copy-lint.
HYPE_WORDS = [
    "amazing", "incredible", "stunning", "ultimate", "premium", "luxurious", "remarkable",
    "fantastic", "perfect", "best", "unbeatable", "superior", "awesome", "flawless",
    "revolutionary", "exclusive", "insane", "crazy", "epic",
]

PROFANITY = [
    "fuck", "fucking", "shit", "bullshit", "bitch", "asshole", "bastard", "damn", "crap", "wtf",
]

# Common acronyms that are fine in caps.
CAPS_ALLOWLIST = {
    "USA", "SPF", "FDA", "UV", "UVA", "UVB", "CBD", "DTC", "UGC", "DIY", "VIP", "CEO", "FAQ",
    "BOGO", "COD", "USB", "LED", "XL", "XXL", "NEW", "FREE", "SALE", "OFF", "COD", "UK", "EU",
    "PH", "DNA", "OMG", "ETA", "RSVP", "PDF", "APP", "TV", "HD", "AM", "PM", "EST", "PST",
    "COD", "COD", "AI", "OK", "COD", "COD",
}
