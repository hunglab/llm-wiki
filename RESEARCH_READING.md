# AI-assisted Three-Pass Reading

English | [Tiếng Việt](RESEARCH_READING.vi.md) · [Back to usage](README.md#daily-usage)

Adapted from S. Keshav's [How to Read a Paper](https://cs.uwaterloo.ca/~brecht/courses/Perf-Eval-Shared/readings/keshav-paper-reading.pdf) for practical AI engineering. Use AI as a tutor, not as a replacement for reading or checking evidence.

## Start

```text
Study RAPTOR in Vietnamese. Start with Pass 1.
```

Tell the tutor your background and goal. Ask it to read the relevant source page and original raw paper, cite locators, distinguish author claims from inference and say when evidence is missing. Explain in the requested language while preserving English technical terms.

```mermaid
flowchart TD
 A["Pass 1: Understand the idea"] --> B{"Relevant to my goal?"}
 B -->|No| C["Stop or bookmark"]
 B -->|Yes| D["Pass 2: Understand the mechanism"]
 D --> E{"Worth implementing?"}
 E -->|Yes| F["Pass 3: Implement and challenge"]
 E -->|No| G["Recall and save useful notes"]
 F --> G
```

## Pass 1 — Understand the idea (10–15 min)

Read title, abstract, introduction, figures and conclusion. Ask for a 3–5 sentence overview, problem, prerequisites, main contribution, limitations and relevance. Explain the idea back in your own words before continuing.

## Pass 2 — Understand the mechanism (30–60 min)

Read the method and results. Ask for architecture, data flow, inputs/outputs, pseudocode, a worked example, equations with variable meanings, baselines, metrics and limitations. Separate reported results from tutor explanations. Check difficult passages against the original.

Example: relate MemGPT's limited context and external memory to RAM and persistent storage. This is an analogy, not an exact architecture or proof of equivalence.

```text
Study RAPTOR. Pass 2. Explain tree construction with a small example.
Translate Algorithm 1 and explain each variable.
```

## Pass 3 — Implement and challenge (2–4 hours or more)

Reconstruct the method, identify assumptions, implement a minimal Python experiment in your coding project, test against a baseline and inspect failure cases. Ask for hints before complete solutions. Record actual measurements, not invented results. Only invest this time in relevant papers.

## Research Tutor

For each pass, request only the relevant sections: problem, prerequisites, core idea, architecture, algorithm, mathematics, evidence, application, exercise and quiz. Ask the tutor to quiz you before revealing answers. Use translation for difficult excerpts rather than automatically translating every paper.

A two-hour example: 15 min overview, 30 min mechanism, 15 min translation, 45 min experiment, 15 min recall and notes.

## Save and revisit

Optional study outputs live outside raw evidence and compiled wiki pages:

```text
outputs/study/2401.18059-raptor/
  overview.vi.md
  deep-dive.vi.md
  translation.vi.md
  exercises.md
  my-notes.md
```

Create only needed files. Include source ID, version, raw locator, language, review status and date. Label translation, AI explanation, inference and personal notes separately. Respect source rights and confidentiality. Never overwrite the raw paper or treat translations as independent evidence. Do not automatically ingest study outputs; promote verified synthesis only with approval under the schema.

```text
Quiz me, then propose study notes for review. Do not modify the wiki.
```

The tutor is a prompt convention, not a separate service. [Return to usage](README.md#daily-usage).
