
from esinos.memory.paging.page_table import PageTable

from esinos.memory.paging.address_translation import AddressTranslator
from esinos.memory.paging.address_translation import PageFaultError

from esinos.ui.common.prompts import read_prompt as _esinos_prompt

from esinos.ui.common.feedback import emit_feedback as _esinos_feedback

def _read_integer(
    prompt,
    *,
    minimum,
    maximum,
    input_fn,
    output_fn,
):
    """Read an integer within the allowed range."""

    while True:

        raw = _esinos_prompt(input_fn, output_fn, 'memory', prompt).strip()

        try:

            value = int(raw)

        except ValueError:

            _esinos_feedback(input_fn, output_fn, 'warning',
                "Enter a valid integer."
            )

            continue

        if not minimum <= value <= maximum:

            _esinos_feedback(input_fn, output_fn, 'warning',
                f"Enter a value between "
                f"{minimum} and {maximum}."
            )

            continue

        return value

def _show_page_table(
    table,
    output_fn,
):
    """Display current page mappings."""

    output_fn("")
    output_fn("PAGE TABLE")
    output_fn("=" * 50)

    for entry in table.entries:

        if entry.present:

            output_fn(
                f"Page {entry.page_number} "
                f"-> Frame {entry.frame_number} "
                f"| PRESENT"
            )

        else:

            output_fn(
                f"Page {entry.page_number} "
                f"-> - | ABSENT"
            )

    output_fn("-" * 50)

    output_fn(
        f"Mapped Pages: {table.mapped_pages}"
    )

    output_fn(
        f"Unmapped Pages: {table.unmapped_pages}"
    )

    output_fn(
        f"Used Frames: {len(table.used_frames)}"
    )

    output_fn(
        f"Free Frames: {len(table.free_frames)}"
    )

