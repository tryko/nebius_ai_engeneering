# Assignment Study Guide — Questions & Answers

---

## Task 2 — Setup, API Client & Generation Pipeline

### Q1: Why do we create two API clients (sync and async)? When would you use each?

**Answer:** We create a sync `OpenAI` client and an async `AsyncOpenAI` client. The async client is used in Task 2 for parallel generation of all 50 product descriptions via `asyncio.gather` — much faster when you need bulk output. The sync client is used later in Task 4 experiments and the judge model, where sequential calls are simpler to debug and give clean per-request latency measurements. You choose async when throughput matters, sync when simplicity and isolation matter.

---

### Q2: What does `asyncio.gather(*tasks)` do? How would the code behave differently if you replaced it with a for loop that awaits each task one at a time?

**Answer:** `asyncio.gather(*tasks)` takes a list of coroutines and runs them **concurrently** — all 50 API requests are fired at roughly the same time, and results are collected as they come back. Total time ≈ slowest single request. If you replaced it with `for task in tasks: result = await task`, each request would wait for the previous one to finish before starting. Total time ≈ sum of all 50 requests. For 50 calls at ~1s each, that's ~1s vs ~50s.

---

### Q3: Why is the system prompt structured to mirror the evaluation rubric? What problem does this solve?

**Answer:** The prompt encodes the exact evaluation criteria (Fluency, Grammar, Tone, Length, Grounding) directly into the generation instructions. This way the model knows the rules it will be scored against. Each section mirrors a rubric dimension. The "automatic failure" section at the end acts as go/no-go hard constraints — deal-breakers the model must avoid. This alignment between generation instructions and evaluation criteria reduces the chance of the model producing output that looks good but fails on specific rubric points.

---

### Q4: Walk through the cost calculation line by line. Why are input and output tokens priced differently?

**Answer:**
```python
input_cost  = (input_tokens  * COST_PER_1M_INPUT)  / 1_000_000  # e.g., 300 tokens * $0.03 / 1M
output_cost = (output_tokens * COST_PER_1M_OUTPUT) / 1_000_000  # e.g., 100 tokens * $0.09 / 1M
cost_usd    = input_cost + output_cost
```
Pricing is per-million tokens, so we divide by 1,000,000. Input and output have different rates ($0.03 vs $0.09) because output tokens are more expensive to generate — the model must run autoregressive inference for each output token, while input tokens are processed in a single forward pass.

---

### Q5: What is the structure of the object returned by `client.chat.completions.create()`?

**Answer:** The response object has:
- `response.choices[0].message.content` — the generated text (string)
- `response.usage.prompt_tokens` — number of input tokens consumed
- `response.usage.completion_tokens` — number of output tokens generated
- `response.choices` is a list because the API can return multiple completions (we use index 0 for the first/only one)

---

### Q6: What does the `if os.path.exists("assignment_01.xlsx")` guard do, and why is it important?

**Answer:** It checks if results already exist on disk. If yes, it loads them instead of re-generating. This is important because: (1) LLM outputs are non-deterministic — re-running would produce different descriptions, making evaluation inconsistent; (2) it avoids unnecessary API costs; (3) it preserves the original outputs that were manually evaluated in Task 3.

---

---

## Task 3 — Manual (Human) Evaluation

### Q1: Why is `normalize_text()` needed? What would go wrong without it?

**Answer:** It converts unicode characters (em dashes, smart quotes, non-breaking spaces) to ASCII equivalents. Without it, string comparisons between the LLM output and source data would fail on character mismatches — e.g., `"USB‑C"` (unicode non-breaking hyphen `\u2011`) vs `"USB-C"` (ASCII hyphen) would look different to Python, causing false positive violations in the tone and fluency checks.

---

### Q2: Why does `get_source_text()` combine all four product fields into one string? How is this used downstream?

**Answer:** It creates a single normalized reference string from `product_name`, `Product_attribute_list`, `material`, and `warranty`. This combined string is passed to `check_fluency()` (to check if brackets come from the source) and `check_tone()` (to check if exclamation marks, question marks, and ALL CAPS words come from the source). Instead of checking against each field separately, one combined string simplifies all the substring matching.

---

### Q3: `check_fluency` finds brackets — but why does it compare against `source_text` before flagging? Why not flag all brackets?

**Answer:** Some products legitimately have parenthetical or bracketed content in their source data. Flagging all brackets would create false positives for content the model correctly reproduced from the source. By checking `if b.lower() not in source_text.lower()`, we only flag brackets the LLM invented — not ones that come from the original product information.

