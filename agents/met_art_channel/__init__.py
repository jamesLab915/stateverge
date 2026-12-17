"""StateVerge 名画 — Met API driven art-explainer channel pipeline.

Resolve an artwork (Chinese or English name) -> fetch a public-domain image
(The Met Collection API first, then Wikipedia / Wikimedia Commons) -> generate a
Chinese narration script (OpenAI) -> ElevenLabs voiceover -> Ken Burns video.
"""
from __future__ import annotations

__all__ = ["__version__"]
__version__ = "0.1.0"
