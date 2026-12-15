from pathlib import Path
from io import BytesIO
import hashlib

from PIL import Image

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn


DRAWING_TAG = qn("w:drawing")
BLIP_TAG = qn("a:blip")
SOURCE_RECT_TAG = qn("a:srcRect")
DOCPR_TAG = qn("wp:docPr")
EXTENT_TAG = qn("wp:extent")
GRAPHIC_DATA_TAG = qn("a:graphicData")

RELATIONSHIP_EMBED = qn("r:embed")

# DrawingML visual representations.
WORD_GROUP_URI = (
    "http://schemas.microsoft.com/"
    "office/word/2010/wordprocessingGroup"
)

PICTURE_URI = (
    "http://schemas.openxmlformats.org/"
    "drawingml/2006/picture"
)

# Word drawing measurements use EMUs.
EMU_PER_INCH = 914400


def _png_pixel_size(
    blob,
):
    """
    Return intrinsic PNG pixel dimensions when available.

    PNG stores width and height in the IHDR chunk:

        signature : 8 bytes
        length    : 4 bytes
        type      : 4 bytes
        width     : 4 bytes
        height    : 4 bytes

    Returns:

        (width_px, height_px)

    or:

        (None, None)
    """

    if not blob:
        return (
            None,
            None,
        )

    data = bytes(
        blob
    )

    png_signature = (
        b"\x89PNG\r\n\x1a\n"
    )

    if (
        len(data) < 24
        or not data.startswith(
            png_signature
        )
        or data[12:16] != b"IHDR"
    ):
        return (
            None,
            None,
        )

    width = int.from_bytes(
        data[16:20],
        "big",
    )

    height = int.from_bytes(
        data[20:24],
        "big",
    )

    return (
        width,
        height,
    )


# =========================================================
# BASIC DETECTION
# =========================================================