---

### Q4: In `check_tone`, why does it subtract `source_text.count("!")` from `description.count("!")`? What edge case does this handle?

**Answer:** If the source data itself contains an exclamation mark, the model is correctly reproducing it — not adding excitement. The subtraction `extra_excl = description.count("!") - source_text.count("!")` means we only count exclamation marks the LLM added beyond what was already in the source. Edge case: a product name or attribute that contains "!" would otherwise be flagged as a tone violation.

---

### Q5: The ALL CAPS check uses `re.findall(r'\b[A-Z]{2,}\b', ...)`. What does `{2,}` mean, and why not `{1,}`?

**Answer:** `{2,}` means "2 or more consecutive uppercase letters." `{1,}` would match single capital letters like "I", "A", or any word-initial capital, flooding the results with false positives. We only care about words written in ALL CAPS (like "AMAZING" or "BUY") — these need at least 2 characters. Note: there's also a second filter (`if w.lower() not in source_lower`) that additionally excludes ALL CAPS words that come from the source data (like "USB" or "HEPA").

---

### Q6: Walk through `score_length` for a description with 45 words and 1 sentence violation. What score does it get and why?

**Answer:** Following the code step by step:
1. `total_words = 45` → not `>150` or `<30` → skip "fail"
2. Not in `30-39` or `111-150` range → skip first "bad"
3. `40 <= 45 <= 49` → **yes**, enter this branch. `len(violations) > 0` (we have 1) → returns **"bad"**

If there were 0 violations, it would return "ok" (in the acceptable-but-not-ideal zone). If the word count were 50-90 with 0 violations, it would return "good".

---

### Q7: Why is `score_length` more complex than `score_fluency`?

**Answer:** `score_fluency` depends on one input (violation count) with a simple 3-tier mapping: 0 = good, 1 = ok, 2+ = bad. `score_length` depends on **two independent inputs** — total word count AND per-sentence violations — creating a matrix of outcomes. It has hard fail boundaries (>150 or <30 words) that override everything, graduated word-count zones (30-39, 40-49, 50-90, 91-110, 111-150), and within some zones the sentence violations can further downgrade the score. This complexity reflects that length is a more nuanced quality dimension.

---

### Q8: The pass/fail logic has two conditions: `total < 7` OR `grounding_bad`. Why is grounding singled out as a separate fail trigger?

**Answer:** A product description could score "good" (2 points) on fluency, grammar, tone, and length (total = 8, above the threshold of 7) but still contain fabricated claims. From a business perspective, a well-written description that lies about the product is worse than a clumsy but accurate one. Grounding failures are deal-breakers regardless of overall quality — this is the go/no-go logic. The code: `pass_fail = "fail" if total < 7 or grounding_bad else "pass"`.

---

### Q9: 8/10 products failed, almost all on grounding. What does this tell you about the model's behavior?

**Answer:** The model handles style and format well — fluency, grammar, and tone scores are almost all "good." But it struggles with factual faithfulness. Common grounding failures include: fabricating plausible-sounding claims ("keeps drinks hot or cold for hours"), changing warranty wording ("1-year limited warranty" → "for 1 year"), and inferring capabilities not in the source ("designed to withstand the toughest conditions"). This is a fundamental LLM behavior (hallucination) that simple regex/heuristic checks can't catch — which motivates Tasks 5-6 introducing an LLM judge.

---

---

## Task 4 — Improvement Cycle

### Q1: In Task 2, generation used `async_client` with `asyncio.gather`. Here, `generate_and_evaluate()` uses a sync client with a sequential for loop. Why the switch? What's the trade-off?

**Answer:** The Task 2 baseline used async/gather for speed (all 50 requests in parallel). Task 4's `generate_and_evaluate()` deliberately switched to a sync sequential loop because: (1) simpler to debug when iterating on prompt experiments, (2) gives clean isolated per-request latency measurements — since the call blocks, `time.time()` before and after gives exact wall-clock time for that one request, (3) easier to add progress printing (`[1/50]`, `[2/50]`, ...). The trade-off is speed: 50 sequential calls take ~50x longer than parallel, but for experimentation, clarity beats throughput.

---

### Q2: Walk through the exact messages array when `few_shot_examples` has 2 examples. How many messages total? What role does each have?

**Answer:** 6 messages total:
1. `{"role": "system", "content": system_prompt}` — sets the rules
2. `{"role": "user", "content": few_shot_user_1}` — example product input
3. `{"role": "assistant", "content": few_shot_assistant_1}` — gold-standard description
4. `{"role": "user", "content": few_shot_user_2}` — second example input
5. `{"role": "assistant", "content": few_shot_assistant_2}` — second gold-standard description
6. `{"role": "user", "content": actual_product}` — the real product to describe

