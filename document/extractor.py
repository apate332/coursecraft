from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

from document.math_extractor import (
    contains_math,
    extract_math_from_paragraph,
)

from document.image_extractor import (
    paragraph_has_image,
    extract_images_from_paragraph,
)


def _paragraph_style(paragraph):
    style_name = ""

    if paragraph.style:
        style_name = (
            paragraph.style.name
            or ""
        ).strip()

    lower = style_name.lower()

    block_type = "paragraph"
    level = None

    if lower == "title":
        block_type = "heading"
        level = 1

    elif lower.startswith("heading"):
        block_type = "heading"

        try:
            level = int(
                lower.replace(
                    "heading",
                    ""
                ).strip()
            )
        except ValueError:
            level = None

    return {
        "style": style_name,
        "type": block_type,
        "level": level,
    }

def _paragraph_list_info(
    paragraph,
):
    """
    Extract Word numbering/list metadata from a paragraph.

    Word automatic list markers such as:

        a.
        b.
        c.

    are often NOT included in paragraph.text.

    The actual paragraph may therefore contain only:

        "$0.22"

    while Word visually displays:

        "a. $0.22"

    Preserve the numbering metadata so CourseCraft can
    recognize these paragraphs as answer choices.
    """

    paragraph_properties = (
        paragraph._p.pPr
    )

    if paragraph_properties is None:

        return {
            "is_list_item": False,
            "list_level": None,
            "num_id": None,
        }

    num_properties = (
        paragraph_properties.numPr
    )

    if num_properties is None:

        return {
            "is_list_item": False,
            "list_level": None,
            "num_id": None,
        }

    list_level = None
    num_id = None

    if (
        num_properties.ilvl
        is not None
    ):

        try:

            list_level = int(
                num_properties.ilvl.val
            )

        except (
            TypeError,
            ValueError,
        ):

            list_level = None

    if (
        num_properties.numId
        is not None
    ):

        try:

            num_id = int(
                num_properties.numId.val
            )

        except (
            TypeError,
            ValueError,
        ):

            num_id = None

    return {
        "is_list_item": True,
        "list_level": list_level,
        "num_id": num_id,
    }

