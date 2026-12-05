from collections.abc import Callable

from esinos.scheduling.models.process import Process

from esinos.ui.common.prompts import read_prompt as _esinos_prompt

from esinos.ui.common.feedback import emit_feedback as _esinos_feedback


MAX_CUSTOM_PROCESSES = 20


def read_integer(
    prompt: str,
    *,
    minimum: int,
    input_fn: Callable[[str], str],
    output_fn: Callable[[str], None],
    maximum: int | None = None,
    default: int | None = None,
) -> int:
    """Read and validate an integer interactively."""

    while True:
        raw = _esinos_prompt(input_fn, output_fn, 'cpu', prompt).strip()

        # An empty answer can select a default value.
        if raw == "" and default is not None:
            value = default
        else:
            try:
                value = int(raw)
            except ValueError:
                _esinos_feedback(input_fn, output_fn, 'warning',
                    "Invalid value. Enter an integer."
                )
                continue

        if value < minimum:
            _esinos_feedback(input_fn, output_fn, 'warning',
                f"Value must be >= {minimum}."
            )
            continue

        if maximum is not None and value > maximum:
            _esinos_feedback(input_fn, output_fn, 'warning',
                f"Value must be <= {maximum}."
            )
            continue

        return value


def read_processes(
    *,
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
) -> list[Process]:
    """Interactively create validated Process objects."""

    from rich.text import Text

    from esinos.ui.common.navigation import (
        breadcrumb,
        section_title,
    )

    from esinos.ui.common.messages import status_message

    console = interactive_console(input_fn, output_fn)

    if console is not None:

        width = min(console.width, 112)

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

    else:
        output_fn("ESINOS - CUSTOM PROCESS INPUT")

    # Step 1: Read the number of processes
    count = read_integer(
        f"Number of processes (1-{MAX_CUSTOM_PROCESSES}): ",
        minimum=1,
        maximum=MAX_CUSTOM_PROCESSES,
        input_fn=input_fn,
        output_fn=output_fn,
    )

    processes: list[Process] = []

    # Step 2: Read every process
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

        process = Process(
            pid=pid,
            arrival_time=arrival_time,
            burst_time=burst_time,
            priority=priority,
        )

        processes.append(process)

    if console is not None:

        console.print()

        console.print(
            status_message(
                f"{len(processes)} processes created successfully.",
                level="success",
            ),
            width=width,
        )

    else:

        _esinos_feedback(input_fn, output_fn, 'success',
            f"\n{len(processes)} processes created successfully."
        )

    return processes



def interactive_console(input_fn, output_fn):
    """Enable Rich only for genuine interactive sessions."""

    import builtins

    from esinos.ui.common.console import create_console
    from esinos.ui.common.layout import supports_visuals

    if input_fn is not builtins.input:
        return None

    if output_fn is not builtins.print:
        return None

    if not supports_visuals():
        return None

    console = create_console()

    if console.width < 48:
        return None

    return console