The few-shot pairs teach by example — the model sees what "correct" looks like before generating. If a few-shot assistant response contained bullet points contradicting the system prompt's "no lists" rule, the model faces conflicting signals. In practice, few-shot examples tend to have strong influence on output format, so they could override the system prompt — which is why your few-shot examples must follow the same rules.

---

### Q3: `generate_and_evaluate()` does generation and evaluation together. Why combine them in one function rather than keeping them separate?

**Answer:** The function runs generation in a first loop (collecting all results into `res_df`), then runs evaluation in a second pass over that DataFrame. Bundling them in one function creates a clean single entry point for each experiment — call once, get back a complete DataFrame with both descriptions and scores. This makes it easy to run `generate_and_evaluate(PROMPT_V2, ...)` for Experiment A and `generate_and_evaluate(PROMPT_V2, ..., few_shot_examples=...)` for Experiment B with identical evaluation logic. Without this, you'd need to manually wire up generation → save → load → evaluate for every experiment.

---

### Q4: The original prompt said "Do not invent features." The V2 prompt adds "Do NOT infer what a product can do beyond what the attributes say." What's the difference? Give a concrete example.

**Answer:** "Inventing" = adding something completely fabricated (e.g., claiming a product has Bluetooth when the source never mentions wireless anything). "Inferring" = logically deriving something plausible from the source but not stated. Concrete example: the source says "7-in-1 multicooker" and the model writes "use it for pressure cooking, slow cooking, rice cooking, sautéing..." — these are reasonable guesses about what the 7 modes are, so the model isn't "inventing" (multicookers do have those modes), but it's "inferring" beyond what the source states. The V1 prompt misses this; the V2 prompt catches it with the explicit instruction to just write "7-in-1 multicooker" and stop.

---

### Q5: Experiment B produced 0 automated violations but average word count dropped from 75.5 to 45.5. Why would few-shot examples cause shorter outputs? Is this a problem?

**Answer:** The two few-shot example descriptions were relatively short (~41-49 words). The model calibrates its output length to match the examples it sees — this is a well-known property of few-shot prompting. The "0 automated violations" means 0 out of 50 products had violations flagged by the check functions (brackets, exclamation marks, ALL CAPS, sentence-length issues). However, 4 products got "bad" length **scores** because their word counts fell below the threshold (30-39 word range). Whether this is a problem depends on priorities: if grounding accuracy matters more than hitting the 50-90 word target, it's a net win. The trade-off could be improved by using longer few-shot examples.

---

### Q6: The few-shot examples use products NOT in the dataset (Sony WH-1000XM5, Dell XPS 13). Why is this important?

**Answer:** Using dataset products would contaminate the evaluation. If the model sees a gold-standard description for "Apple iPhone 15 Pro" as a few-shot example and then must generate a description for that same product, you can't tell whether the output reflects learning the format or memorizing the specific answer. Using external products (Sony headphones, Dell laptop) teaches style and structure without leaking test data — the model learns HOW to write, not WHAT to write for specific products.

---

### Q7: `summarize_experiment()` counts good/ok/bad across fluency, tone, and length — but not grounding. Why is grounding missing?

**Answer:** Grounding can't be checked with simple heuristics. Fluency checks for brackets (regex), tone checks for exclamation marks and ALL CAPS (string counting + regex), length checks word and sentence counts — all deterministic pattern matching. Grounding requires **semantic comparison**: does the description's meaning match the source data? Is "durable construction" a faithful representation of "rugged polycarbonate" or a fabricated claim? This can't be solved with regex. That's exactly why Task 5 introduces an LLM judge — you need a model to evaluate another model's factual faithfulness.

---

### Q8: Experiment B has more "bad" scores (4) than the baseline (3), yet it's considered the better experiment. How?

**Answer:** The 4 bad scores in Experiment B come from **length** — descriptions averaged 45.5 words, pushing some below the 50-word "good" threshold. But the critical metric is grounding: manual evaluation showed the baseline had **8 grounding failures** out of 10 products, while Experiment B (few-shot) had only **2**. Since grounding was identified in Task 3 as the primary failure mode and an automatic fail trigger, reducing grounding failures from 8 to 2 far outweighs gaining a few more "bad" length scores. The trade-off: slightly worse length scores but dramatically better factual accuracy.

---