def _extract_document(
    file_path,
    include_assets=False,
    include_blocks=False,
):
    """
    Extract DOCX content while preserving text,
    headings, equations, images, and tables.

    Existing callers can still receive plain text.
    The new deterministic parser can receive ordered
    structured blocks and binary assets.
    """

    document = Document(file_path)

    content = []
    assets = []
    blocks = []

    table_number = 0
    equation_number = 0
    image_number = 0

    for block_index, block in enumerate(
        document.iter_inner_content(),
        start=1,
    ):

        # =================================================
        # PARAGRAPHS
        # =================================================

        if isinstance(block, Paragraph):

            text = (
                block.text.strip()
            )

            style = (
                _paragraph_style(
                    block
                )
            )

            list_info = (
                _paragraph_list_info(
                    block
                )
            )

            if text:
                content.append(text)

                blocks.append(
                    {
                        "index": (
                            block_index
                        ),

                        "type": (
                            style[
                                "type"
                            ]
                        ),

                        "text": (
                            text
                        ),

                        "style": (
                            style[
                                "style"
                            ]
                        ),

                        "level": (
                            style[
                                "level"
                            ]
                        ),

                        # -----------------------------
                        # WORD LIST METADATA
                        # -----------------------------

                        "is_list_item": (
                            list_info[
                                "is_list_item"
                            ]
                        ),

                        "list_level": (
                            list_info[
                                "list_level"
                            ]
                        ),

                        "num_id": (
                            list_info[
                                "num_id"
                            ]
                        ),
                    }
                )

            # ---------------------------------------------
            # WORD EQUATIONS
            # ---------------------------------------------

            if contains_math(block):

                equations = (
                    extract_math_from_paragraph(
                        block
                    )
                )

                for equation in equations:

                    equation_number += 1
                    math_id = (
                        f"MATH {equation_number}"
                    )

                    latex = equation.get(
                        "latex",
                        equation.get(
                            "text",
                            "",
                        ),
                    )

                    content.append(
                        f"\n[{math_id}]"
                    )
                    content.append("[LATEX]")
                    content.append(latex)
                    content.append("[/LATEX]")
                    content.append(
                        f"[END {math_id}]\n"
                    )

                    blocks.append(
                        {
                            "index": block_index,
                            "type": "math",
                            "id": math_id,
                            "latex": latex,
                            "text": equation.get(
                                "text",
                                "",
                            ),
                        }
                    )

            # ---------------------------------------------
            # WORD IMAGES
            # ---------------------------------------------

            if paragraph_has_image(block):

                images = (
                    extract_images_from_paragraph(
                        block
                    )
                )

                for image in images:

                    image_number += 1
                    image_id = (
                        f"IMAGE {image_number}"
                    )

                    asset = {
                        "id": image_id,
                        "type": "image",

                        "filename": image[
                            "filename"
                        ],

                        "content_type": image[
                            "content_type"
                        ],

                        "title": image[
                            "title"
                        ],

                        "alt_text": image[
                            "alt_text"
                        ],

                        "word_name": image[
                            "word_name"
                        ],

                        "relationship_id": image[
                            "relationship_id"
                        ],

                        # ---------------------------------
                        # WORD DISPLAY METADATA
                        # ---------------------------------

                        "width_emu": image.get(
                            "width_emu"
                        ),

                        "height_emu": image.get(
                            "height_emu"
                        ),

                        "width_inches": image.get(
                            "width_inches"
                        ),

                        "height_inches": image.get(
                            "height_inches"
                        ),

                        "alignment": image.get(
                            "alignment",
                            "left",
                        ),

                        # ---------------------------------
                        # RAW MEDIA
                        # ---------------------------------

                        "bytes": image[
                            "bytes"
                        ],
                    }

                    assets.append(asset)

                    # Backward-compatible representation
                    # for the existing AI pipeline.

                    content.append(
                        f"\n[{image_id}]"
                    )

                    if asset["title"]:
                        content.append(
                            "title: "
                            + asset["title"]
                        )

                    if asset["alt_text"]:
                        content.append(
                            "alt_text: "
                            + asset["alt_text"]
                        )

                    content.append(
                        "filename: "
                        + asset["filename"]
                    )

                    content.append(
                        f"[END {image_id}]\n"
                    )

                    # Structured representation for the
                    # deterministic parser.

                    blocks.append(
                        {
                            "index": block_index,
                            "type": "image",

                            "id": image_id,

                            "filename": asset[
                                "filename"
                            ],

                            "content_type": asset[
                                "content_type"
                            ],

                            "title": asset[
                                "title"
                            ],

                            "alt_text": asset[
                                "alt_text"
                            ],

                            # ---------------------------------
                            # PRESERVE WORD PRESENTATION
                            # ---------------------------------

                            "width_emu": asset.get(
                                "width_emu"
                            ),

                            "height_emu": asset.get(
                                "height_emu"
                            ),

                            "width_inches": asset.get(
                                "width_inches"
                            ),

                            "height_inches": asset.get(
                                "height_inches"
                            ),

                            "alignment": asset.get(
                                "alignment",
                                "left",
                            ),
                        }
                    )

        # =================================================
        # TABLES
        # =================================================

        elif isinstance(block, Table):

            table_number += 1
            table_id = (
                f"TABLE {table_number}"
            )

            rows = []

            content.append(
                f"\n[{table_id}]"
            )

            for row in block.rows:

                cells = []

                for cell in row.cells:
                    cells.append(
                        cell.text.strip()
                    )

                rows.append(cells)

                # Kept only for compatibility with the
                # current AI path.
                content.append(
                    " | ".join(cells)
                )

            content.append(
                f"[END {table_id}]\n"
            )

            # The new parser receives the REAL rows/cells,
            # not the pipe-separated representation.
            blocks.append(
                {
                    "index": block_index,
                    "type": "table",
                    "id": table_id,
                    "rows": rows,
                }
            )

    result = {
        "content": "\n".join(content),
        "assets": assets,
        "blocks": blocks,
    }

    if include_assets or include_blocks:
        return result

    return result["content"]


def extract_docx(file_path):
    """
    Backward-compatible CourseCraft API.

    Returns plain text for the existing AI workflow.
    """

    return _extract_document(
        file_path,
        include_assets=False,
        include_blocks=False,
    )


def extract_docx_with_assets(file_path):
    """
    Image-aware API currently used by the web app.
    """

    return _extract_document(
        file_path,
        include_assets=True,
        include_blocks=True,
    )


def extract_docx_structured(file_path):
    """
    New deterministic-parser API.

    Returns:
        content
        assets
        blocks

    No AI calls are made.
    """

    return _extract_document(
        file_path,
        include_assets=True,
        include_blocks=True,
    )
