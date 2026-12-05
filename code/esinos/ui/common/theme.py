
"""Central visual identity and semantic theme for ESINOS.

This module defines the shared color palette and Rich theme
used throughout the terminal interface.

Colors are organized into three categories:

    - Application branding and subsystem accents.
    - Semantic feedback colors.
    - Neutral text and layout colors.

Centralizing these definitions ensures visual consistency
across menus, dashboards, reports, and input prompts.
"""

from rich.theme import Theme


# ============================================================
# CENTRAL COLOR PALETTE
# ============================================================


COLORS: dict[str, str] = {
    # Application branding and subsystem accents.
    "brand": "#22D3EE",
    "cpu": "#60A5FA",
    "memory": "#C084FC",
    "filesystem": "#2DD4BF",

    # Semantic feedback colors.
    "success": "#4ADE80",
    "warning": "#FBBF24",
    "error": "#F87171",

    # Neutral text and layout colors.
    "muted": "#94A3B8",
    "text": "#E2E8F0",
    "border": "#334155",
}


# ============================================================
# SHARED RICH THEME
# ============================================================


ESINOS_THEME = Theme(
    {
        # Bold accents establish the visual identity
        # of the application and its subsystems.
        "brand": f"bold {COLORS['brand']}",
        "cpu": f"bold {COLORS['cpu']}",
        "memory": f"bold {COLORS['memory']}",
        "filesystem": f"bold {COLORS['filesystem']}",

        # Semantic styles communicate operation status.
        "success": COLORS["success"],
        "warning": COLORS["warning"],
        "error": COLORS["error"],
        "info": COLORS["brand"],

        # Secondary information and performance indicators.
        "muted": COLORS["muted"],
        "metric": f"bold {COLORS['brand']}",

        # Shared borders and visual separators.
        "border": COLORS["border"],
    }
)