def run_paging_menu(
    *,
    input_fn=input,
    output_fn=print,
):
    """Run the interactive paging laboratory."""

    from rich.text import Text

    from esinos.ui.common.console import get_interactive_console
    from esinos.ui.common.navigation import breadcrumb
    from esinos.ui.common.messages import status_message

    from esinos.ui.memory.reports.paging_report import (
        build_paging_dashboard,
        build_paging_navigation,
        build_translation_report,
    )

    console = get_interactive_console(
        input_fn, output_fn
    )

    def width():
        return min(console.width, 112)

    def notify(message, level="info"):

        if console is None:
            output_fn(message)
        else:
            console.print(
                status_message(message, level=level),
                width=width(),
            )

    def display_state(*, details=False):

        if console is not None:

            console.print()

            console.print(
                build_paging_dashboard(
                    table,
                    page_size,
                    width=width(),
                    details=details,
                )
            )

            console.print()

        elif details:

            _show_page_table(table, output_fn)

    try:

        if console is None:

            output_fn("")
            output_fn(
                "ESINOS | PAGING & ADDRESS TRANSLATION"
            )
            output_fn("=" * 50)

        else:

            console.print()
            console.print(
                breadcrumb("Memory Management", "Paging Setup")
            )
            console.print(
                Text(
                    "Paging Configuration",
                    style="memory",
                )
            )
            console.print(
                Text(
                    "Define the logical and physical address spaces.",
                    style="muted",
                )
            )
            console.print()

        # ------------------------------------------
        # MEMORY CONFIGURATION
        # ------------------------------------------

        page_count = _read_integer(
            "Number of logical pages: ",
            minimum=1,
            maximum=256,
            input_fn=input_fn,
            output_fn=output_fn,
        )

        frame_count = _read_integer(
            "Number of physical frames: ",
            minimum=1,
            maximum=256,
            input_fn=input_fn,
            output_fn=output_fn,
        )

        page_size = _read_integer(
            "Page size in bytes: ",
            minimum=1,
            maximum=65536,
            input_fn=input_fn,
            output_fn=output_fn,
        )

        table = PageTable(page_count, frame_count)

        translator = AddressTranslator(
            table,
            page_size,
        )

        if console is None:

            output_fn(
                f"Configuration: "
                f"{page_count} pages | "
                f"{frame_count} frames | "
                f"Page size: {page_size} B"
            )

        else:

            display_state()

        # ------------------------------------------
        # INTERACTIVE SESSION
        # ------------------------------------------

        while True:

            if console is None:

                output_fn("")
                output_fn("PAGING MENU")
                output_fn("-" * 50)

                output_fn("[1] Map a Page")
                output_fn("[2] Unmap a Page")
                output_fn("[3] Show Page Table")
                output_fn("[4] Translate Logical Address")
                output_fn("[0] Back to Main Menu")

            else:

                console.print(
                    build_paging_navigation(),
                    width=width(),
                )

            choice = _esinos_prompt(input_fn, output_fn, 'memory',
                "Select an option: "
            ).strip()

            # --------------------------------------
            # MAP PAGE
            # --------------------------------------

            if choice == "1":

                page = _read_integer(
                    "Page number: ",
                    minimum=0,
                    maximum=page_count - 1,
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                frame = _read_integer(
                    "Frame number: ",
                    minimum=0,
                    maximum=frame_count - 1,
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                try:

                    table.map_page(page, frame)

                except ValueError as error:

                    notify(
                        f"Mapping failed: {error}",
                        "error",
                    )

                else:

                    notify(
                        f"Mapped Page {page} "
                        f"to Frame {frame}.",
                        "success",
                    )

                    display_state()

            # --------------------------------------
            # UNMAP PAGE
            # --------------------------------------

            elif choice == "2":

                page = _read_integer(
                    "Page number: ",
                    minimum=0,
                    maximum=page_count - 1,
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                if not table.is_present(page):

                    notify(
                        f"Page {page} is already unmapped.",
                        "warning",
                    )

                else:

                    table.unmap_page(page)

                    notify(
                        f"Unmapped Page {page}.",
                        "success",
                    )

                    display_state()

            # --------------------------------------
            # SHOW PAGE TABLE
            # --------------------------------------

            elif choice == "3":

                display_state(details=True)

            # --------------------------------------
            # TRANSLATE ADDRESS
            # --------------------------------------

            elif choice == "4":

                address = _read_integer(
                    "Logical address: ",
                    minimum=0,
                    maximum=(
                        translator.logical_memory_size - 1
                    ),
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                try:

                    result = translator.translate(address)

                except PageFaultError as error:

                    if console is None:

                        _esinos_feedback(input_fn, output_fn, 'warning',
                            f"Page fault: page "
                            f"{error.page_number} "
                            f"is not present."
                        )

                    else:

                        console.print()

                        console.print(
                            build_translation_report(
                                error,
                                page_size,
                                width=width(),
                            )
                        )

                        console.print()

                else:

                    if console is None:

                        output_fn("")
                        output_fn("ADDRESS TRANSLATION")

                        output_fn(
                            f"Logical Address: "
                            f"{result.logical_address}"
                        )

                        output_fn(
                            f"Page Number: {result.page_number}"
                        )

                        output_fn(f"Offset: {result.offset}")

                        output_fn(
                            f"Frame Number: {result.frame_number}"
                        )

                        output_fn(
                            f"Physical Address: "
                            f"{result.physical_address}"
                        )

                        output_fn(
                            f"Calculation: "
                            f"{result.frame_number} "
                            f"* {page_size} "
                            f"+ {result.offset} "
                            f"= {result.physical_address}"
                        )

                    else:

                        console.print()

                        console.print(
                            build_translation_report(
                                result,
                                page_size,
                                width=width(),
                            )
                        )

                        console.print()

            # --------------------------------------
            # NAVIGATION
            # --------------------------------------

            elif choice == "0":

                notify("Returning to main menu.")

                return

            else:

                notify(
                    "Invalid option. Please try again.",
                    "warning",
                )

    except (EOFError, KeyboardInterrupt):

        if console is None:

            _esinos_feedback(input_fn, output_fn, 'info', "\nReturning to main menu.")

        else:

            notify("Returning to main menu.")
