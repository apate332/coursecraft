from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

from document.math_extractor import (
    contains_math,
    extract_math_from_paragraph,
)

from document.image_extractor import (
    paragraph_has_image,
    extract_images_from_paragraph,
    drawing_relationship_id,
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

def _paragraph_runs(
    paragraph,
):
    """
    Preserve run-level Word formatting without changing
    the existing plain-text extraction.

    Run metadata is additive and can later be used for:

        bold / italic formatting
        feedback styling
        correct-answer formatting
        superscript / subscript
        chemistry notation
        accessible Canvas HTML

    The paragraph's existing text remains the canonical
    plain-text representation.
    """

    runs = []

    for run in paragraph.runs:

        run_text = (
            run.text
            or ""
        )

        if not run_text:
            continue

        color = None

        try:
            rgb = (
                run.font.color.rgb
            )

            if rgb is not None:
                color = str(
                    rgb
                ).upper()

        except (
            AttributeError,
            TypeError,
            ValueError,
        ):
            color = None

        runs.append(
            {
                "text": run_text,

                "bold": (
                    run.bold
                    if run.bold is not None
                    else False
                ),

                "italic": (
                    run.italic
                    if run.italic is not None
                    else False
                ),

                "underline": (
                    bool(run.underline)
                    if run.underline is not None
                    else False
                ),

                "color": color,

                "superscript": bool(
                    run.font.superscript
                ),

                "subscript": bool(
                    run.font.subscript
                ),
            }
        )

    return runs


def _paragraph_hyperlinks(
    paragraph,
):
    """
    Extract Word hyperlinks from a paragraph without
    changing the paragraph's existing plain-text model.

    Each hyperlink preserves:

        displayed text
        destination URL
        relationship ID
        internal Word anchor when present
        source order within the paragraph

    Hyperlink preservation is intentionally generic.
    CourseCraft does not need to know whether the target
    is Google Docs, Google Sheets, Canvas, YouTube, or an
    unknown future resource in order to preserve it.
    """

    hyperlinks = []

    hyperlink_index = 0

    for child in paragraph._p:

        if child.tag != qn(
            "w:hyperlink"
        ):
            continue

        hyperlink_index += 1

        relationship_id = child.get(
            qn("r:id")
        )

        anchor = child.get(
            qn("w:anchor")
        )

        display_text = "".join(
            node.text or ""
            for node in child.iter(
                qn("w:t")
            )
        )

        url = None

        if relationship_id:

            relationship = (
                paragraph.part.rels.get(
                    relationship_id
                )
            )

            if relationship is not None:

                url = (
                    relationship.target_ref
                )

        hyperlinks.append(
            {
                "text": display_text,
                "url": url,
                "relationship_id": (
                    relationship_id
                ),
                "anchor": anchor,
                "order": hyperlink_index,
            }
        )

    return hyperlinks


def _paragraph_inline_content(
    paragraph,
):
    """
    Preserve paragraph inline content in Word source order.

    Supported inline elements:

        ordinary text runs
        hyperlinks

    Unknown/non-text Word elements are ignored here rather
    than guessed. Images and equations continue through
    their existing extraction paths.

    This representation allows CourseCraft to preserve the
    exact linked span instead of reconstructing hyperlinks
    later by matching visible text.
    """

    content = []

    for child in paragraph._p:

        # -------------------------------------------------
        # ORDINARY RUN
        # -------------------------------------------------

        if child.tag == qn(
            "w:r"
        ):

            # ---------------------------------------------
            # INLINE DRAWINGS
            # ---------------------------------------------
            #
            # Preserve drawing identity at the exact source
            # position where Word authored it. The normal
            # image pipeline still owns extraction, asset
            # IDs, bytes, dimensions, and integrity checks.
            #
            # A later canonicalization step can resolve this
            # relationship ID to the corresponding IMAGE N
            # asset without guessing from filenames or URLs.

            for drawing in child.iter(
                qn("w:drawing")
            ):

                relationship_id = (
                    drawing_relationship_id(
                        drawing
                    )
                )

                if relationship_id:

                    content.append(
                        {
                            "kind": "image",
                            "relationship_id": (
                                relationship_id
                            ),
                        }
                    )

            run_text = "".join(
                node.text or ""
                for node in child.iter(
                    qn("w:t")
                )
            )

            if run_text:

                content.append(
                    {
                        "kind": "text",
                        "text": run_text,
                    }
                )

            continue

        # -------------------------------------------------
        # HYPERLINK
        # -------------------------------------------------

        if child.tag == qn(
            "w:hyperlink"
        ):

            relationship_id = child.get(
                qn("r:id")
            )

            anchor = child.get(
                qn("w:anchor")
            )

            display_text = "".join(
                node.text or ""
                for node in child.iter(
                    qn("w:t")
                )
            )

            url = None

            if relationship_id:

                relationship = (
                    paragraph.part.rels.get(
                        relationship_id
                    )
                )

                if relationship is not None:

                    url = (
                        relationship.target_ref
                    )

            content.append(
                {
                    "kind": "link",
                    "text": display_text,
                    "url": url,
                    "relationship_id": (
                        relationship_id
                    ),
                    "anchor": anchor,
                }
            )

    return content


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

            run_info = (
                _paragraph_runs(
                    block
                )
            )

            hyperlink_info = (
                _paragraph_hyperlinks(
                    block
                )
            )

            inline_content = (
                _paragraph_inline_content(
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
                        # WORD RUN FORMATTING
                        # -----------------------------

                        "runs": (
                            run_info
                        ),

                        # -----------------------------
                        # WORD HYPERLINKS
                        # -----------------------------

                        "hyperlinks": (
                            hyperlink_info
                        ),

                        # -----------------------------
                        # ORDERED INLINE CONTENT
                        # -----------------------------

                        "inline_content": (
                            inline_content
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

                        # ---------------------------------
                        # WORD VISUAL REPRESENTATION
                        # ---------------------------------
                        #
                        # Keep the existing canonical
                        # ``type=image`` contract while
                        # distinguishing ordinary raster
                        # pictures from Word grouped
                        # drawings that still require a
                        # rendering backend.

                        "visual_type": image.get(
                            "visual_type",
                            "picture",
                        ),

                        "requires_render": image.get(
                            "requires_render",
                            False,
                        ),

                        # Preserve the grouped DrawingML
                        # source until a renderer produces
                        # Canvas-compatible media.
                        "drawing_xml": image.get(
                            "drawing_xml"
                        ),

                        # Preserve known Word fallback
                        # identity for diagnostics without
                        # exposing the placeholder as the
                        # canonical media asset.
                        "has_placeholder_fallback": (
                            image.get(
                                "has_placeholder_fallback",
                                False,
                            )
                        ),

                        "fallback_relationship_id": (
                            image.get(
                                "fallback_relationship_id"
                            )
                        ),

                        "fallback_filename": image.get(
                            "fallback_filename"
                        ),

                        "fallback_content_type": image.get(
                            "fallback_content_type"
                        ),

                        "fallback_pixel_width": image.get(
                            "fallback_pixel_width"
                        ),

                        "fallback_pixel_height": image.get(
                            "fallback_pixel_height"
                        ),

                        # Preserve the source paragraph
                        # occurrence that produced this image.
                        #
                        # Word may reuse the same relationship
                        # ID for the same underlying media in
                        # multiple paragraphs, so relationship
                        # identity alone is not sufficient.
                        "source_index": (
                            block_index
                        ),

                        "filename": image.get(
                            "filename"
                        ),

                        "content_type": image.get(
                            "content_type"
                        ),

                        "title": image[
                            "title"
                        ],

                        "alt_text": image[
                            "alt_text"
                        ],

                        "word_name": image[
                            "word_name"
                        ],

                        "relationship_id": image.get(
                            "relationship_id"
                        ),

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

                        # ---------------------------------
                        # INTRINSIC IMAGE DIMENSIONS
                        # ---------------------------------

                        "pixel_width": image.get(
                            "pixel_width"
                        ),

                        "pixel_height": image.get(
                            "pixel_height"
                        ),

                        # ---------------------------------
                        # WORD SOURCE CROP
                        # ---------------------------------

                        "crop_left": image.get(
                            "crop_left",
                            0,
                        ),

                        "crop_top": image.get(
                            "crop_top",
                            0,
                        ),

                        "crop_right": image.get(
                            "crop_right",
                            0,
                        ),

                        "crop_bottom": image.get(
                            "crop_bottom",
                            0,
                        ),

                        "source_was_cropped": image.get(
                            "source_was_cropped",
                            False,
                        ),

                        "suspicious_placeholder": (
                            image.get(
                                "suspicious_placeholder",
                                False,
                            )
                        ),

                        "alignment": image.get(
                            "alignment",
                            "left",
                        ),

                        # ---------------------------------
                        # RAW MEDIA
                        # ---------------------------------

                        "bytes": image.get(
                            "bytes"
                        ),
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

                    # Raster images have packaged media
                    # immediately available. Grouped Word
                    # drawings intentionally do not have a
                    # filename until a rendering backend
                    # materializes them.

                    if asset.get("filename"):

                        content.append(
                            "filename: "
                            + str(
                                asset.get(
                                    "filename"
                                )
                            )
                        )

                    if (
                        asset.get(
                            "visual_type"
                        )
                        == "grouped_drawing"
                    ):

                        content.append(
                            "visual_type: "
                            "grouped_drawing"
                        )

                        content.append(
                            "requires_render: true"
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

                            # -----------------------------
                            # WORD VISUAL REPRESENTATION
                            # -----------------------------
                            #
                            # Keep ``type=image`` for
                            # compatibility while preserving
                            # whether this occurrence is an
                            # ordinary raster picture or a
                            # grouped Word drawing that still
                            # requires rendering.

                            "visual_type": asset.get(
                                "visual_type",
                                "picture",
                            ),

                            "requires_render": asset.get(
                                "requires_render",
                                False,
                            ),

                            "drawing_xml": asset.get(
                                "drawing_xml"
                            ),

                            # -----------------------------
                            # WORD FALLBACK REPRESENTATION
                            # -----------------------------

                            "has_placeholder_fallback": (
                                asset.get(
                                    "has_placeholder_fallback",
                                    False,
                                )
                            ),

                            "fallback_relationship_id": (
                                asset.get(
                                    "fallback_relationship_id"
                                )
                            ),

                            "fallback_filename": asset.get(
                                "fallback_filename"
                            ),

                            "fallback_content_type": asset.get(
                                "fallback_content_type"
                            ),

                            "fallback_pixel_width": asset.get(
                                "fallback_pixel_width"
                            ),

                            "fallback_pixel_height": asset.get(
                                "fallback_pixel_height"
                            ),

                            "filename": asset.get(
                                "filename"
                            ),

                            "content_type": asset.get(
                                "content_type"
                            ),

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

                            # ---------------------------------
                            # INTRINSIC IMAGE DIMENSIONS
                            # ---------------------------------

                            "pixel_width": asset.get(
                                "pixel_width"
                            ),

                            "pixel_height": asset.get(
                                "pixel_height"
                            ),

                            "suspicious_placeholder": (
                                asset.get(
                                    "suspicious_placeholder",
                                    False,
                                )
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

    # =====================================================
    # RESOLVE ORDERED INLINE IMAGE REFERENCES
    # =====================================================
    #
    # Paragraph inline extraction preserves drawings in
    # source order using their Word relationship IDs.
    #
    # By this point every image occurrence has received its
    # canonical IMAGE N identity. Resolve each inline drawing
    # using:
    #
    #     (source paragraph index, relationship ID)
    #
    # Relationship ID alone is not sufficient because Word
    # may reuse the same underlying image relationship in
    # multiple paragraphs.
    #
    # Keep the occurrence identity here. MediaRegistry may
    # still deduplicate identical bytes during QTI packaging.

    inline_asset_lookup = {}

    for asset in assets:

        source_index = asset.get(
            "source_index"
        )

        relationship_id = asset.get(
            "relationship_id"
        )

        if (
            source_index is None
            or not relationship_id
        ):
            continue

        inline_asset_lookup[
            (
                source_index,
                relationship_id,
            )
        ] = asset

    for source_block in blocks:

        inline = (
            source_block.get(
                "inline_content",
                [],
            )
            or []
        )

        if not inline:
            continue

        source_index = (
            source_block.get(
                "index"
            )
        )

        for part in inline:

            if not isinstance(
                part,
                dict,
            ):
                continue

            if part.get("kind") != "image":
                continue

            relationship_id = (
                part.get(
                    "relationship_id"
                )
            )

            asset = (
                inline_asset_lookup.get(
                    (
                        source_index,
                        relationship_id,
                    )
                )
            )

            if asset is None:
                continue

            part.update(
                {
                    "asset_id": asset.get(
                        "id"
                    ),

                    "filename": asset.get(
                        "filename"
                    ),

                    "content_type": asset.get(
                        "content_type"
                    ),

                    "title": asset.get(
                        "title"
                    ),

                    "alt_text": asset.get(
                        "alt_text"
                    ),

                    "word_name": asset.get(
                        "word_name"
                    ),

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

                    "pixel_width": asset.get(
                        "pixel_width"
                    ),

                    "pixel_height": asset.get(
                        "pixel_height"
                    ),

                    "suspicious_placeholder": (
                        asset.get(
                            "suspicious_placeholder",
                            False,
                        )
                    ),

                    "alignment": asset.get(
                        "alignment",
                        "left",
                    ),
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
