
from pathlib import Path

from esinos.filesystem.core.filesystem import FileSystem
from esinos.filesystem.analysis.consistency import check_filesystem
from esinos.filesystem.storage.persistence import replace_image
from esinos.filesystem.storage.superblock import Superblock
from esinos.filesystem.storage.superblock import SUPERBLOCK_SIZE
from esinos.filesystem.storage.superblock import DISK_SIZE

from esinos.ui.filesystem.filesystem_report import (
    render_file_listing,
    render_inode_table,
    render_block_bitmap,
    render_disk_map,
    render_filesystem_statistics,
    render_consistency_report,
)

from esinos.ui.common.prompts import read_prompt as _esinos_prompt

from esinos.ui.common.feedback import emit_feedback as _esinos_feedback


DEFAULT_DISK_PATH = Path("esinos.disk")
MENU_WIDTH = 64


def _show_menu(path: Path, output_fn) -> None:
    """Display the file system laboratory menu."""

    output_fn("\n" + "=" * MENU_WIDTH)
    output_fn("ESINOS | INODE-BASED FILE SYSTEM LABORATORY")
    output_fn("=" * MENU_WIDTH)
    output_fn(f"Disk: {path}")

    output_fn("\nFILE OPERATIONS")
    output_fn("[1] Create File")
    output_fn("[2] Read File")
    output_fn("[3] Write File")
    output_fn("[4] Delete File")
    output_fn("[5] List Files")

    output_fn("\nDISK INSPECTION")
    output_fn("[6] Show Inode Table")
    output_fn("[7] Show Block Bitmap")
    output_fn("[8] Show Disk Map")
    output_fn("[9] Disk Statistics")
    output_fn("[10] Check File System Consistency")

    output_fn("\nDISK ADMINISTRATION")
    output_fn("[11] Format Virtual Disk")
    output_fn("[0] Back to Main Menu")
    output_fn("=" * MENU_WIDTH)


def _initialize_disk(path: Path, output_fn) -> None:
    """Open an existing disk or create a missing one."""

    try:
        try:
            FileSystem.open(path)

        except FileNotFoundError:
            FileSystem.create(path)
            output_fn("New virtual disk created.")

        else:
            output_fn("Existing virtual disk opened.")

    except (OSError, ValueError) as error:
        output_fn(f"Disk initialization error: {error}")
        output_fn("Use option 10 to diagnose the disk.")


def _show_inode(inode, output_fn) -> None:
    """Display metadata after a successful operation."""

    output_fn(f"Inode: {inode.inode_number}")
    output_fn(f"File Size: {inode.size} B")
    output_fn(f"Blocks: {inode.blocks}")
    output_fn(f"Allocated Space: {inode.allocated_space} B")


def _create_file(fs, input_fn, output_fn, *, visual=None) -> None:
    name = _esinos_prompt(input_fn, output_fn, 'filesystem', "Filename: ")
    content = _esinos_prompt(input_fn, output_fn, 'filesystem', "File content: ").encode("utf-8")

    inode = fs.create_file(name, content)

    if visual is not None:

        from esinos.ui.filesystem.filesystem_report import (
            build_file_operation_result,
        )

        visual(
            build_file_operation_result,
            "create",
            name,
            inode,
        )

        return

    _esinos_feedback(input_fn, output_fn, 'success', "File created successfully.")
    _show_inode(inode, output_fn)


def _read_file(fs, input_fn, output_fn, *, visual=None) -> None:
    name = _esinos_prompt(input_fn, output_fn, 'filesystem', "Filename: ")

    content = fs.read_file(name)

    if visual is not None:

        from esinos.ui.filesystem.filesystem_report import (
            build_file_content_viewer,
        )

        visual(
            build_file_content_viewer,
            name,
            content,
        )

        return

    output_fn(f"File Size: {len(content)} B")

    if not content:
        _esinos_feedback(input_fn, output_fn, 'info', "File is empty.")
        return

    try:
        text = content.decode("utf-8")

    except UnicodeDecodeError:
        output_fn("Binary content (hexadecimal):")
        output_fn(content.hex(" "))

    else:
        # repr() safely displays control characters.
        output_fn("File content (UTF-8):")
        output_fn(repr(text))


