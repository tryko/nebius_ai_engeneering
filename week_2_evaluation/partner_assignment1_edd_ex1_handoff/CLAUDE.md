# EDD Exercise 1 — Task 2 handoff

This archive is a self-contained snapshot of one learner’s Week 2 Evaluation Driven Development (EDD) work: prompt and decoding iterations for a product-description task, manual scoring with the Task 1 rubric, and a written narrative. It is meant for review or for merging the strongest parts with another submission—not as marketing copy.

## How to run

- **Working directory:** Run Jupyter with the notebook’s cwd set to **`ex1/`** (this folder inside the archive). Relative paths in code assume that.
- **Environment:** Set **`NEBIUS_API_KEY`** for the OpenAI-compatible API used in the notebooks.
- **Dependencies:** Python 3 with `pandas`, `ipywidgets`, `IPython`, `openai`, `pydantic` (and anything else imported in the notebooks—install from import errors if needed).
- **Main entry:** `ex1/task2_runner_widget.ipynb` — runner UI, batch runs, exports.
- **Other:** `ex1/tests.ipynb` — additional tests or experiments.

## Directory map (`ex1/`)

| Path | Role |
|------|------|
| `task2_runner_widget.ipynb` | Primary notebook: model calls, widgets, logging under `runs/`, exports under `deliverables/`. |
| `tests.ipynb` | Supporting notebook. |
| `Assignment_01_product_dataset.csv` | Dataset referenced by runner settings. |
| `results_async_df.csv` | Saved results artifact from an async run (if present). |
| `deliverables/` | Submission-oriented files: iteration narrative, rubric, any exported spreadsheets. |
| `deliverables/assignment_1_task2_iteration_narrative.md` | Iteration write-up and **appendix with full prompt text** (see below). |
| `deliverables/rubric.md` | Task 1 rubric used for manual evaluation. |
| `runs/task2/custom_runs/` | Per-run folders: `settings.json` (prompt + decoding + metadata), `results.csv`, `run_metadata.json`; `run_index.json` indexes runs. |
| PDFs in `ex1/` | Course assignment/clarification PDFs copied with the exercise folder. |

## Process and design (factual)

- **Model** used for generation (as documented in the narrative): `google/gemma-2-9b-it-fast`.
- **Evaluation:** Manual application of the Task 1 rubric (fluency, grammar, tone, length, grounding, latency, cost). The narrative summarizes consecutive graded row batches (e.g. 15-row slices) per iteration.
- **Iterations:** Described in order in `deliverables/assignment_1_task2_iteration_narrative.md` (prompt edits, decoding changes, stated expectations, summarized scores).
- **Machine-readable configs:** Each logged run’s `settings.json` should align with the prompt/decoding described for that run in the narrative.

## Canonical final prompt and decoding

The **authoritative full text** of the **starting** and **final** system prompts, and the **final decoding** (including `temperature`), is in:

**`ex1/deliverables/assignment_1_task2_iteration_narrative.md`**

under the section **“Appendix: Starting and final system prompts.”**

For verification against a concrete run, compare with `settings.json` in the corresponding folder under `ex1/runs/task2/custom_runs/` for the final passing configuration.

## Merging with another submission

- Compare narratives, rubric tables, and per-run `settings.json` / `results.csv` where claims must match evidence.
- Resolve conflicts explicitly (e.g. different final prompts or scores) rather than blending text without checking runs.
