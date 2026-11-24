from pathlib import Path
import hashlib

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn


DRAWING_TAG = qn("w:drawing")
BLIP_TAG = qn("a:blip")
DOCPR_TAG = qn("wp:docPr")
EXTENT_TAG = qn("wp:extent")

RELATIONSHIP_EMBED = qn("r:embed")

# Word drawing measurements use EMUs.
EMU_PER_INCH = 914400


# =========================================================
# BASIC DETECTION
# =========================================================

def paragraph_has_image(paragraph):
    """
    Return True when a paragraph contains at least
    one embedded Word drawing/image.
    """

    return bool(
        paragraph._element.iter(
            DRAWING_TAG
        )
    )


# =========================================================
# ACCESSIBILITY METADATA
# =========================================================

def _get_alt_text(drawing):
    """
    Extract Word accessibility metadata when available.

    Word normally stores image title/description on
    wp:docPr.
    """

    for element in drawing.iter():

        if element.tag != DOCPR_TAG:
            continue

        title = (
            element.get("title")
            or ""
        ).strip()

        description = (
            element.get("descr")
            or ""
        ).strip()

        name = (
            element.get("name")
            or ""
        ).strip()

        return {
            "title": (
                title
                or None
            ),
            "description": (
                description
                or None
            ),
            "name": (
                name
                or None
            ),
        }

    return {
        "title": None,
        "description": None,
        "name": None,
    }


# =========================================================
# RELATIONSHIP
# =========================================================

def _get_relationship_id(drawing):
    """
    Find the relationship ID pointing from the
    document XML to the embedded image.
    """

    for element in drawing.iter():

        if element.tag != BLIP_TAG:
            continue

        relationship_id = (
            element.get(
                RELATIONSHIP_EMBED
            )
        )

        if relationship_id:
            return relationship_id

    return None


# =========================================================
# DISPLAY SIZE
# =========================================================

def _get_display_size(drawing):
    """
    Read the size Word uses to display the image.

    Word stores drawing dimensions in EMUs:

        914400 EMU = 1 inch

    These are display dimensions, not necessarily the
    original pixel dimensions of the image.
    """

    for element in drawing.iter():

        if element.tag != EXTENT_TAG:
            continue

        cx = element.get("cx")
        cy = element.get("cy")

        try:
            width_emu = (
                int(cx)
                if cx is not None
                else None
            )

            height_emu = (
                int(cy)
                if cy is not None
                else None
            )

        except (
            TypeError,
            ValueError,
        ):
            return {
                "width_emu": None,
                "height_emu": None,
                "width_inches": None,
                "height_inches": None,
            }

        width_inches = (
            width_emu
            / EMU_PER_INCH
            if width_emu is not None
            else None
        )

        height_inches = (
            height_emu
            / EMU_PER_INCH
            if height_emu is not None
            else None
        )

        return {
            "width_emu": (
                width_emu
            ),
            "height_emu": (
                height_emu
            ),
            "width_inches": (
                round(
                    width_inches,
                    4,
                )
                if width_inches
                is not None
                else None
            ),
            "height_inches": (
                round(
                    height_inches,
                    4,
                )
                if height_inches
                is not None
                else None
            ),
        }

    return {
        "width_emu": None,
        "height_emu": None,
        "width_inches": None,
        "height_inches": None,
    }


# =========================================================
# ALIGNMENT
# =========================================================

def _paragraph_alignment(
    paragraph,
):
    """
    Resolve the effective Word paragraph alignment used
    by an inline image.

    Resolution order:

        1. direct paragraph formatting
        2. paragraph style
        3. base-style inheritance
        4. unresolved -> None

    python-docx returns None when alignment is inherited,
    so None must not immediately be interpreted as left.
    """

    def normalize(
        alignment,
    ):

        if (
            alignment
            == WD_ALIGN_PARAGRAPH.CENTER
        ):
            return "center"

        if (
            alignment
            == WD_ALIGN_PARAGRAPH.RIGHT
        ):
            return "right"

        if alignment in {
            WD_ALIGN_PARAGRAPH.JUSTIFY,
            WD_ALIGN_PARAGRAPH.DISTRIBUTE,
        }:
            return "justify"

        if (
            alignment
            == WD_ALIGN_PARAGRAPH.LEFT
        ):
            return "left"

        return None

    # =====================================================
    # DIRECT PARAGRAPH FORMATTING
    # =====================================================

    resolved = normalize(
        paragraph.alignment
    )

    if resolved is not None:
        return resolved

    # =====================================================
    # STYLE INHERITANCE
    # =====================================================

    style = (
        paragraph.style
    )

    visited = set()

    while style is not None:

        style_id = id(
            style
        )

        if style_id in visited:
            break

        visited.add(
            style_id
        )

        paragraph_format = (
            style.paragraph_format
        )

        resolved = normalize(
            paragraph_format.alignment
        )

        if resolved is not None:
            return resolved

        style = (
            style.base_style
        )

    # =====================================================
    # XML FALLBACK
    # =====================================================
    #
    # In unusual DOCX files, direct w:jc formatting may be
    # present even when python-docx does not expose it as
    # expected.
    # =====================================================

    p_pr = (
        paragraph._p.pPr
    )

    if (
        p_pr is not None
        and p_pr.jc is not None
    ):

        value = (
            p_pr.jc.val
        )

        resolved = normalize(
            value
        )

        if resolved is not None:
            return resolved

    # =====================================================
    # DEFAULT
    # =====================================================

    # No explicit or inherited alignment was found.
    # Preserve the unknown state rather than inventing
    # a left alignment.

    return None


