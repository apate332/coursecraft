from pathlib import Path
import hashlib

from docx.oxml.ns import qn


DRAWING_TAG = qn("w:drawing")
BLIP_TAG = qn("a:blip")
DOCPR_TAG = qn("wp:docPr")

RELATIONSHIP_EMBED = qn("r:embed")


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
            "title": title or None,
            "description": (
                description
                or None
            ),
            "name": name or None,
        }

    return {
        "title": None,
        "description": None,
        "name": None,
    }


def _get_relationship_id(drawing):
    """
    Find the relationship ID pointing from the
    document XML to the embedded image.
    """

    for element in drawing.iter():

        if element.tag != BLIP_TAG:
            continue

        relationship_id = element.get(
            RELATIONSHIP_EMBED
        )

        if relationship_id:
            return relationship_id

    return None


def _safe_extension(part):
    """
    Determine a useful file extension for an image.
    """

    filename = Path(
        str(part.partname)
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


def extract_images_from_paragraph(
    paragraph,
    output_directory=None,
):
    """
    Extract embedded images from a Word paragraph.

    Returns metadata such as:

    [
        {
            "id": "IMAGE 1",
            "relationship_id": "rId5",
            "filename": "...",
            "content_type": "image/png",
            "title": "...",
            "alt_text": "...",
            "word_name": "...",
            "path": "...",
            "bytes": b"..."
        }
    ]

    If output_directory is supplied, image files are
    also written to disk.

    The raw bytes are retained so later CourseCraft
    stages can package/upload the asset without having
    to reopen the DOCX.
    """

    images = []

    drawings = list(
        paragraph._element.iter(
            DRAWING_TAG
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

        blob = image_part.blob

        metadata = _get_alt_text(
            drawing
        )

        digest = hashlib.sha256(
            blob
        ).hexdigest()[:12]

        extension = _safe_extension(
            image_part
        )

        filename = (
            f"coursecraft_image_"
            f"{digest}"
            f"{extension}"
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
                "filename": filename,
                "content_type": (
                    image_part.content_type
                ),
                "title": (
                    metadata["title"]
                ),
                "alt_text": (
                    metadata[
                        "description"
                    ]
                ),
                "word_name": (
                    metadata["name"]
                ),
                "path": (
                    str(saved_path)
                    if saved_path
                    else None
                ),
                "bytes": blob,
            }
        )

    return images