### Q9: Experiment B costs more per product ($0.00003197 vs $0.00002456). The model is the same. Where is the extra cost coming from?

**Answer:** The few-shot examples add extra tokens to every prompt. Without few-shot: the messages array has 2 messages (system + user). With 2 few-shot examples: 6 messages (system + user1 + assistant1 + user2 + assistant2 + user). Those 4 extra messages add ~300 input tokens per request, all billed at $0.03/1M. The specific lines causing this:
```python
if few_shot_examples:
    for ex in few_shot_examples:
        messages.append({"role": "user", "content": ex["user"]})
        messages.append({"role": "assistant", "content": ex["assistant"]})
```
More input tokens → higher `input_cost` → higher `cost_usd` per product.

---

---

## Task 5 — Create a Judge Model

### Q1: Why was Qwen3-30B chosen over Gemma-2-9b-it for the judge?

**Answer:** The assignment suggests starting with Gemma-2-9b-it (the model not used for generation). However, the judge needs to apply a multi-criteria rubric, reason about grounding against source data, and produce structured JSON output. A 9B model may struggle with this complexity — especially grounding checks that require semantic comparison between generated text and source fields. The 30B "Thinking" model provides stronger reasoning capabilities for reliable, nuanced evaluation. Additionally, since this is a different model from the generator (Meta-Llama-3.1-8B), there's no risk of a model judging its own outputs.

---

### Q2: Why does the schema place `explanation` before `verdict` in `CriterionEvaluation`?

**Answer:** LLMs generate tokens left-to-right. If `verdict` came first, the model would commit to a score immediately, then rationalize it — anchoring bias. By forcing `explanation` first, the model must analyze the evidence before committing to a verdict. This creates a chain-of-thought effect: reasoning leads to conclusion, not the other way around. Similar to how a human grader writes notes before assigning a grade. The schema enforces this ordering:
```python
class CriterionEvaluation(BaseModel):
    explanation: str = Field(...)  # forced first
    verdict: Rating = Field(...)   # comes after reasoning
```

---

### Q3: `Rating` inherits from both `str` and `Enum`. Why both? Why not just `Enum`?

