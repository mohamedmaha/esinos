
"""Interactive paging and address translation laboratory for ESINOS.

This module connects the paging engine to the terminal interface.

Users can configure logical and physical memory, map logical pages
to physical frames, remove mappings, inspect the page table, and
translate logical addresses.

Both Rich-based and plain-text interfaces are supported.

Unlike the demand paging laboratory, this module does not
automatically load missing pages. Page faults are reported
without modifying the current page table.
"""

from collections.abc import Callable

from esinos.memory.paging.address_translation import (
    AddressTranslator,
    PageFaultError,
    TranslationResult,
)
from esinos.memory.paging.page_table import PageTable
from esinos.ui.common.feedback import emit_feedback as _esinos_feedback
from esinos.ui.common.prompts import read_prompt as _esinos_prompt


# ============================================================
# LABORATORY CONFIGURATION
# ============================================================


MAX_PAGES = 256
MAX_FRAMES = 256
MAX_PAGE_SIZE = 65536
MAX_RENDER_WIDTH = 112

InputCallback = Callable[[str], str]
OutputCallback = Callable[[str], object]


# ============================================================
# INTEGER INPUT VALIDATION
# ============================================================


def _read_integer(
    prompt: str,
    *,
    minimum: int,
    maximum: int,
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> int:
    """Read an integer within an inclusive range.

    Invalid values are rejected without interrupting
    the current interaction.
    """
    while True:
        raw = _esinos_prompt(
            input_fn,
            output_fn,
            "memory",
            prompt,
        ).strip()

        try:
            value = int(raw)

        except ValueError:
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                "Enter a valid integer.",
            )
            continue

        if not minimum <= value <= maximum:
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                f"Enter a value between {minimum} and {maximum}.",
            )
            continue

        return value


# ============================================================
# PLAIN-TEXT PAGE TABLE
# ============================================================


def _show_page_table(
    table: PageTable,
    output_fn: OutputCallback,
) -> None:
    """Display current page mappings and frame statistics.

    Present pages display their associated physical frame.
    Absent pages are represented using a dash.
    """
    output_fn("")
    output_fn("PAGE TABLE")
    output_fn("=" * 50)

    for entry in table.entries:
        if entry.present:
            output_fn(
                f"Page {entry.page_number} "
                f"-> Frame {entry.frame_number} | PRESENT"
            )

        else:
            output_fn(
                f"Page {entry.page_number} -> - | ABSENT"
            )

    output_fn("-" * 50)

    output_fn(f"Mapped Pages: {table.mapped_pages}")
    output_fn(f"Unmapped Pages: {table.unmapped_pages}")
    output_fn(f"Used Frames: {len(table.used_frames)}")
    output_fn(f"Free Frames: {len(table.free_frames)}")


# ============================================================
# PLAIN-TEXT TRANSLATION REPORT
# ============================================================


def _show_translation(
    result: TranslationResult,
    page_size: int,
    output_fn: OutputCallback,
) -> None:
    """Display a successful logical-to-physical translation.

    The report includes the logical page, offset, physical
    frame, final address, and the translation formula.
    """
    output_fn("")
    output_fn("ADDRESS TRANSLATION")

    output_fn(f"Logical Address: {result.logical_address}")
    output_fn(f"Page Number: {result.page_number}")
    output_fn(f"Offset: {result.offset}")
    output_fn(f"Frame Number: {result.frame_number}")
    output_fn(f"Physical Address: {result.physical_address}")

    output_fn(
        f"Calculation: {result.frame_number} "
        f"* {page_size} + {result.offset} "
        f"= {result.physical_address}"
    )


# ============================================================
# PLAIN-TEXT NAVIGATION
# ============================================================


def _show_menu(output_fn: OutputCallback) -> None:
    """Display the available paging laboratory operations."""
    output_fn("")
    output_fn("PAGING MENU")
    output_fn("-" * 50)

    output_fn("[1] Map a Page")
    output_fn("[2] Unmap a Page")
    output_fn("[3] Show Page Table")
    output_fn("[4] Translate Logical Address")
    output_fn("[0] Back to Main Menu")


# ============================================================
# INTERACTIVE PAGING LABORATORY
# ============================================================


