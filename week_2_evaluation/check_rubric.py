import re
import pandas as pd

# ── Load data ──
df = pd.read_csv("Assignment_01_product_dataset - Assignment_01_product_dataset.csv")
results_df = pd.read_excel("assignment_01.xlsx")


# ── Helpers ──

def split_sentences(text):
    """Split on sentence-ending punctuation followed by space or end of string."""
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())
    return [s for s in sentences if s]


def count_words(text):
    return len(text.split())


def normalize_text(text):
    """Normalize unicode hyphens, dashes, quotes, spaces to ASCII equivalents."""
    replacements = {
        "\u2011": "-",  # non-breaking hyphen
        "\u2010": "-",  # hyphen
        "\u2012": "-",  # figure dash
        "\u2013": "-",  # en dash
        "\u2014": "-",  # em dash
        "\u2018": "'",  # left single quote
        "\u2019": "'",  # right single quote
        "\u201c": '"',  # left double quote
        "\u201d": '"',  # right double quote
        "\u2033": '"',  # double prime (″)
        "\u00a0": " ",  # non-breaking space
        "\u202f": " ",  # narrow no-break space
        "\u2009": " ",  # thin space
        "\u200a": " ",  # hair space
        "\u00d7": "x",  # multiplication sign ×
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    # collapse multiple spaces into one
    text = re.sub(r' +', ' ', text)
    return text


def get_source_text(row):
    """Return combined source text, normalized, for substring matching."""
    return normalize_text(" ".join([
        str(row["product_name"]),
        str(row["Product_attribute_list"]),
        str(row["material"]),
        str(row["warranty"]),
    ]))


# ═══════════════════════════════════════════
# FLUENCY
# ═══════════════════════════════════════════

def check_fluency(description, source_text):
    violations = []
    sentences = split_sentences(description)

    for s in sentences:
        wc = count_words(s)
        if wc > 20:
            violations.append(f"Sentence > 20 words ({wc}w): \"{s}\"")

    brackets = re.findall(r'\[.*?\]|\(.*?\)', description)
    for b in brackets:
        if b.lower() not in source_text.lower():
            violations.append(f"Bracket found: {b}")

    return violations


def score_fluency(violations):
    if len(violations) == 0:
        return "good"
    rule_types = set()
    for v in violations:
        if "20 words" in v:
            rule_types.add("long_sentence")
        elif "Bracket" in v:
            rule_types.add("bracket")
    if len(rule_types) >= 2 or len(violations) > 1:
        return "bad"
    return "ok"


# ═══════════════════════════════════════════
# GRAMMAR
# ═══════════════════════════════════════════

def check_grammar(description, source_text):
    """Check capitalization: mid-sentence caps must come from source columns."""
    violations = []
    desc_normalized = normalize_text(description)
    source_lower = source_text.lower()
    sentences = split_sentences(desc_normalized)
    for s in sentences:
        words = s.split()
        for word in words[1:]:
            # strip trailing punctuation only, keep internal hyphens/slashes/dots
            clean = word.rstrip(".,;:!?\"')")
            if not clean:
                continue
            # check if first alpha char is uppercase
            first_alpha = next((c for c in clean if c.isalpha()), None)
            if first_alpha is None:
                continue
            if not first_alpha.isupper():
                continue
            # strip possessive 's before matching
            match_word = re.sub(r"'s$", "", clean)
            if match_word.lower() in source_lower:
                continue
            # try with space at digit-letter boundaries: "30W" → "30 W", "5TB" → "5 TB"
            spaced = re.sub(r'(\d)([a-zA-Z])', r'\1 \2', match_word)
            if spaced != match_word and spaced.lower() in source_lower:
                continue
            violations.append(f"Unexpected capitalization: \"{word}\" in \"{s[:80]}\"")
    return violations


def score_grammar(violations):
    if len(violations) == 0:
        return "good"
    if len(violations) == 1:
        return "ok"
    return "bad"


# ═══════════════════════════════════════════
# TONE
# ═══════════════════════════════════════════

def check_tone(description, source_text):
    violations = []
    source_lower = source_text.lower()

    extra_excl = description.count("!") - source_text.count("!")
    if extra_excl > 0:
        violations.append(f"Exclamation mark(s): {extra_excl} not from source")

    extra_q = description.count("?") - source_text.count("?")
    if extra_q > 0:
        violations.append(f"Question mark(s): {extra_q} not from source")

    # ALL CAPS words — check against source_text as substring
    for w in re.findall(r'\b[A-Z]{2,}\b', normalize_text(description)):
        if w.lower() not in source_lower:
            violations.append(f"ALL CAPS not from source: \"{w}\"")

    return violations


def score_tone(violations):
    if len(violations) == 0:
        return "good"
    if len(violations) == 1:
        return "ok"
    return "bad"


# ═══════════════════════════════════════════
# LENGTH
# ═══════════════════════════════════════════

def check_length(description):
    violations = []
    total_words = count_words(description)
    sentences = split_sentences(description)

    for s in sentences:
        wc = count_words(s)
        if wc < 3:
            violations.append(f"Sentence < 3 words ({wc}w): \"{s}\"")
        if wc > 20:
            violations.append(f"Sentence > 20 words ({wc}w): \"{s}\"")

    return violations, total_words


def score_length(violations, total_words):
    if total_words > 150 or total_words < 30:
        return "fail"
    if 30 <= total_words <= 39 or 111 <= total_words <= 150:
        return "bad"
    if 40 <= total_words <= 49 or 91 <= total_words <= 110:
        return "bad" if len(violations) > 0 else "ok"
    # 50-90 range
    return "good" if len(violations) == 0 else "ok"


# ═══════════════════════════════════════════
# GROUNDING (exact term matching only)
# ═══════════════════════════════════════════

def check_grounding(description, row):
    """Check that materials, warranty, and product name appear verbatim."""
    violations = []
    desc_lower = normalize_text(description).lower()

    # Check materials — split on comma AND ampersand
    materials = normalize_text(str(row["material"])).lower()
    material_parts = re.split(r'[,&]', materials)
    for mat in material_parts:
        mat = mat.strip()
        if mat and mat not in desc_lower:
            violations.append(f"Material not mentioned: \"{mat}\"")

    # Check warranty — also try "&" ↔ "and" equivalence
    warranty = normalize_text(str(row["warranty"])).lower()
    warranty_alt = warranty.replace("&", "and")
    if warranty and warranty not in desc_lower and warranty_alt not in desc_lower:
        violations.append(f"Warranty not mentioned: \"{row['warranty']}\"")

    # Check product name — also try collapsing digit-unit spaces ("5 TB" ↔ "5TB")
    name = normalize_text(str(row["product_name"])).lower()
    name_collapsed = re.sub(r'(\d) ([a-z])', r'\1\2', name)
    desc_collapsed = re.sub(r'(\d) ([a-z])', r'\1\2', desc_lower)
    if name not in desc_lower and name_collapsed not in desc_collapsed:
        violations.append(f"Product name not mentioned: \"{row['product_name']}\"")

    return violations


# ═══════════════════════════════════════════
# RUN ALL CHECKS
# ═══════════════════════════════════════════

all_results = []

for idx, res_row in results_df.iterrows():
    desc = res_row["generated_description"]
    src_row = df.loc[df["product_name"] == res_row["product_name"]].iloc[0]
    source_text = get_source_text(src_row)

    fluency_v = check_fluency(desc, source_text)
    grammar_v = check_grammar(desc, source_text)
    tone_v = check_tone(desc, source_text)
    length_v, total_words = check_length(desc)
    grounding_v = check_grounding(desc, src_row)

    all_results.append({
        "product_name": res_row["product_name"],
        "total_words": total_words,
        "fluency_violations": fluency_v,
        "fluency_score": score_fluency(fluency_v),
        "grammar_violations": grammar_v,
        "grammar_score": score_grammar(grammar_v),
        "tone_violations": tone_v,
        "tone_score": score_tone(tone_v),
        "length_violations": length_v,
        "length_score": score_length(length_v, total_words),
        "grounding_violations": grounding_v,
    })

eval_df = pd.DataFrame(all_results)

# Print summary
print("=== AUTOMATED SCORES ===\n")
for col in ["fluency_score", "grammar_score", "tone_score", "length_score"]:
    print(f"{col}: {eval_df[col].value_counts().to_dict()}")

# Print detailed violations
print("\n=== DETAILED VIOLATIONS ===\n")
violation_cols = ["fluency_violations", "grammar_violations", "tone_violations",
                  "length_violations", "grounding_violations"]

for _, row in eval_df.iterrows():
    has_any = any(len(row[col]) > 0 for col in violation_cols)
    if has_any:
        print(f"--- {row['product_name']} (words: {row['total_words']}) ---")
        for col in violation_cols:
            if row[col]:
                label = col.replace("_violations", "").upper()
                for v in row[col]:
                    print(f"  [{label}] {v}")
        print()
