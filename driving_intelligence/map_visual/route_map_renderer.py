"""Static OSM-style route map. No travel-map-animator dependency."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def render_route_map(
    timeline: dict[str, Any],
    gps_points: list[dict[str, Any]],
    dest: Path,
) -> dict[str, Any]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    xs: list[float] = []
    ys: list[float] = []
    for p in gps_points:
        if p.get("latitude") is None or p.get("longitude") is None:
            continue
        ys.append(float(p["latitude"]))
        xs.append(float(p["longitude"]))

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception as exc:
        dest.write_bytes(b"")
        return {"ok": False, "error": repr(exc), "path": None}

    fig, ax = plt.subplots(figsize=(8, 10), dpi=120)
    ax.set_facecolor("#0e1116")
    fig.patch.set_facecolor("#0e1116")
    if xs and ys:
        ax.plot(xs, ys, color="#6ee7ff", linewidth=2.2, solid_capstyle="round")
        ax.scatter([xs[0]], [ys[0]], color="#4ade80", s=60, zorder=3, label="start")
        ax.scatter([xs[-1]], [ys[-1]], color="#f87171", s=60, zorder=3, label="end")
        ax.legend(facecolor="#1f2937", labelcolor="white", framealpha=0.8)
        ax.set_title("Route", color="white")
        ax.set_xlabel("lon", color="#9ca3af")
        ax.set_ylabel("lat", color="#9ca3af")
        ax.tick_params(colors="#9ca3af")
        ax.grid(True, color="#1f2937", linewidth=0.5)
    else:
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        labels = [s.get("from_location") for s in (timeline.get("segments") or []) if s.get("from_location")]
        text = "NO_GPS\n" + "\n".join(str(x) for x in labels[:12]) if labels else "NO_GPS\nUNKNOWN route"
        ax.text(0.5, 0.5, text, ha="center", va="center", color="#e5e7eb", fontsize=12)
        ax.set_title("Route map — coordinates unavailable", color="white")
        ax.axis("off")
    fig.tight_layout()
    fig.savefig(dest, facecolor=fig.get_facecolor())
    plt.close(fig)
    return {"ok": dest.is_file() and dest.stat().st_size > 0, "path": str(dest), "n_points": len(xs)}
