from pathlib import Path
import os
import shutil
import subprocess
import tempfile

from document.grouped_drawing_renderer import (
    grouped_drawing_assets,
    render_grouped_drawings,
    suspicious_grouped_renders,
    merge_rendered_grouped_drawings,
    merge_resolved_assets_into_blocks,
)

from document.libreoffice_preparer import (
    prepare_selected_grouped_drawings,
)


# =========================================================
# LIBREOFFICE DISCOVERY
# =========================================================

def find_libreoffice():
    """
    Find a usable LibreOffice executable.

    Supports:

    - explicit COURSECRAFT_LIBREOFFICE environment variable
    - Linux / cloud soffice
    - macOS LibreOffice application
    - current local development copy on Desktop
    """

    explicit = os.environ.get(
        "COURSECRAFT_LIBREOFFICE"
    )

    candidates = [
        explicit,
        shutil.which("soffice"),
        shutil.which("libreoffice"),
        (
            "/Applications/LibreOffice.app/"
            "Contents/MacOS/soffice"
        ),
        str(
            Path.home()
            / "Desktop"
            / "LibreOffice.app"
            / "Contents"
            / "MacOS"
            / "soffice"
        ),
    ]

    for candidate in candidates:

        if not candidate:
            continue

        path = Path(candidate)

        if (
            path.exists()
            and os.access(
                path,
                os.X_OK,
            )
        ):
            return path

    raise RuntimeError(
        "LibreOffice is required to render complex "
        "Word grouped drawings, but no LibreOffice "
        "executable was found."
    )


# =========================================================
# DOCX -> PDF
# =========================================================

