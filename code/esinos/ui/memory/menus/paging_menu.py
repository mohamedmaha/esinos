
from esinos.memory.paging.page_table import PageTable

from esinos.memory.paging.address_translation import AddressTranslator
from esinos.memory.paging.address_translation import PageFaultError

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

        raw = input_fn(prompt).strip()

        try:

            value = int(raw)

        except ValueError:

            output_fn(
                "Enter a valid integer."
            )

            continue

        if not minimum <= value <= maximum:

            output_fn(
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

    try:

        output_fn("")
        output_fn(
            "ESINOS | PAGING & ADDRESS TRANSLATION"
        )
        output_fn("=" * 50)

        # ======================================
        # MEMORY CONFIGURATION
        # ======================================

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

        table = PageTable(
            page_count,
            frame_count,
        )

        translator = AddressTranslator(
            table,
            page_size,
        )

        output_fn(
            f"Configuration: "
            f"{page_count} pages | "
            f"{frame_count} frames | "
            f"Page size: {page_size} B"
        )

        # ======================================
        # INTERACTIVE MENU
        # ======================================

        while True:

            output_fn("")
            output_fn("PAGING MENU")
            output_fn("-" * 50)

            output_fn("[1] Map a Page")
            output_fn("[2] Unmap a Page")
            output_fn("[3] Show Page Table")
            output_fn("[4] Translate Logical Address")
            output_fn("[0] Back to Main Menu")

            choice = input_fn(
                "Select an option: "
            ).strip()

            # ==================================
            # MAP A PAGE
            # ==================================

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

                    table.map_page(
                        page,
                        frame,
                    )

                except ValueError as error:

                    output_fn(
                        f"Mapping failed: {error}"
                    )

                else:

                    output_fn(
                        f"Mapped Page {page} "
                        f"to Frame {frame}."
                    )

            # ==================================
            # UNMAP A PAGE
            # ==================================

            elif choice == "2":

                page = _read_integer(
                    "Page number: ",
                    minimum=0,
                    maximum=page_count - 1,
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                if not table.is_present(page):

                    output_fn(
                        f"Page {page} "
                        f"is already unmapped."
                    )

                else:

                    table.unmap_page(page)

                    output_fn(
                        f"Unmapped Page {page}."
                    )

            # ==================================
            # DISPLAY PAGE TABLE
            # ==================================

            elif choice == "3":

                _show_page_table(
                    table,
                    output_fn,
                )

            # ==================================
            # ADDRESS TRANSLATION
            # ==================================

            elif choice == "4":

                address = _read_integer(
                    "Logical address: ",
                    minimum=0,
                    maximum=(
                        translator.logical_memory_size
                        - 1
                    ),
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                try:

                    result = translator.translate(
                        address
                    )

                except PageFaultError as error:

                    output_fn(
                        f"Page fault: page "
                        f"{error.page_number} "
                        f"is not present."
                    )

                else:

                    output_fn("")
                    output_fn(
                        "ADDRESS TRANSLATION"
                    )

                    output_fn(
                        f"Logical Address: "
                        f"{result.logical_address}"
                    )

                    output_fn(
                        f"Page Number: "
                        f"{result.page_number}"
                    )

                    output_fn(
                        f"Offset: "
                        f"{result.offset}"
                    )

                    output_fn(
                        f"Frame Number: "
                        f"{result.frame_number}"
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

            # ==================================
            # EXIT AND INVALID OPTIONS
            # ==================================

            elif choice == "0":

                output_fn(
                    "Returning to main menu."
                )

                return

            else:

                output_fn(
                    "Invalid option. "
                    "Please try again."
                )

    except (EOFError, KeyboardInterrupt):

        output_fn(
            "\nReturning to main menu."
        )