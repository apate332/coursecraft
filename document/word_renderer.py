from pathlib import Path
import subprocess
import tempfile


def render_docx_to_pdf(
    docx_path,
):
    """
    Render a DOCX through Microsoft Word for macOS.

    Returns:

        {
            "pdf_path": Path,
            "temporary_directory": TemporaryDirectory,
        }

    The caller must keep temporary_directory alive while
    using pdf_path and call cleanup() when finished.

    Word is used because grouped DrawingML objects cannot
    be reconstructed faithfully from the embedded raster
    media alone.
    """

    source = Path(
        docx_path
    ).resolve()

    if not source.exists():
        raise FileNotFoundError(
            f"DOCX file does not exist: {source}"
        )

    temporary_directory = (
        tempfile.TemporaryDirectory()
    )

    output = (
        Path(
            temporary_directory.name
        )
        / "word_render.pdf"
    )

    # Pass paths through argv rather than interpolating them
    # into AppleScript source. This safely supports spaces,
    # apostrophes, and other filename characters.

    script = r'''
on run argv

    set sourcePath to item 1 of argv
    set outputPath to item 2 of argv

    tell application "Microsoft Word"

        activate

        open file name sourcePath

        delay 2

        set sourceDocument to active document

        save as sourceDocument ¬
            file name outputPath ¬
            file format format PDF

        close sourceDocument saving no

    end tell

end run
'''

    try:

        result = subprocess.run(
            [
                "osascript",
                "-e",
                script,
                str(source),
                str(output),
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )

    except subprocess.TimeoutExpired:

        temporary_directory.cleanup()

        raise RuntimeError(
            "Microsoft Word did not finish rendering "
            "the DOCX within 120 seconds."
        )

    if result.returncode != 0:

        temporary_directory.cleanup()

        message = (
            result.stderr.strip()
            or result.stdout.strip()
            or "Unknown Microsoft Word rendering error."
        )

        raise RuntimeError(
            "Microsoft Word could not render the "
            f"DOCX to PDF: {message}"
        )

    if (
        not output.exists()
        or output.stat().st_size == 0
    ):

        temporary_directory.cleanup()

        raise RuntimeError(
            "Microsoft Word completed without creating "
            "a usable PDF."
        )

    return {
        "pdf_path": output,
        "temporary_directory": (
            temporary_directory
        ),
    }
