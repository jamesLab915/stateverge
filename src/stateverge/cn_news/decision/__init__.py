"""StatevergeCN Topic Brain — S/A/B/Ignore triage layer.

This is the layer scoped in JEV_INTEGRATION_PLAN.md, option (b): no external
"JEV" API was ever verified to exist, so this implements the same role (cheap
structured pre-classification before a human spends attention on something)
using the gpt-4o-mini call already used everywhere else in this pipeline.

It never posts, never drafts, never auto-escalates to summarize.py — it only
writes an advisory row to event_decisions for a human to read. Grading an
event S does not cause anything to happen by itself.
"""
