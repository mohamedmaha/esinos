"""Central ESINOS visual identity."""

from rich.theme import Theme

COLORS = {
    "brand": "#22D3EE",
    "cpu": "#60A5FA",
    "memory": "#C084FC",
    "filesystem": "#2DD4BF",
    "success": "#4ADE80",
    "warning": "#FBBF24",
    "error": "#F87171",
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
