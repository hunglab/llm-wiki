# Research plan

Question: can incremental knowledge compilation improve long-term agent memory versus conventional RAG under equivalent cost and latency budgets?

Compare raw RAG, wiki-only and hybrid with fixed corpus snapshot, model/settings, held-out evidence-labeled questions and recorded commit. Include single-hop, multi-hop, temporal, contradictory and unanswerable cases. Measure correctness, citation accuracy, recall where applicable, freshness, contradiction detection, memory pollution, ingestion/review cost, cost per correct answer and p95 latency. Report failures, limitations and ablations; never assume improvements.

Start with real V0 observations, then scale to approximately 100 documents and 100 questions if justified. Publish only sanitized reproducible artifacts. No comparative result has been published. The synthetic workflow demo is in `examples/demo-vault`. Latency, token use, and cost for that demo are N/A. Quote-span checks in the demo are not citation-accuracy scores.
