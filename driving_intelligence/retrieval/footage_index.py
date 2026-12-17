"""Metadata + embedding footage index."""

from __future__ import annotations

from typing import Any

from driving_intelligence.backends import cosine, embed_scene
from driving_intelligence.memory import DrivingMemory


class FootageIndex:
    def __init__(self, mem: DrivingMemory) -> None:
        self.mem = mem

    def index_scenes(self, scenes: list[dict[str, Any]]) -> None:
        for sc in scenes:
            emb = embed_scene(sc)
            sc["embedding_id"] = emb["embedding_id"]
            self.mem.upsert_embedding({
                "embedding_id": emb["embedding_id"],
                "scene_id": sc.get("scene_id"),
                "backend": emb.get("mode"),
                "dim": emb.get("dim"),
                "vector": emb.get("vector"),
            })