**Answer:** `str` makes the enum values JSON-serializable as plain strings (`"good"`, `"ok"`, `"bad"`) rather than enum references. When Pydantic serializes the model to JSON (for the API's `json_schema` response format), the values appear as simple strings that the LLM can output directly. Without `str`, the JSON schema would use integer indices or require custom serialization. The pattern:
```python
class Rating(str, Enum):
    good = "good"
    ok = "ok"
    bad = "bad"
```

---

### Q4: Walk through how `response_format` with `json_schema` works. What does `strict: True` do? What does `JudgeResponse.model_json_schema()` produce?

**Answer:** `response_format={"type": "json_schema", "json_schema": {...}}` tells the API to constrain the model's output to valid JSON matching the provided schema. `strict: True` means the model MUST produce output that exactly matches the schema — no extra fields, no missing fields, correct types. `JudgeResponse.model_json_schema()` is a Pydantic method that auto-generates the JSON Schema from the Python class definition — it produces a schema with 5 required properties (fluency, grammar, tone, length, grounding), each being an object with `explanation` (string) and `verdict` (enum of "good"/"ok"/"bad"). The key code:
```python
response_format={
    "type": "json_schema",
    "json_schema": {
        "name": "judge_response",
        "strict": True,
        "schema": JudgeResponse.model_json_schema(),
    },
},
```

---

### Q5: `judge_product()` returns three values: `parsed, latency_ms, raw_content`. Why return both `parsed` and `raw_content`?

**Answer:** `parsed` is the structured `JudgeResponse` Pydantic object — easy to work with in code (e.g., `result.fluency.verdict`). `raw_content` is the original JSON string from the API. Returning both allows: (1) using the structured object for analysis and scoring, (2) keeping the raw string for debugging, logging, or inspecting edge cases where parsing might behave unexpectedly. It's a defensive pattern — you can always go back to what the model actually said.

---

### Q6: How does the judge's user message differ from the generator's user message? Why?

**Answer:** The generator's user message just lists the product fields (name, attributes, material, warranty) for the model to write a description from. The judge's user message contains TWO parts: the SOURCE DATA (same product fields) AND the GENERATED DESCRIPTION to evaluate. The judge needs both because its job is comparison — checking the description against the source data. The generator only needs the source.

---

---

## Task 6 — Run and Analyze the Judge

### Q7: In the full run (6.2), the pass/fail logic uses `getattr(result, criterion)`. What does `getattr` do here and why use it instead of direct attribute access?

**Answer:** `getattr(result, "fluency")` is equivalent to `result.fluency`, but the criterion name comes from a string variable in a loop. You can't write `result.criterion` — Python would look for a literal attribute called `criterion`. `getattr` allows dynamic attribute access by name, enabling a single loop over `["fluency", "grammar", "tone", "length", "grounding"]` instead of writing 5 separate code blocks:
```python
for criterion in ["fluency", "grammar", "tone", "length", "grounding"]:
    ev = getattr(result, criterion)  # dynamic access
    total_score += SCORE_MAP[ev.verdict.value]
```

---

### Q8: The full run shows 5/50 pass, 45/50 fail. The judge is much stricter than human evaluation. What causes this?

**Answer:** The judge is extremely strict on grounding — it flags minor wording additions (like "durable," "fast," "sturdy") as fabricated claims, even when they're arguably reasonable. For example, adding "stabilization capabilities" after "HyperSmooth 6.0" was flagged as fabrication even though HyperSmooth IS a stabilization feature. The judge treats ANY word not found verbatim in the source as a violation, while humans use common sense to distinguish between reasonable paraphrasing and actual fabrication.

---

### Q9: In 6.3, human vs judge agreement is 78% overall but only 25% on grounding. Why is grounding agreement so low while other criteria are higher?

**Answer:** The per-criterion agreement rates are: grammar 100%, tone 100%, length 88%, fluency 75%, grounding 25%. Grammar and tone have clear, objective signals (spelling errors, exclamation marks, ALL CAPS) — both humans and the judge can detect these consistently. Grounding is a semantic judgment: is "durable construction" a fabrication or a reasonable description of "rugged polycarbonate"? Humans use world knowledge and common sense to allow reasonable paraphrasing; the judge applies near-literal string matching against the source. This fundamental difference in interpretation leads to massive disagreement — the judge flags things humans would let pass.

---

### Q10: What is the difference between `judge_product()` (6.2) and `judge_single_criterion()` (6.4)? Why test both approaches?

**Answer:** `judge_product()` evaluates ALL 5 criteria in one API call — the system prompt contains all rubric sections, and the response schema (`JudgeResponse`) has 5 criterion objects. `judge_single_criterion()` makes ONE call PER criterion — the system prompt contains only that criterion's rules, and the response schema (`SingleCriterionResponse`) has just `explanation` + `verdict`.

Testing both reveals whether criteria influence each other. When evaluated together, the judge might let context from one criterion bleed into another. Isolated evaluation removes this cross-contamination. In practice, 6.4 showed isolated judging was even stricter: **0/10 passed** in isolated evaluation vs **2/10 passed** in human evaluation on the same 10 products.

---

### Q11: `judge_single_criterion()` builds its system prompt dynamically using `CRITERION_PROMPTS[criterion]`. Why not just reuse `JUDGE_SYSTEM_PROMPT` with an instruction to "only evaluate fluency"?

**Answer:** The full `JUDGE_SYSTEM_PROMPT` contains all 5 criteria. Even with an instruction to "only evaluate fluency," the model sees the grounding rules and may be influenced by them. By using per-criterion prompts from `CRITERION_PROMPTS`, each call only sees the rules for that specific criterion. This ensures truly isolated evaluation without cross-contamination from other criteria's rules. It also produces a smaller prompt (fewer tokens = lower cost per call, though you make 5x more calls total).
```python
system_msg = (
    "You are an expert product-description evaluator. "
    "You will receive SOURCE DATA and a GENERATED DESCRIPTION. "
    f"{CRITERION_PROMPTS[criterion]}\n\n"  # only THIS criterion's rules
    "Respond with a JSON object..."
)
```

---

### Q12: The notebook concludes with recommending a hybrid approach for production. What are the specific components and why each?

**Answer:** The recommended production pipeline has 4 components:
1. **Few-shot prompting for generation** — Experiment B showed this was most effective at reducing hallucination in the generated descriptions.
2. **LLM judge for bulk evaluation** — cheap, fast, consistent, can handle thousands of descriptions daily instead of expensive human annotators.
3. **Few-shot prompting for the judge** — just as few-shot improved the generator, applying it to the judge can improve evaluation quality by showing the judge examples of correct scoring.
4. **Human spot-checks on random samples** — catches edge cases the judge misses (like the 25% grounding agreement issue), provides calibration data, and builds trust in the automated pipeline.

Each component addresses a weakness of the others: few-shot reduces errors, the judge catches what slips through at scale, few-shot on the judge improves its accuracy, and humans catch what the judge still gets wrong.