def render_docx_with_libreoffice(
    docx_path,
    output_directory,
    *,
    libreoffice_path=None,
    timeout=120,
):
    """
    Render a DOCX to PDF with headless LibreOffice.
    """

    source = Path(
        docx_path
    ).resolve()

    output_directory = Path(
        output_directory
    ).resolve()

    if not source.exists():
        raise FileNotFoundError(
            f"DOCX does not exist: {source}"
        )

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    executable = (
        Path(libreoffice_path)
        if libreoffice_path
        else find_libreoffice()
    )

    try:

        result = subprocess.run(
            [
                str(executable),
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                str(output_directory),
                str(source),
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )

    except subprocess.TimeoutExpired as error:

        raise RuntimeError(
            "LibreOffice did not finish rendering "
            f"the DOCX within {timeout} seconds."
        ) from error

    if result.returncode != 0:

        message = (
            result.stderr.strip()
            or result.stdout.strip()
            or "Unknown LibreOffice rendering error."
        )

        raise RuntimeError(
            "LibreOffice could not render the DOCX: "
            + message
        )

    pdf_path = (
        output_directory
        / (
            source.stem
            + ".pdf"
        )
    )

    if (
        not pdf_path.exists()
        or pdf_path.stat().st_size == 0
    ):

        raise RuntimeError(
            "LibreOffice completed without creating "
            "a usable PDF."
        )

    return pdf_path


# =========================================================
# CLOUD GROUPED-DRAWING RESOLUTION
# =========================================================

def resolve_grouped_drawings_cloud(
    docx_path,
    extracted,
    *,
    maximum_aspect_factor=1.25,
    libreoffice_path=None,
):
    """
    Resolve Word grouped drawings using a cloud-compatible
    two-pass LibreOffice strategy.

    PASS 1
        Original DOCX -> LibreOffice PDF
        -> grouped-drawing renderer
        -> geometry integrity validation

    PASS 2, only when required
        Protect suspicious grouped drawings in a temporary
        DOCX copy -> LibreOffice PDF -> rerender everything
        -> geometry integrity validation

    Returns a new extracted-document dictionary with
    resolved assets and blocks.

    The caller's original extracted dictionary and source
    DOCX are not mutated.
    """

    assets = list(
        extracted.get(
            "assets",
            [],
        )
    )

    blocks = list(
        extracted.get(
            "blocks",
            [],
        )
    )

    grouped = grouped_drawing_assets(
        assets
    )

    # No grouped drawings means no LibreOffice work is
    # necessary at all.

    if not grouped:

        return {
            "extracted": {
                **extracted,
                "assets": assets,
                "blocks": blocks,
            },

            "render_result": None,

            "diagnostics": {
                "grouped_drawings": 0,
                "first_pass_suspicious": [],
                "second_pass_required": False,
                "final_rendered": 0,
                "final_unresolved": 0,
                "final_suspicious": [],
            },
        }

    with tempfile.TemporaryDirectory() as temp_dir:

        temp_dir = Path(
            temp_dir
        )

        # =============================================
        # PASS 1
        # =============================================

        first_pdf_dir = (
            temp_dir
            / "first_pdf"
        )

        first_pdf = render_docx_with_libreoffice(
            docx_path,
            first_pdf_dir,
            libreoffice_path=(
                libreoffice_path
            ),
        )

        first_result = render_grouped_drawings(
            first_pdf,
            assets,
            blocks,
        )

        first_suspicious = (
            suspicious_grouped_renders(
                assets,
                first_result,
                maximum_aspect_factor=(
                    maximum_aspect_factor
                ),
            )
        )

        first_suspicious_ids = [
            item["asset_id"]
            for item in first_suspicious
        ]

        # An unresolved drawing also requires recovery,
        # even when no rendered PNG exists for the
        # integrity checker to inspect.

        recovery_ids = set(
            first_suspicious_ids
        )

        recovery_ids.update(
            item.get("asset_id")
            for item in first_result.get(
                "unresolved",
                [],
            )
            if item.get("asset_id")
        )

        final_result = first_result
        second_pass_required = bool(
            recovery_ids
        )

        # =============================================
        # PASS 2 — SELECTIVE PROTECTION
        # =============================================

        if second_pass_required:

            protected_docx = (
                temp_dir
                / "protected"
                / "coursecraft_render.docx"
            )

            prepare_selected_grouped_drawings(
                docx_path,
                protected_docx,
                assets,
                recovery_ids,
            )

            second_pdf_dir = (
                temp_dir
                / "second_pdf"
            )

            second_pdf = render_docx_with_libreoffice(
                protected_docx,
                second_pdf_dir,
                libreoffice_path=(
                    libreoffice_path
                ),
            )

            final_result = render_grouped_drawings(
                second_pdf,
                assets,
                blocks,
            )

        # =============================================
        # FINAL INTEGRITY
        # =============================================

        final_suspicious = (
            suspicious_grouped_renders(
                assets,
                final_result,
                maximum_aspect_factor=(
                    maximum_aspect_factor
                ),
            )
        )

        final_suspicious_ids = [
            item["asset_id"]
            for item in final_suspicious
        ]

        final_unresolved = list(
            final_result.get(
                "unresolved",
                [],
            )
            or []
        )

        if (
            final_unresolved
            or final_suspicious_ids
        ):

            unresolved_ids = [
                item.get("asset_id")
                for item in final_unresolved
                if item.get("asset_id")
            ]

            raise RuntimeError(
                "CourseCraft could not faithfully render "
                "all grouped Word drawings. "
                "Unresolved: "
                f"{unresolved_ids}; "
                "suspicious: "
                f"{final_suspicious_ids}."
            )

        # =============================================
        # MERGE INTO CANONICAL DOCUMENT
        # =============================================

        resolved_assets = (
            merge_rendered_grouped_drawings(
                assets,
                final_result,
            )
        )

        resolved_blocks = (
            merge_resolved_assets_into_blocks(
                blocks,
                resolved_assets,
            )
        )

        resolved_extracted = {
            **extracted,
            "assets": resolved_assets,
            "blocks": resolved_blocks,
        }

        return {
            "extracted": resolved_extracted,

            "render_result": final_result,

            "diagnostics": {
                "grouped_drawings": len(
                    grouped
                ),

                "first_pass_suspicious": (
                    first_suspicious_ids
                ),

                "second_pass_required": (
                    second_pass_required
                ),

                "recovery_ids": sorted(
                    recovery_ids
                ),

                "final_rendered": len(
                    final_result.get(
                        "rendered",
                        {},
                    )
                ),

                "final_unresolved": len(
                    final_unresolved
                ),

                "final_suspicious": (
                    final_suspicious_ids
                ),
            },
        }