def _write_file(fs, input_fn, output_fn, *, visual=None) -> None:
    name = _esinos_prompt(input_fn, output_fn, 'filesystem', "Filename: ")
    content = _esinos_prompt(input_fn, output_fn, 'filesystem', "New file content: ").encode("utf-8")

    inode = fs.write_file(name, content)

    if visual is not None:

        from esinos.ui.filesystem.filesystem_report import (
            build_file_operation_result,
        )

        visual(
            build_file_operation_result,
            "write",
            name,
            inode,
        )

        return

    _esinos_feedback(input_fn, output_fn, 'success', "File updated successfully.")
    _show_inode(inode, output_fn)


def _delete_file(fs, input_fn, output_fn, *, visual=None) -> None:
    name = _esinos_prompt(input_fn, output_fn, 'filesystem', "Filename: ")

    # Validate that the file exists before confirmation.
    fs.get_inode(name)

    if visual is not None:

        from esinos.ui.filesystem.filesystem_report import (
            build_operation_notice,
        )

        visual(
            build_operation_notice,
            "DELETE FILE",
            f"Delete {name!r} and release its inode and blocks.",
            "warning",
        )

    confirmation = _esinos_prompt(input_fn, output_fn, 'filesystem',
        f"Delete {name!r}? [y/N]: "
    ).strip().lower()

    if confirmation != "y":
        if visual is None:

            _esinos_feedback(input_fn, output_fn, 'warning', "Deletion cancelled.")

        else:

            visual(
                build_operation_notice,
                "OPERATION CANCELLED",
                "Deletion cancelled.",
                "warning",
            )

        return

    inode = fs.delete_file(name)

    if visual is not None:

        from esinos.ui.filesystem.filesystem_report import (
            build_file_operation_result,
        )

        visual(
            build_file_operation_result,
            "delete",
            name,
            inode,
        )

        return

    _esinos_feedback(input_fn, output_fn, 'success', "File deleted successfully.")
    output_fn(f"Released Inode: {inode.inode_number}")
    output_fn(f"Released Blocks: {inode.blocks}")
    output_fn(f"Recovered Space: {inode.allocated_space} B")


def _format_disk(fs, input_fn, output_fn, *, visual=None) -> None:
    """Reset a valid disk after explicit confirmation."""

    # Verify the current image before requesting confirmation.
    fs.get_statistics()

    if visual is None:

        output_fn("WARNING: All files on this virtual disk will be deleted.")

    else:

        from esinos.ui.filesystem.filesystem_report import (
            build_operation_notice,
        )

        visual(
            build_operation_notice,
            "FORMAT VIRTUAL DISK",
            f"WARNING: All files on {str(fs.path)!r} will be deleted.",
            "error",
        )

    confirmation = _esinos_prompt(input_fn, output_fn, 'filesystem',
        "Type FORMAT to confirm: "
    )

    if confirmation != "FORMAT":
        if visual is None:

            _esinos_feedback(input_fn, output_fn, 'warning', "Formatting cancelled.")

        else:

            visual(
                build_operation_notice,
                "OPERATION CANCELLED",
                "Formatting cancelled.",
                "warning",
            )

        return

    # Prepare a canonical, empty ESINOS image.
    image = (
        Superblock().to_bytes()
        + bytes(DISK_SIZE - SUPERBLOCK_SIZE)
    )

    # Revalidate the disk before replacing it.
    fs.get_statistics()

    # Use the atomic persistence layer.
    replace_image(fs.path, image)

    if visual is None:

        _esinos_feedback(input_fn, output_fn, 'success', "Virtual disk formatted successfully.")

    else:

        visual(
            build_operation_notice,
            "FORMAT COMPLETE",
            "Virtual disk formatted successfully.",
            "success",
        )


