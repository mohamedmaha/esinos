
"""Interactive process input and workload configuration for ESINOS.

This module collects and validates process parameters for
custom CPU scheduling simulations.

Each process receives an automatically generated identifier,
an arrival time, a CPU burst duration, and a priority.

Both Rich-based and plain-text interfaces are supported.
Process model validation remains delegated to the scheduling
engine.
"""

from collections.abc import Callable

from rich.console import Console
from rich.text import Text

from esinos.scheduling.models.process import Process
from esinos.ui.common.feedback import emit_feedback as _esinos_feedback
from esinos.ui.common.messages import status_message
from esinos.ui.common.navigation import breadcrumb, section_title
from esinos.ui.common.prompts import read_prompt as _esinos_prompt


# ============================================================
# INPUT CONFIGURATION
# ============================================================

MAX_CUSTOM_PROCESSES = 20
MAX_RENDER_WIDTH = 112

InputCallback = Callable[[str], str]
OutputCallback = Callable[[str], None]


# ============================================================
# INTEGER INPUT VALIDATION
# ============================================================


def read_integer(
    prompt: str,
    *,
    minimum: int,
    input_fn: InputCallback,
    output_fn: OutputCallback,
    maximum: int | None = None,
    default: int | None = None,
) -> int:
    """Read an integer within the configured inclusive bounds.

    An empty response selects the default value when provided.

    Both explicitly entered values and default values must
    satisfy the configured minimum and optional maximum.

    Invalid input is rejected until a valid value is entered.
    EOFError and KeyboardInterrupt propagate to the caller.
    """
    while True:
        raw = _esinos_prompt(
            input_fn,
            output_fn,
            "cpu",
            prompt,
        ).strip()

        # An empty response selects the configured default.
        if raw == "" and default is not None:
            value = default

        else:
            try:
                value = int(raw)

            except ValueError:
                _esinos_feedback(
                    input_fn,
                    output_fn,
                    "warning",
                    "Invalid value. Enter an integer.",
                )
                continue

        # Default values are subject to the same validation.
        if value < minimum:
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                f"Value must be >= {minimum}.",
            )
            continue

        if maximum is not None and value > maximum:
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                f"Value must be <= {maximum}.",
            )
            continue

        return value


# ============================================================
# TERMINAL CAPABILITY DETECTION
# ============================================================


def interactive_console(
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> Console | None:
    """Return a Rich console for supported interactive sessions.

    Terminal capability detection is delegated to the common
    console module while preserving this public interface.
    """
    from esinos.ui.common.console import get_interactive_console

    return get_interactive_console(input_fn, output_fn)


# ============================================================
# VISUAL WORKLOAD CONFIGURATION HEADER
# ============================================================


def _show_configuration_header(
    console: Console,
    width: int,
) -> None:
    """Display the workload configuration introduction."""
    console.print()

    console.print(
        breadcrumb("CPU Scheduling", "Custom Input"),
        width=width,
    )

    console.print()

    console.print(
        Text("Workload Configuration", style="cpu"),
        width=width,
    )

    console.print(
        Text(
            "Define the processes for your simulation.",
            style="muted",
        ),
        width=width,
    )

    console.print(
        Text(
            "Arrival >= 0 / Burst >= 1 / Priority >= 1",
            style="muted",
        ),
        width=width,
    )

    console.print()


# ============================================================
# INDIVIDUAL PROCESS INPUT
# ============================================================


def _read_process(
    pid: str,
    *,
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> Process:
    """Collect and validate the parameters of one process.

    Arrival time must be non-negative.
    Burst time and priority must be strictly positive.

    Priority defaults to one when no value is entered.
    """
    arrival_time = read_integer(
        "Arrival time: ",
        minimum=0,
        input_fn=input_fn,
        output_fn=output_fn,
    )

    burst_time = read_integer(
        "Burst time: ",
        minimum=1,
        input_fn=input_fn,
        output_fn=output_fn,
    )

    priority = read_integer(
        "Priority [default 1]: ",
        minimum=1,
        default=1,
        input_fn=input_fn,
        output_fn=output_fn,
    )

    return Process(
        pid=pid,
        arrival_time=arrival_time,
        burst_time=burst_time,
        priority=priority,
    )


# ============================================================
# COMPLETE WORKLOAD INPUT
# ============================================================


def read_processes(
    *,
    input_fn: InputCallback = input,
    output_fn: OutputCallback = print,
) -> list[Process]:
    """Interactively create a validated CPU scheduling workload.

    Between one and MAX_CUSTOM_PROCESSES processes can be
    configured in a single workload.

    Process identifiers are generated sequentially as
    P1, P2, ..., Pn to guarantee uniqueness within the workload.

    Processes are returned in their original input order.
    Scheduling and execution decisions remain delegated
    to the scheduling algorithms.

    EOFError and KeyboardInterrupt propagate to the caller.
    """
    console = interactive_console(input_fn, output_fn)

    if console is not None:
        width = min(console.width, MAX_RENDER_WIDTH)

        _show_configuration_header(console, width)

    else:
        output_fn("ESINOS - CUSTOM PROCESS INPUT")

    count = read_integer(
        f"Number of processes (1-{MAX_CUSTOM_PROCESSES}): ",
        minimum=1,
        maximum=MAX_CUSTOM_PROCESSES,
        input_fn=input_fn,
        output_fn=output_fn,
    )

    processes: list[Process] = []

    for index in range(1, count + 1):
        pid = f"P{index}"

        if console is not None:
            console.print()

            console.print(
                section_title(
                    f"PROCESS {index:02} / {count:02} - {pid}",
                    style="cpu",
                ),
                width=width,
            )

        else:
            output_fn(f"\n--- {pid} ---")

        # Append only fully configured and validated processes.
        processes.append(
            _read_process(
                pid,
                input_fn=input_fn,
                output_fn=output_fn,
            )
        )

    message = f"{len(processes)} processes created successfully."

    if console is not None:
        console.print()

        console.print(
            status_message(message, level="success"),
            width=width,
        )

    else:
        _esinos_feedback(
            input_fn,
            output_fn,
            "success",
            "\n" + message,
        )

    return processes
