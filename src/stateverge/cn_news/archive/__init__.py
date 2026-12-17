"""StatevergeCN Political Archive — 政治原话档案 (V1: text-only, self-referential).

V1 scope, deliberately limited:
  - Only compares claims already sitting in OUR OWN database (raw_items /
    political_claims) — never lets an LLM "recall" a historical quote from
    its own training memory. That would be exactly the fabricated-quote
    failure mode rule 13/17 in the spec exists to block.
  - No video sourcing/clipping (clip_builder, transcript verification against
    actual footage) — that's a separate video-infrastructure project.
  - No external historical speech corpus (Factbase / C-SPAN archive / APP)
    wired in yet — lookback range is whatever we've ingested ourselves.
"""