def paragraph_has_image(paragraph):
    """
    Return True when a paragraph contains at least
    one embedded Word drawing/image.
    """

    return any(
        True
        for _ in paragraph._element.iter(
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
# WORD VISUAL REPRESENTATION
# =========================================================

def drawing_visual_type(
    drawing,
):
    """
    Classify one Word ``w:drawing`` by its DrawingML
    representation.

    Returns:

        "grouped_drawing"
        "picture"
        "unknown"

    A grouped drawing is a real Word visual assembled from
    shapes, connectors, text boxes, and other DrawingML
    objects. It may coexist with a tiny raster fallback in
    the same paragraph.

    Classification is based on the source DrawingML URI,
    not filenames, relationship IDs, subjects, or document-
    specific content.
    """

    if drawing is None:
        return "unknown"

    for element in drawing.iter():

        if (
            element.tag
            != GRAPHIC_DATA_TAG
        ):
            continue

        uri = str(
            element.get("uri")
            or ""
        ).strip()

        if uri == WORD_GROUP_URI:
            return "grouped_drawing"

        if uri == PICTURE_URI:
            return "picture"

        return "unknown"

    return "unknown"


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
# SOURCE IMAGE CROP
# =========================================================

def _get_crop(drawing):
    """
    Extract Word DrawingML source-image cropping.

    ``a:srcRect`` values are stored in 1/1000 of one
    percent, where 100000 represents 100%.

    The values describe how much Word removes from each
    side of the original embedded image before displaying
    the drawing.
    """

    for element in drawing.iter():

        if element.tag != SOURCE_RECT_TAG:
            continue

        def crop_value(name):

            raw = element.get(
                name
            )

            if raw is None:
                return 0

            try:
                return int(
                    raw
                )

            except (
                TypeError,
                ValueError,
            ):
                return 0

        return {
            "left": crop_value("l"),
            "top": crop_value("t"),
            "right": crop_value("r"),
            "bottom": crop_value("b"),
        }

    return {
        "left": 0,
        "top": 0,
        "right": 0,
        "bottom": 0,
    }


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


def _is_suspicious_placeholder(
    *,
    pixel_width,
    pixel_height,
    width_inches,
    height_inches,
    alt_text,
):
    """
    Detect an image occurrence whose embedded raster is
    implausibly small for the way Word presents it.

    This is intentionally conservative.

    A tiny image alone is not considered broken. The
    occurrence must also:

        - be displayed at a substantial size in Word
        - have meaningful accessibility text

    This catches source-document placeholders without
    making assumptions about filenames, subjects, figures,
    or individual curriculum documents.
    """

    tiny_raster = (
        pixel_width is not None
        and pixel_height is not None
        and pixel_width <= 2
        and pixel_height <= 2
    )

    substantial_display = (
        width_inches is not None
        and height_inches is not None
        and (
            width_inches >= 0.5
            or height_inches >= 0.5
        )
    )

    meaningful_alt_text = bool(
        str(
            alt_text
            or ""
        ).strip()
    )

    return (
        tiny_raster
        and substantial_display
        and meaningful_alt_text
    )


# =========================================================
# PHYSICAL SOURCE-IMAGE CROP
# =========================================================

def _apply_source_crop(
    blob,
    crop,
):
    """
    Physically apply a Word DrawingML source crop.

    Word stores ``a:srcRect`` values in 1/1000 of one
    percent. A cropped drawing may therefore reference a
    large sprite/contact-sheet image while displaying only
    one small region of that source.

    Returns:

        bytes
        content_type
        extension
        pixel_width
        pixel_height
        source_was_cropped

    Uncropped images retain their original bytes elsewhere
    in the extraction path. Cropped images are emitted as
    PNG so Canvas receives the exact visible region rather
    than depending on CSS cropping.
    """

    crop = (
        crop
        or {}
    )

    left_crop = int(
        crop.get("left")
        or 0
    )

    top_crop = int(
        crop.get("top")
        or 0
    )

    right_crop = int(
        crop.get("right")
        or 0
    )

    bottom_crop = int(
        crop.get("bottom")
        or 0
    )

    has_crop = any(
        (
            left_crop,
            top_crop,
            right_crop,
            bottom_crop,
        )
    )

    if not has_crop:
        return None

    try:

        with Image.open(
            BytesIO(blob)
        ) as source_image:

            source_image.load()

            width, height = (
                source_image.size
            )

            left = round(
                width
                * left_crop
                / 100000
            )

            top = round(
                height
                * top_crop
                / 100000
            )

            right = round(
                width
                * (
                    1
                    - right_crop
                    / 100000
                )
            )

            bottom = round(
                height
                * (
                    1
                    - bottom_crop
                    / 100000
                )
            )

            # Keep the crop box inside the source image.
            left = max(
                0,
                min(
                    left,
                    width - 1,
                ),
            )

            top = max(
                0,
                min(
                    top,
                    height - 1,
                ),
            )

            right = max(
                left + 1,
                min(
                    right,
                    width,
                ),
            )

            bottom = max(
                top + 1,
                min(
                    bottom,
                    height,
                ),
            )

            cropped = source_image.crop(
                (
                    left,
                    top,
                    right,
                    bottom,
                )
            )

            # Preserve transparency when present and use
            # lossless PNG for the derived Canvas asset.
            if cropped.mode not in {
                "RGB",
                "RGBA",
                "L",
                "LA",
            }:
                cropped = cropped.convert(
                    "RGBA"
                )

            output = BytesIO()

            cropped.save(
                output,
                format="PNG",
            )

            derived_blob = (
                output.getvalue()
            )

            return {
                "bytes": derived_blob,
                "content_type": "image/png",
                "extension": ".png",
                "pixel_width": cropped.width,
                "pixel_height": cropped.height,
                "source_was_cropped": True,
            }

    except Exception:
        # Extraction should remain conservative. If Word's
        # crop cannot be safely materialized, leave the
        # original image path available rather than losing
        # the source asset.
        return None


# =========================================================
# IMAGE EXTRACTION
# =========================================================

def drawing_relationship_id(
    drawing,
):
    """
    Return the embedded-image relationship ID for one
    Word drawing.

    This public wrapper allows ordered paragraph extraction
    to preserve drawing identity without duplicating image
    relationship logic.
    """

    return _get_relationship_id(
        drawing
    )


def _same_visual_occurrence(
    grouped,
    picture,
):
    """
    Return True when a grouped Word drawing and a raster
    picture are two representations of the same source
    visual occurrence.

    Word may store:

        real grouped DrawingML visual
        +
        tiny raster fallback

    in the same paragraph.

    Pair conservatively using presentation/accessibility
    identity rather than filenames or document-specific
    labels.
    """

    if not isinstance(grouped, dict):
        return False

    if not isinstance(picture, dict):
        return False

    if (
        grouped.get("visual_type")
        != "grouped_drawing"
    ):
        return False

    if not picture.get(
        "suspicious_placeholder",
        False,
    ):
        return False

    grouped_alt = str(
        grouped.get("alt_text")
        or ""
    ).strip()

    picture_alt = str(
        picture.get("alt_text")
        or ""
    ).strip()

    # The suspicious-placeholder detector already requires
    # meaningful alt text. Require exact accessibility
    # identity when pairing the two representations.
    if (
        not grouped_alt
        or grouped_alt != picture_alt
    ):
        return False

    def close_enough(
        left,
        right,
    ):
        if (
            left is None
            or right is None
        ):
            return False

        try:
            return (
                abs(
                    float(left)
                    - float(right)
                )
                <= 0.01
            )
        except (
            TypeError,
            ValueError,
        ):
            return False

    return (
        close_enough(
            grouped.get(
                "width_inches"
            ),
            picture.get(
                "width_inches"
            ),
        )
        and close_enough(
            grouped.get(
                "height_inches"
            ),
            picture.get(
                "height_inches"
            ),
        )
    )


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

        visual_type = (
            drawing_visual_type(
                drawing
            )
        )

        relationship_id = (
            _get_relationship_id(
                drawing
            )
        )

        # -------------------------------------------------
        # WORD GROUPED DRAWING
        # -------------------------------------------------
        #
        # A WordprocessingShape group may contain the real
        # source visual as text boxes, connectors, arrows,
        # and other DrawingML shapes rather than an embedded
        # raster image.
        #
        # Such a drawing therefore has no r:embed
        # relationship. Preserve it as a first-class visual
        # occurrence instead of silently discarding it.
        #
        # Rendering is intentionally deferred. This layer
        # records what Word actually contains.

        if visual_type == "grouped_drawing":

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

            images.append(
                {
                    "visual_type": (
                        "grouped_drawing"
                    ),

                    "relationship_id": None,

                    "filename": None,
                    "content_type": None,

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

                    "pixel_width": None,
                    "pixel_height": None,

                    "suspicious_placeholder": (
                        False
                    ),

                    "requires_render": True,

                    # Preserve the source DrawingML so a
                    # rendering backend can reproduce the
                    # visual later without reparsing the
                    # original DOCX.
                    "drawing_xml": (
                        drawing.xml
                    ),

                    "path": None,
                    "bytes": None,
                }
            )

            continue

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

        # ---------------------------------------------
        # WORD SOURCE CROP
        # ---------------------------------------------
        #
        # Word may display only a cropped region of the
        # embedded source image. This is common for resource
        # icons stored inside larger sprite/contact sheets.
        #
        # Materialize that crop before hashing, naming,
        # packaging, and rendering so Canvas receives the
        # exact visual Word displayed.

        crop = _get_crop(
            drawing
        )

        cropped_image = (
            _apply_source_crop(
                blob,
                crop,
            )
        )

        source_was_cropped = (
            cropped_image
            is not None
        )

        if source_was_cropped:

            blob = cropped_image[
                "bytes"
            ]

            pixel_width = (
                cropped_image[
                    "pixel_width"
                ]
            )

            pixel_height = (
                cropped_image[
                    "pixel_height"
                ]
            )

            derived_content_type = (
                cropped_image[
                    "content_type"
                ]
            )

            derived_extension = (
                cropped_image[
                    "extension"
                ]
            )

        else:

            (
                pixel_width,
                pixel_height,
            ) = _png_pixel_size(
                blob
            )

            derived_content_type = (
                image_part.content_type
            )

            derived_extension = None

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

        suspicious_placeholder = (
            _is_suspicious_placeholder(
                pixel_width=(
                    pixel_width
                ),
                pixel_height=(
                    pixel_height
                ),
                width_inches=(
                    size.get(
                        "width_inches"
                    )
                ),
                height_inches=(
                    size.get(
                        "height_inches"
                    )
                ),
                alt_text=(
                    metadata.get(
                        "description"
                    )
                ),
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
            derived_extension
            or _safe_extension(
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
                    derived_content_type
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
                # INTRINSIC IMAGE DIMENSIONS
                # -----------------------------------------

                "pixel_width": (
                    pixel_width
                ),

                "pixel_height": (
                    pixel_height
                ),

                # -----------------------------------------
                # WORD SOURCE CROP
                # -----------------------------------------

                "crop_left": crop.get(
                    "left",
                    0,
                ),

                "crop_top": crop.get(
                    "top",
                    0,
                ),

                "crop_right": crop.get(
                    "right",
                    0,
                ),

                "crop_bottom": crop.get(
                    "bottom",
                    0,
                ),

                "source_was_cropped": (
                    source_was_cropped
                ),

                "suspicious_placeholder": (
                    suspicious_placeholder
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

    # =====================================================
    # GROUPED-DRAWING FALLBACK NORMALIZATION
    # =====================================================
    #
    # Word may store one visual occurrence twice:
    #
    #     1. the real grouped DrawingML visual
    #     2. a tiny raster placeholder/fallback
    #
    # When the two representations have matching
    # accessibility identity and display dimensions,
    # preserve the grouped drawing as the canonical visual
    # and retain the placeholder only as fallback metadata.

    grouped_visuals = [
        visual
        for visual in images
        if (
            visual.get("visual_type")
            == "grouped_drawing"
        )
    ]

    suppressed_ids = set()

    for grouped in grouped_visuals:

        for picture in images:

            if picture is grouped:
                continue

            if id(picture) in suppressed_ids:
                continue

            if not _same_visual_occurrence(
                grouped,
                picture,
            ):
                continue

            grouped[
                "fallback_relationship_id"
            ] = picture.get(
                "relationship_id"
            )

            grouped[
                "fallback_filename"
            ] = picture.get(
                "filename"
            )

            grouped[
                "fallback_content_type"
            ] = picture.get(
                "content_type"
            )

            grouped[
                "fallback_pixel_width"
            ] = picture.get(
                "pixel_width"
            )

            grouped[
                "fallback_pixel_height"
            ] = picture.get(
                "pixel_height"
            )

            grouped[
                "has_placeholder_fallback"
            ] = True

            suppressed_ids.add(
                id(picture)
            )

            break

    if suppressed_ids:

        images = [
            visual
            for visual in images
            if (
                id(visual)
                not in suppressed_ids
            )
        ]

    return images