
from esinos.memory.replacement.replacement_comparison import ReplacementComparison


def render_replacement_comparison(
    comparison: ReplacementComparison,
) -> str:
    """Render detailed page replacement statistics."""

    if not isinstance(
        comparison, ReplacementComparison
    ):
        raise TypeError(
            "comparison must be a ReplacementComparison"
        )

    lines = [
        "ESINOS | PAGE REPLACEMENT COMPARISON",
        "=" * 72,
        f"Frames: {comparison.frame_count}",
        f"References: {len(comparison.references)}",
        "",
        "REFERENCE STRING",
        " ".join(map(str, comparison.references)),
        "",
        "PERFORMANCE COMPARISON",
    ]

    lines.append(
        f"{'Algorithm':<12} | "
        f"{'Faults':>7} | "
        f"{'Hits':>7} | "
        f"{'Fault Rate':>10} | "
        f"{'Hit Rate':>10}"
    )

    lines.append("-" * 62)

    for result in comparison.results:

        lines.append(
            f"{result.algorithm:<12} | "
            f"{result.page_faults:>7} | "
            f"{result.page_hits:>7} | "
            f"{result.fault_rate:>9.2f}% | "
            f"{result.hit_rate:>9.2f}%"
        )

    lines.extend([
        "",
        "OPTIMAL PERFORMANCE ANALYSIS",
        f"Minimum page faults: {comparison.minimum_faults}",
        "Best algorithms: "
        + " / ".join(comparison.best_algorithms),
    ])

    for result in comparison.results:

        name = result.algorithm

        lines.append(
            f"{name}: "
            f"{comparison.extra_faults(name)} extra faults | "
            f"OPT reduction: "
            f"{comparison.optimal_reduction(name):.2f}%"
        )

    # Detailed timeline for each algorithm
    for result in comparison.results:

        lines.extend([
            "",
            f"{result.algorithm} - FRAME TIMELINE",
            "-" * 60,
        ])

        for step in result.steps:

            frames = " ".join(
                "-" if page is None else str(page)
                for page in step.frames
            )

            status = "HIT" if step.hit else "FAULT"

            victim = (
                "-"
                if step.evicted_page is None
                else str(step.evicted_page)
            )

            lines.append(
                f"{step.step_number:>3} | "
                f"Page {step.page} | "
                f"[{frames}] | "
                f"{status} | "
                f"Victim: {victim}"
            )

        lines.append(
            f"Replacements: {result.replacements}"
        )

    return "\n".join(lines)


def render_capacity_comparison(
    comparisons: tuple[ReplacementComparison, ...],
) -> str:
    """Render page fault counts across frame capacities."""

    lines = [
        "ESINOS | FRAME CAPACITY ANALYSIS",
        "=" * 45,
        "Frames | FIFO | LRU | OPT",
        "-" * 45,
    ]

    previous = None

    for comparison in comparisons:

        lines.append(
            f"{comparison.frame_count:>6} | "
            f"{comparison.fifo.page_faults:>4} | "
            f"{comparison.lru.page_faults:>3} | "
            f"{comparison.optimal.page_faults:>3}"
        )

    lines.extend([
        "",
        "BELADY ANOMALY ANALYSIS",
    ])

    anomaly_found = False

    for comparison in comparisons:

        if previous is not None:

            before = previous.fifo.page_faults
            after = comparison.fifo.page_faults

            if (
                comparison.frame_count
                == previous.frame_count + 1
                and after > before
            ):
                anomaly_found = True

                lines.append(
                    "Belady anomaly detected: "
                    f"{previous.frame_count} -> "
                    f"{comparison.frame_count} frames, "
                    f"{before} -> {after} faults."
                )

        previous = comparison

    if not anomaly_found:

        lines.append(
            "No Belady anomaly detected "
            "in the tested range."
        )

    return "\n".join(lines)