# =========================================================
# FILE EXTENSION
# =========================================================

def _safe_extension(part):
    """
    Determine a useful file extension for an image.
    """

    filename = Path(
        str(
            part.partname
        )
    ).name

    suffix = Path(
        filename
    ).suffix

    if suffix:
        return suffix.lower()

    content_type = (
        part.content_type
        or ""
    ).lower()

    mapping = {
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/gif": ".gif",
        "image/webp": ".webp",
        "image/svg+xml": ".svg",
    }

    return mapping.get(
        content_type,
        ".bin",
    )


# =========================================================
# IMAGE EXTRACTION
# =========================================================

def extract_images_from_paragraph(
    paragraph,
    output_directory=None,
):
    """
    Extract embedded images from a Word paragraph.

    In addition to the original image bytes, preserve
    presentation information from Word:

        width_inches
        height_inches
        width_emu
        height_emu
        alignment

    This allows CourseCraft to reproduce approximately
    the same visual hierarchy when generating Canvas
    content.

    Example result:

        {
            "relationship_id": "rId5",
            "filename": "...",
            "content_type": "image/png",

            "title": "...",
            "alt_text": "...",
            "word_name": "...",

            "width_inches": 1.25,
            "height_inches": 1.40,
            "alignment": "left",

            "path": None,
            "bytes": b"...",
        }
    """

    images = []

    drawings = list(
        paragraph._element.iter(
            DRAWING_TAG
        )
    )

    paragraph_alignment = (
        _paragraph_alignment(
            paragraph
        )
    )

    for index, drawing in enumerate(
        drawings,
        start=1,
    ):

        relationship_id = (
            _get_relationship_id(
                drawing
            )
        )

        if not relationship_id:
            continue

        relationship = (
            paragraph.part.rels.get(
                relationship_id
            )
        )

        if relationship is None:
            continue

        image_part = (
            relationship.target_part
        )

        blob = (
            image_part.blob
        )

        metadata = (
            _get_alt_text(
                drawing
            )
        )

        size = (
            _get_display_size(
                drawing
            )
        )

        digest = (
            hashlib.sha256(
                blob
            ).hexdigest()[
                :12
            ]
        )

        extension = (
            _safe_extension(
                image_part
            )
        )

        filename = (
            "coursecraft_image_"
            + digest
            + extension
        )

        saved_path = None

        if output_directory:

            output_path = Path(
                output_directory
            )

            output_path.mkdir(
                parents=True,
                exist_ok=True,
            )

            saved_path = (
                output_path
                / filename
            )

            saved_path.write_bytes(
                blob
            )

        images.append(
            {
                "relationship_id": (
                    relationship_id
                ),

                "filename": (
                    filename
                ),

                "content_type": (
                    image_part.content_type
                ),

                "title": (
                    metadata[
                        "title"
                    ]
                ),

                "alt_text": (
                    metadata[
                        "description"
                    ]
                ),

                "word_name": (
                    metadata[
                        "name"
                    ]
                ),

                # -----------------------------------------
                # WORD DISPLAY METADATA
                # -----------------------------------------

                "width_emu": (
                    size[
                        "width_emu"
                    ]
                ),

                "height_emu": (
                    size[
                        "height_emu"
                    ]
                ),

                "width_inches": (
                    size[
                        "width_inches"
                    ]
                ),

                "height_inches": (
                    size[
                        "height_inches"
                    ]
                ),

                "alignment": (
                    paragraph_alignment
                ),

                # -----------------------------------------
                # ASSET DATA
                # -----------------------------------------

                "path": (
                    str(
                        saved_path
                    )
                    if saved_path
                    else None
                ),

                "bytes": (
                    blob
                ),
            }
        )

    return images