def run_filesystem_menu(
    *,
    disk_path: str | Path = DEFAULT_DISK_PATH,
    input_fn=input,
    output_fn=print,
) -> None:
    """Run the interactive ESINOS file system laboratory."""

    from esinos.ui.common.console import (
        get_interactive_console,
    )

    from esinos.ui.filesystem.filesystem_report import (
        build_filesystem_home,
        build_visual_file_listing,
        build_visual_inode_table,
        build_visual_disk_map,
        build_visual_block_bitmap,
        build_visual_filesystem_statistics,
        build_visual_consistency_report,
        build_operation_notice,
    )

    console = get_interactive_console(input_fn, output_fn)

    def width():
        return min(console.width, 112)

    def display(renderable):
        console.print()
        console.print(renderable, width=width())
        console.print()

    def visual(builder, *args):

        display(
            builder(*args, width=width())
        )

    def show_home(path):

        # Read-only inspection of the current disk.
        # A failed inspection must not block diagnostics.

        try:

            fs = FileSystem.open(path)

            dashboard = build_filesystem_home(
                path,
                fs=fs,
                width=width(),
            )

        except (OSError, ValueError, TypeError) as error:

            dashboard = build_filesystem_home(
                path,
                error=error,
                width=width(),
            )

        display(dashboard)

    path = Path(disk_path).absolute()

    operations = {
        "1": _create_file,
        "2": _read_file,
        "3": _write_file,
        "4": _delete_file,
        "11": _format_disk,
    }

    reports = {
        "5": render_file_listing,
        "6": render_inode_table,
        "7": render_block_bitmap,
        "8": render_disk_map,
        "9": render_filesystem_statistics,
    }

    try:
        _initialize_disk(path, output_fn)

        while True:
            if console is None:
                _show_menu(path, output_fn)
            else:
                show_home(path)

            choice = _esinos_prompt(input_fn, output_fn, 'filesystem',
                "Select an option: "
            ).strip()

            if choice == "0":
                _esinos_feedback(input_fn, output_fn, 'info', "Returning to main menu.")
                return

            try:
                # Independent diagnostic: works even when
                # normal file system opening is impossible.
                if choice == "10":
                    report = check_filesystem(path)
                    if console is None:

                        output_fn(
                            render_consistency_report(report)
                        )

                    else:

                        display(
                            build_visual_consistency_report(
                                report,
                                width=width(),
                            )
                        )

                elif choice in operations:
                    fs = FileSystem.open(path)

                    operations[choice](
                        fs,
                        input_fn,
                        output_fn,
                        visual=(
                            visual
                            if console is not None
                            else None
                        ),
                    )

                elif choice in reports:
                    fs = FileSystem.open(path)
                    visual_reports = {
                        "5": build_visual_file_listing,
                        "6": build_visual_inode_table,
                        "7": build_visual_block_bitmap,
                        "8": build_visual_disk_map,
                        "9": build_visual_filesystem_statistics,
                    }

                    if console is not None and choice in visual_reports:

                        display(
                            visual_reports[choice](
                                fs,
                                width=width(),
                            )
                        )

                    else:

                        output_fn(reports[choice](fs))

                else:
                    _esinos_feedback(input_fn, output_fn, 'warning',
                        "Invalid option. Please try again."
                    )

            except (OSError, ValueError, TypeError) as error:
                if console is None:

                    _esinos_feedback(input_fn, output_fn, 'error', f"Error: {error}")

                else:

                    visual(
                        build_operation_notice,
                        "OPERATION FAILED",
                        str(error),
                        "error",
                    )

    except (EOFError, KeyboardInterrupt):
        _esinos_feedback(input_fn, output_fn, 'info', "\nReturning to main menu.")