def run_paging_menu(
    *,
    input_fn: InputCallback = input,
    output_fn: OutputCallback = print,
) -> None:
    """Run the interactive paging and address translation laboratory.

    A session begins with an empty page table and a user-defined
    logical and physical memory configuration.

    Page mappings remain available throughout the session.
    Address translation uses the current page table without
    modifying its mappings.

    Custom callbacks and unsupported terminals retain the
    plain-text interface.

    EOF and keyboard interruptions return control to the
    main application.
    """
    from rich.text import Text

    from esinos.ui.common.console import get_interactive_console
    from esinos.ui.common.messages import status_message
    from esinos.ui.common.navigation import breadcrumb
    from esinos.ui.memory.reports.paging_report import (
        build_paging_dashboard,
        build_paging_navigation,
        build_translation_report,
    )

    console = get_interactive_console(input_fn, output_fn)

    def width() -> int:
        """Return the current visual width capped at 112 columns."""
        return min(console.width, MAX_RENDER_WIDTH)

    def notify(message: str, level: str = "info") -> None:
        """Display feedback using the active presentation mode."""
        if console is None:
            output_fn(message)

        else:
            console.print(
                status_message(message, level=level),
                width=width(),
            )

    def display_state(*, details: bool = False) -> None:
        """Display the current paging state.

        Rich mode displays the paging dashboard.
        Plain-text mode displays the complete page table
        only when detailed inspection is requested.
        """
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

    def display_translation(
        result: TranslationResult | PageFaultError,
    ) -> None:
        """Display a successful translation or a page fault.

        Both outcomes use the same visual report builder.
        Plain-text mode preserves their distinct output formats.
        """
        if console is not None:
            console.print()

            console.print(
                build_translation_report(
                    result,
                    page_size,
                    width=width(),
                )
            )

            console.print()

        elif isinstance(result, PageFaultError):
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                f"Page fault: page {result.page_number} "
                "is not present.",
            )

        else:
            _show_translation(
                result,
                page_size,
                output_fn,
            )

    try:
        # ----------------------------------------------------
        # LABORATORY INTRODUCTION
        # ----------------------------------------------------

        if console is None:
            output_fn("")
            output_fn("ESINOS | PAGING & ADDRESS TRANSLATION")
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

        # ----------------------------------------------------
        # LOGICAL AND PHYSICAL MEMORY CONFIGURATION
        # ----------------------------------------------------

        page_count = _read_integer(
            "Number of logical pages: ",
            minimum=1,
            maximum=MAX_PAGES,
            input_fn=input_fn,
            output_fn=output_fn,
        )

        frame_count = _read_integer(
            "Number of physical frames: ",
            minimum=1,
            maximum=MAX_FRAMES,
            input_fn=input_fn,
            output_fn=output_fn,
        )

        page_size = _read_integer(
            "Page size in bytes: ",
            minimum=1,
            maximum=MAX_PAGE_SIZE,
            input_fn=input_fn,
            output_fn=output_fn,
        )

        # All logical pages are initially unmapped.
        table = PageTable(page_count, frame_count)

        # Share the same page table with the address translator
        # so mapping changes are reflected in subsequent accesses.
        translator = AddressTranslator(table, page_size)

        if console is None:
            output_fn(
                f"Configuration: "
                f"{page_count} pages | "
                f"{frame_count} frames | "
                f"Page size: {page_size} B"
            )

        else:
            display_state()

        # ----------------------------------------------------
        # INTERACTIVE SESSION
        # ----------------------------------------------------

        while True:
            if console is None:
                _show_menu(output_fn)

            else:
                console.print(
                    build_paging_navigation(),
                    width=width(),
                )

            choice = _esinos_prompt(
                input_fn,
                output_fn,
                "memory",
                "Select an option: ",
            ).strip()

            # ------------------------------------------------
            # MAP A LOGICAL PAGE
            # ------------------------------------------------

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
                    # The page table prevents conflicting
                    # mappings to an occupied physical frame.
                    table.map_page(page, frame)

                except ValueError as error:
                    notify(
                        f"Mapping failed: {error}",
                        "error",
                    )

                else:
                    notify(
                        f"Mapped Page {page} to Frame {frame}.",
                        "success",
                    )

                    display_state()

            # ------------------------------------------------
            # UNMAP A LOGICAL PAGE
            # ------------------------------------------------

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
                    # Remove the mapping and make its physical
                    # frame available for another logical page.
                    table.unmap_page(page)

                    notify(
                        f"Unmapped Page {page}.",
                        "success",
                    )

                    display_state()

            # ------------------------------------------------
            # INSPECT THE PAGE TABLE
            # ------------------------------------------------

            elif choice == "3":
                display_state(details=True)

            # ------------------------------------------------
            # LOGICAL-TO-PHYSICAL ADDRESS TRANSLATION
            # ------------------------------------------------

            elif choice == "4":
                address = _read_integer(
                    "Logical address: ",
                    minimum=0,
                    maximum=translator.logical_memory_size - 1,
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                try:
                    result = translator.translate(address)

                except PageFaultError as error:
                    # Missing pages are reported without loading
                    # them or changing the page table.
                    display_translation(error)

                else:
                    display_translation(result)

            # ------------------------------------------------
            # RETURN TO MAIN MENU
            # ------------------------------------------------

            elif choice == "0":
                notify("Returning to main menu.")
                return

            # ------------------------------------------------
            # INVALID MENU OPTION
            # ------------------------------------------------

            else:
                notify(
                    "Invalid option. Please try again.",
                    "warning",
                )

    except (EOFError, KeyboardInterrupt):
        # Preserve the original interruption output in both modes.
        if console is None:
            _esinos_feedback(
                input_fn,
                output_fn,
                "info",
                "\nReturning to main menu.",
            )

        else:
            notify("Returning to main menu.")
