"""Central ESINOS visual identity."""

from rich.theme import Theme

COLORS = {
    "brand": "#06B6D4",
    "cpu": "#3B82F6",
    "memory": "#A855F7",
    "filesystem": "#14B8A6",
    "success": "#22C55E",
    "warning": "#F59E0B",
    "error": "#EF4444",
    "muted": "#94A3B8",
    "text": "#E2E8F0",
    "border": "#334155",
}

ESINOS_THEME = Theme({
    "brand": f"bold {COLORS['brand']}",
    "cpu": f"bold {COLORS['cpu']}",
    "memory": f"bold {COLORS['memory']}",
    "filesystem": f"bold {COLORS['filesystem']}",
    "success": COLORS["success"],
    "warning": COLORS["warning"],
    "error": COLORS["error"],
    "info": COLORS["brand"],
    "muted": COLORS["muted"],
    "metric": f"bold {COLORS['brand']}",
    "border": COLORS["border"],
})
