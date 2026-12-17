import html
import re

from qti.media import image_html

def _value(
    block,
    name,
    default=None,
):
    if isinstance(
        block,
        dict,
    ):
        return block.get(
            name,
            default,
        )

    return getattr(
        block,
        name,
        default,
    )


def _metadata(
    block,
):
    if isinstance(
        block,
        dict,
    ):
        # Parser-normalized rich-content dictionaries store
        # presentation/source metadata directly on the block.
        #
        # Preserve those fields generically so paragraph,
        # heading, image, choice, and feedback rendering all
        # see the same metadata contract as ContentBlock
        # objects.
        metadata = dict(
            block.get(
                "metadata",
                {},
            )
            or {}
        )

        direct_fields = {
            "width_inches",
            "height_inches",
            "pixel_width",
            "pixel_height",
            "suspicious_placeholder",
            "alignment",
            "source_index",
            "relationship_id",
            "fallback_relationship_id",
            "render_page_number",
            "requires_review",
            "review_reason",
            "runs",
            "hyperlinks",
            "inline_content",
            "is_list_item",
            "list_level",
            "num_id",
            "list_format",
            "list_marker",
        }

        for name in direct_fields:

            if name in block:
                metadata[
                    name
                ] = block.get(
                    name
                )

        return metadata

    value = getattr(
        block,
        "metadata",
        {},
    )

    return (
        value
        if isinstance(
            value,
            dict,
        )
        else {}
    )

# =========================================================
# BASIC HELPERS
# =========================================================

def _escape_text(
    value,
):
    return html.escape(
        str(
            value
            or ""
        )
    )


def _alignment(
    value,
):
    value = str(
        value
        or ""
    ).strip().lower()

    if value in {
        "left",
        "center",
        "right",
    }:
        return value

    return "left"


def _dimension(
    value,
):
    if value is None:
        return None

    try:

        value = float(
            value
        )

    except (
        TypeError,
        ValueError,
    ):

        return None

    if value <= 0:
        return None

    return value


# =========================================================
# INLINE CONTENT
# =========================================================

def _render_inline_content(
    inline_content,
    media_registry=None,
):
    """
    Render source-ordered paragraph inline content.

    Supported kinds:

        text
        link
        image

    Hyperlinks are rendered from their original Word
    relationship destination. CourseCraft does not infer
    or rewrite providers or URLs.

    Missing/invalid link destinations fall back to visible
    text so source content is never discarded.
    """

    if not inline_content:
        return ""

    from qti.math_renderer import (
        render_embedded_latex,
    )

    parts = []

    for item in inline_content:

        if not isinstance(
            item,
            dict,
        ):
            continue

        kind = str(
            item.get(
                "kind",
                "text",
            )
            or "text"
        ).strip().lower()

        # ---------------------------------------------
        # INLINE IMAGE
        # ---------------------------------------------
        #
        # Images may have no visible text, so they must be
        # handled before the text-empty fallback below.
        #
        # Reuse the normal rich-image renderer so inline
        # icons receive the same asset resolution,
        # dimensions, accessibility handling, placeholder
        # protection, and MediaRegistry packaging as every
        # other CourseCraft image.

        if kind == "image":

            if media_registry is None:

                raise ValueError(
                    "Inline rich image requires "
                    "a MediaRegistry."
                )

            parts.append(
                _image_html(
                    item,
                    media_registry,
                    inline=True,
                )
            )

            continue

        source_text = str(
            item.get(
                "text",
                "",
            )
            or ""
        )

        # ---------------------------------------------
        # NON-RENDERING WORD FORMAT CHARACTERS
        # ---------------------------------------------
        #
        # Some DOCX equation/image paragraphs contain
        # invisible Unicode formatting artifacts around
        # otherwise valid inline media.
        #
        # Example observed in source:
        #
        #     U+200B U+180E U+200B <equation image>
        #
        # These characters have no visible instructional
        # meaning in Canvas. Remove only these known
        # non-rendering artifacts while preserving real
        # punctuation such as commas after equations.

        source_text = (
            source_text
            .replace(
                "\u200b",
                "",
            )
            .replace(
                "\u180e",
                "",
            )
        )

        if not source_text:
            continue

        rendered_text = (
            render_embedded_latex(
                source_text
            )
        )

        # ---------------------------------------------
        # ORDINARY TEXT
        # ---------------------------------------------

        if kind == "text":

            # Preserve Word character formatting while
            # keeping source order intact.
            #
            # Use semantic HTML supported by Canvas rather
            # than attempting to reproduce Word with
            # document-specific CSS.

            if item.get(
                "superscript"
            ):
                rendered_text = (
                    "<sup>"
                    + rendered_text
                    + "</sup>"
                )

            if item.get(
                "subscript"
            ):
                rendered_text = (
                    "<sub>"
                    + rendered_text
                    + "</sub>"
                )

            if item.get(
                "underline"
            ):
                rendered_text = (
                    "<u>"
                    + rendered_text
                    + "</u>"
                )

            if item.get(
                "italic"
            ):
                rendered_text = (
                    "<em>"
                    + rendered_text
                    + "</em>"
                )

            if item.get(
                "bold"
            ):
                rendered_text = (
                    "<strong>"
                    + rendered_text
                    + "</strong>"
                )

            parts.append(
                rendered_text
            )

            continue

        # ---------------------------------------------
        # HYPERLINK
        # ---------------------------------------------

        if kind == "link":

            url = str(
                item.get(
                    "url",
                    "",
                )
                or ""
            ).strip()

            anchor = str(
                item.get(
                    "anchor",
                    "",
                )
                or ""
            ).strip()

            href = url

            if (
                not href
                and anchor
            ):
                href = (
                    "#"
                    + anchor
                )

            if not href:

                parts.append(
                    rendered_text
                )

                continue

            parts.append(
                '<a href="'
                + html.escape(
                    href,
                    quote=True,
                )
                + '">'
                + rendered_text
                + "</a>"
            )

            continue

        # ---------------------------------------------
        # UNKNOWN INLINE KIND
        # ---------------------------------------------
        #
        # Preserve visible source content rather than
        # dropping content CourseCraft does not yet
        # understand.
        # ---------------------------------------------

        parts.append(
            rendered_text
        )

    return "".join(
        parts
    )


# =========================================================
# TABLE
# =========================================================

def _table_html(
    block,
):
    """
    Render a Word table into Canvas-safe HTML while
    preserving available source presentation metadata.

    Older callers that provide only ``rows`` continue to
    use the compatibility path.
    """

    rows = (
        _value(
            block,
            "rows",
            [],
        )
        or []
    )

    if not rows:
        return ""

    metadata = _metadata(
        block
    )

    rich_rows = (
        metadata.get(
            "rich_rows",
            [],
        )
        or []
    )

    table_alignment = str(
        metadata.get(
            "table_alignment",
            "",
        )
        or ""
    ).strip().lower()

    width = _dimension(
        metadata.get(
            "width_inches"
        )
    )

    # -----------------------------------------------------
    # TABLE PLACEMENT
    # -----------------------------------------------------

    table_styles = [
        "border-collapse: collapse",
    ]

    if width is not None:

        table_styles.append(
            f"width: {width:g}in"
        )

        # Prevent fixed Word dimensions from overflowing
        # the Canvas content region.
        table_styles.append(
            "max-width: 100%"
        )

    if table_alignment == "center":

        table_styles.extend(
            [
                "margin-left: auto",
                "margin-right: auto",
            ]
        )

    elif table_alignment == "right":

        table_styles.extend(
            [
                "margin-left: auto",
                "margin-right: 0",
            ]
        )

    elif table_alignment == "left":

        table_styles.extend(
            [
                "margin-left: 0",
                "margin-right: auto",
            ]
        )

    # -----------------------------------------------------
    # CELLS
    # -----------------------------------------------------

    rendered_rows = []

    for row_index, row in enumerate(
        rows
    ):

        cells = []

        for cell_index, cell_text in enumerate(
            row
            or []
        ):

            rich_cell = {}

            if (
                row_index < len(
                    rich_rows
                )
                and cell_index < len(
                    rich_rows[
                        row_index
                    ]
                )
            ):

                rich_cell = (
                    rich_rows[
                        row_index
                    ][
                        cell_index
                    ]
                    or {}
                )

            cell_styles = [
                "border: 1px solid #000",
                "padding: 0.35em 0.5em",
            ]

            alignment = str(
                rich_cell.get(
                    "alignment",
                    "",
                )
                or ""
            ).strip().lower()

            if alignment in {
                "left",
                "center",
                "right",
                "justify",
            }:

                cell_styles.append(
                    "text-align: "
                    + alignment
                )

            vertical_alignment = str(
                rich_cell.get(
                    "vertical_alignment",
                    "",
                )
                or ""
            ).strip().lower()

            if vertical_alignment in {
                "top",
                "middle",
                "bottom",
            }:

                cell_styles.append(
                    "vertical-align: "
                    + vertical_alignment
                )

            value = _escape_text(
                cell_text
            )

            if rich_cell.get(
                "bold",
                False,
            ):

                value = (
                    "<strong>"
                    + value
                    + "</strong>"
                )

            cells.append(
                '<td style="'
                + "; ".join(
                    cell_styles
                )
                + ';">'
                + value
                + "</td>"
            )

        rendered_rows.append(
            "<tr>"
            + "".join(
                cells
            )
            + "</tr>"
        )

    return (
        '<table style="'
        + "; ".join(
            table_styles
        )
        + ';">'
        + "<tbody>"
        + "".join(
            rendered_rows
        )
        + "</tbody>"
        + "</table>"
    )


# =========================================================
# IMAGE
# =========================================================

def _manual_image_review_html(
    block,
    *,
    inline=False,
):
    """
    Preserve the exact document location of an image that
    CourseCraft cannot safely package.

    Missing or unresolved source graphics are recoverable
    export issues. They should remain visible in Canvas so
    the instructor/designer can replace them in the DEV
    shell after import.
    """

    metadata = _metadata(
        block
    )

    source_index = metadata.get(
        "source_index"
    )

    page_number = metadata.get(
        "render_page_number"
    )

    asset_id = (
        _value(
            block,
            "asset_id",
            None,
        )
        or _value(
            block,
            "id",
            None,
        )
    )

    label = (
        str(asset_id)
        if asset_id
        else "Source image"
    )

    details = []

    if page_number is not None:

        details.append(
            f"source page {page_number}"
        )

    if source_index is not None:

        details.append(
            f"source location {source_index}"
        )

    message = (
        "<strong>"
        + html.escape(label)
        + " requires manual replacement after import."
        + "</strong>"
    )

    if details:

        message += (
            "<br><span>"
            + html.escape(
                " · ".join(details)
            )
            + "</span>"
        )

    alt_text = str(
        _value(
            block,
            "alt_text",
            "",
        )
        or ""
    ).strip()

    if alt_text:

        message += (
            "<br><span>"
            + html.escape(alt_text)
            + "</span>"
        )

    if inline:

        return (
            '<span class="coursecraft-image-review" '
            'style="display: inline-block; '
            'padding: 0.25em 0.5em; '
            'border: 1px dashed #777;">'
            + message
            + "</span>"
        )

    return (
        '<div class="coursecraft-image-review" '
        'style="margin: 0.75em 0; '
        'padding: 0.75em 1em; '
        'border: 1px dashed #777;">'
        + message
        + "</div>"
    )


def _image_html(
    block,
    media_registry,
    inline=False,
):
    if media_registry is None:

        raise ValueError(
            "Rich image content requires "
            "a MediaRegistry."
        )

    filename = str(
        _value(
            block,
            "filename",
            "",
        )
        or ""
    ).strip()

    asset_id = (
        _value(
            block,
            "asset_id",
            None,
        )
    )

    if asset_id is None:

        asset_id = (
            _value(
                block,
                "id",
                None,
            )
        )

    if not filename and not asset_id:

        return _manual_image_review_html(
            block,
            inline=inline,
        )

    metadata = _metadata(
        block
    )

    alt_text = str(
        _value(
            block,
            "alt_text",
            "",
        )
        or ""
    ).strip()

    # -----------------------------------------------------
    # SOURCE PLACEHOLDER
    # -----------------------------------------------------
    #
    # Some DOCX files contain a tiny placeholder raster
    # displayed by Word as though it were a substantial
    # figure. The original visual pixels are not available
    # in the package.
    #
    # Do not package that placeholder as a successful image.
    # Preserve an accessible description instead.
    # -----------------------------------------------------

    if metadata.get(
        "suspicious_placeholder",
        False,
    ):

        fallback = (
            "<strong>Source image unavailable.</strong>"
        )

        if alt_text:

            fallback += (
                " "
                + html.escape(
                    alt_text
                )
            )

        if inline:

            return (
                '<span class="coursecraft-source-image-unavailable">'
                + fallback
                + "</span>"
            )

        return (
            '<p class="coursecraft-source-image-unavailable">'
            + fallback
            + "</p>"
        )

    # -----------------------------------------------------
    # MANUAL-REVIEW GRAPHIC
    # -----------------------------------------------------
    #
    # A known unresolved grouped Word drawing is preserved
    # intentionally through analysis. It has canonical
    # identity but no trustworthy rendered bytes.
    #
    # Preserve its location in Canvas with an explicit
    # manual-review placeholder rather than silently
    # dropping it or weakening MediaRegistry integrity.

    requires_review = bool(
        metadata.get(
            "requires_review",
            False,
        )
    )

    review_reason = str(
        metadata.get(
            "review_reason",
            "",
        )
        or ""
    ).strip()

    requires_render = bool(
        metadata.get(
            "requires_render",
            False,
        )
    )

    if (
        requires_review
        and requires_render
        and review_reason
        in {
            "grouped_drawing_unresolved",
            "grouped_drawing_suspicious",
        }
    ):

        display_id = str(
            asset_id
            or filename
            or "Word graphic"
        )

        fallback = (
            "<strong>Graphic requires manual review.</strong> "
            + html.escape(
                display_id
            )
            + (
                " could not be reproduced faithfully "
                "from the source Word document."
            )
        )

        if alt_text:

            fallback += (
                "<br>"
                + html.escape(
                    alt_text
                )
            )

        if inline:

            return (
                '<span class="coursecraft-image-review">'
                + fallback
                + "</span>"
            )

        return (
            '<div class="coursecraft-image-review" '
            'style="margin: 1em 0; padding: 0.75em 1em; '
            'border: 1px solid #999;">'
            + fallback
            + "</div>"
        )

    packaged = (
        media_registry.use(
            asset_id=asset_id,
            filename=(
                filename
                or None
            ),
        )
    )

    image = image_html(
        packaged,
        alt_text=(
            _value(
                block,
                "alt_text",
                "",
            )
            or ""
        ),
        title=(
            _value(
                block,
                "title",
                "",
            )
            or ""
        ),
    )


    width = _dimension(
        metadata.get(
            "width_inches"
        )
    )

    height = _dimension(
        metadata.get(
            "height_inches"
        )
    )

    alignment = _alignment(
        metadata.get(
            "alignment"
        )
    )

    styles = [
        "max-width: 100%",
        "height: auto",
    ]

    # Standalone figures use block layout. Images that are
    # semantically inline must remain inline so paragraph
    # alignment and neighboring text/punctuation continue
    # to behave like the source Word paragraph.
    if not inline:

        styles.insert(
            0,
            "display: block",
        )

    # Preserve the source display width when available,
    # but allow Canvas/the browser to calculate height
    # proportionally.
    #
    # Forcing both Word width and height makes figures
    # unnecessarily rigid in Canvas and can create poor
    # flow around captions and following content.

    if width is not None:

        styles.append(
            f"width: {width:g}in"
        )

    # -----------------------------------------------------
    # BLOCK IMAGE ALIGNMENT
    # -----------------------------------------------------
    #
    # text-align on the parent does not horizontally center
    # a fixed-width block-level <img>. Canvas therefore
    # displays a centered Word figure at the left edge even
    # when its wrapper uses text-align: center.
    #
    # Preserve actual Word block-image alignment with
    # margins on the image itself.
    #
    # Do not apply these margins to inline equation/icon
    # images.

    if not inline:

        if alignment == "center":

            styles.extend(
                [
                    "margin-left: auto",
                    "margin-right: auto",
                ]
            )

        elif alignment == "right":

            styles.extend(
                [
                    "margin-left: auto",
                    "margin-right: 0",
                ]
            )

        else:

            styles.extend(
                [
                    "margin-left: 0",
                    "margin-right: auto",
                ]
            )

    # Add the style to the image produced by media.py.

    if styles:

        style = "; ".join(
            styles
        )

        image = image.replace(
            " />",
            (
                ' style="'
                + html.escape(
                    style,
                    quote=True,
                )
                + '" />'
            ),
        )

    # Inline media is used for images that belong inside
    # another semantic unit, such as an answer choice,
    # resource link, document icon, or video icon.
    #
    # Do not wrap these images in a paragraph because
    # Canvas would place them on a separate line and create
    # unnecessary vertical space.
    if inline:
        return image

    # Block media such as figures and feedback diagrams
    # retain paragraph alignment.

    return (
        '<div class="coursecraft-figure" '
        'style="display: block; width: 100%; '
        'clear: both; margin: 0.75em 0;">'
        '<div style="text-align: '
        + alignment
        + ';">'
        + image
        + "</div>"
        "</div>"
    )


# =========================================================
# CONTENT BLOCK
# =========================================================

def render_content_block(
    block,
    media_registry=None,
    inline_images=False,
):
    """
    Render one canonical ContentBlock into Canvas-safe HTML.
    """

    kind = str(
        _value(
            block,
            "kind",
            _value(
                block,
                "type",
                "",
            ),
        )
        or ""
    ).strip().lower()

    # -----------------------------------------------------
    # PARAGRAPH
    # -----------------------------------------------------

    if kind == "paragraph":

        if (
            _value(block, "html", "")
            and str(
                _value(block, "html", "")
            ).strip()
        ):
            return str(
                _value(block, "html", "")
            )

        source_text = str(
            _value(
                block,
                "text",
                "",
            )
            or ""
        )

        if not source_text.strip():
            return ""

        metadata = _metadata(
            block
        )

        inline_content = (
            metadata.get(
                "inline_content",
                [],
            )
            or []
        )

        if inline_content:

            text = (
                _render_inline_content(
                    inline_content,
                    media_registry=media_registry,
                )
            )

        else:

            from qti.math_renderer import (
                render_embedded_latex,
            )

            text = (
                render_embedded_latex(
                    source_text
                )
            )

        # ---------------------------------------------
        # FIGURE CAPTION
        # ---------------------------------------------
        #
        # Preserve figure captions as normal readable
        # Canvas text while keeping them visually attached
        # to the preceding figure.
        #
        # The canonical builder has already separated the
        # figure image from the caption paragraph.

        source_style = str(
            metadata.get(
                "source_style",
                "",
            )
            or ""
        ).strip().lower()

        is_figure_caption = bool(
            re.match(
                r"^figure\s+\d+\s*\.",
                source_text.strip(),
                re.IGNORECASE,
            )
        )

        if is_figure_caption:

            return (
                '<p class="coursecraft-figure-caption" '
                'style="margin-top: 0.25em; '
                'margin-bottom: 0.75em; '
                'line-height: 1.4;">'
                + text
                + "</p>"
            )

        alignment = _alignment(
            metadata.get(
                "alignment"
            )
        )

        if alignment in {
            "center",
            "right",
            "justify",
        }:

            return (
                '<p style="text-align: '
                + alignment
                + ';">'
                + text
                + "</p>"
            )

        return (
            "<p>"
            + text
            + "</p>"
        )

    # -----------------------------------------------------
    # HEADING
    # -----------------------------------------------------

    if kind == "heading":

        source_text = str(
            _value(
                block,
                "text",
                "",
            )
            or ""
        )

        if not source_text.strip():
            return ""

        metadata = _metadata(
            block
        )

        inline_content = (
            metadata.get(
                "inline_content",
                [],
            )
            or []
        )

        if inline_content:

            text = (
                _render_inline_content(
                    inline_content,
                    media_registry=media_registry,
                )
            )

        else:

            from qti.math_renderer import (
                render_embedded_latex,
            )

            text = (
                render_embedded_latex(
                    source_text
                )
            )

        try:

            level = int(
                _value(
                    block,
                    "level",
                    2,
                )
                or 2
            )

        except (
            TypeError,
            ValueError,
        ):

            level = 2

        level = max(
            1,
            min(
                level,
                6,
            ),
        )

        alignment = _alignment(
            metadata.get(
                "alignment"
            )
        )

        if alignment in {
            "center",
            "right",
            "justify",
        }:

            return (
                f'<h{level} style="text-align: '
                + alignment
                + ';">'
                + text
                + f"</h{level}>"
            )

        return (
            f"<h{level}>"
            + text
            + f"</h{level}>"
        )

    # -----------------------------------------------------
    # IMAGE
    # -----------------------------------------------------

    if kind == "image":

        return _image_html(
            block,
            media_registry,
            inline=inline_images,
        )

    # -----------------------------------------------------
    # TABLE
    # -----------------------------------------------------

    if kind == "table":

        return _table_html(
            block
        )

    # -----------------------------------------------------
    # MATH
    # -----------------------------------------------------

    if kind == "math":

        latex = str(
            _value(
                block,
                "latex",
                "",
            )
            or ""
        ).strip()

        if not latex:
            return ""

        # -------------------------------------------------
        # CANVAS MATH
        # -------------------------------------------------
        #
        # Rich document math uses the same Canvas equation
        # representation as question prompts, choices, and
        # feedback.
        #
        # Import locally to avoid a module-level circular
        # dependency:
        #
        #     math_renderer -> rich_content
        #     rich_content  -> math_renderer
        # -------------------------------------------------

        from qti.math_renderer import (
            latex_to_canvas_html,
        )

        rendered_math = (
            latex_to_canvas_html(
                latex
            )
        )

        if not rendered_math:
            return ""

        return (
            '<p class="coursecraft-math">'
            + rendered_math
            + "</p>"
        )


    raise ValueError(
        "Unsupported rich content block: "
        + str(
            _value(
                block,
                "kind",
                _value(
                    block,
                    "type",
                    "unknown",
                ),
            )
        )
    )

# =========================================================
# WORD LIST RENDERING
# =========================================================

def _list_style(
    list_format,
):
    """
    Map Word numbering formats to Canvas-safe HTML lists.
    """

    value = str(
        list_format
        or ""
    ).strip()

    mapping = {
        "decimal": (
            "ol",
            "decimal",
        ),
        "lowerLetter": (
            "ol",
            "lower-alpha",
        ),
        "upperLetter": (
            "ol",
            "upper-alpha",
        ),
        "lowerRoman": (
            "ol",
            "lower-roman",
        ),
        "upperRoman": (
            "ol",
            "upper-roman",
        ),
    }

    if value == "bullet":
        return (
            "ul",
            None,
        )

    return mapping.get(
        value,
        (
            "ul",
            None,
        ),
    )


def _render_list_item_content(
    block,
    media_registry=None,
):
    """
    Render the inside of one Word list item.

    Unlike render_content_block(), this intentionally does
    not add a surrounding paragraph because the semantic
    container is the <li> element.
    """

    source_text = str(
        _value(
            block,
            "text",
            "",
        )
        or ""
    )

    metadata = _metadata(
        block
    )

    inline_content = (
        metadata.get(
            "inline_content",
            [],
        )
        or []
    )

    if inline_content:

        return _render_inline_content(
            inline_content,
            media_registry=media_registry,
        )

    from qti.math_renderer import (
        render_embedded_latex,
    )

    return render_embedded_latex(
        source_text
    )


# =========================================================
# CONTENT BLOCK LIST
# =========================================================

def render_content_blocks(
    blocks,
    media_registry=None,
    inline_images=False,
):
    """
    Render ordered canonical ContentBlocks.

    Consecutive Word list paragraphs are preserved as real
    HTML lists instead of being flattened into paragraphs.

    Source order is preserved exactly.
    """

    source_blocks = list(
        blocks
        or []
    )

    rendered = []
    index = 0

    while index < len(
        source_blocks
    ):

        block = source_blocks[
            index
        ]

        metadata = _metadata(
            block
        )

        is_list_item = bool(
            metadata.get(
                "is_list_item",
                False,
            )
        )

        if not is_list_item:

            value = render_content_block(
                block,
                media_registry=(
                    media_registry
                ),
                inline_images=(
                    inline_images
                ),
            )

            if value:
                rendered.append(
                    value
                )

            index += 1
            continue

        # -------------------------------------------------
        # CONSECUTIVE WORD LIST
        # -------------------------------------------------

        list_format = metadata.get(
            "list_format"
        )

        list_level = metadata.get(
            "list_level"
        )

        num_id = metadata.get(
            "num_id"
        )

        tag, list_style = _list_style(
            list_format
        )

        items = []

        while index < len(
            source_blocks
        ):

            candidate = source_blocks[
                index
            ]

            candidate_metadata = (
                _metadata(
                    candidate
                )
            )

            if not candidate_metadata.get(
                "is_list_item",
                False,
            ):
                break

            # A change in Word numbering identity, nesting
            # level, or numbering format begins a new list.
            if (
                candidate_metadata.get(
                    "num_id"
                )
                != num_id
                or candidate_metadata.get(
                    "list_level"
                )
                != list_level
                or candidate_metadata.get(
                    "list_format"
                )
                != list_format
            ):
                break

            item_html = (
                _render_list_item_content(
                    candidate,
                    media_registry=(
                        media_registry
                    ),
                )
            )

            if item_html:

                items.append(
                    '<li style="margin-bottom: 0.2em;">'
                    + item_html
                    + "</li>"
                )

            index += 1

        if not items:
            continue

        # Avoid unnecessary extra space after the final
        # item while retaining readable separation between
        # the individual Word list entries.
        items[-1] = items[-1].replace(
            ' style="margin-bottom: 0.2em;"',
            "",
            1,
        )

        # Preserve Word list indentation even when a list
        # begins at a deeper numbering level without an
        # explicit parent list item.
        #
        # Some curriculum documents use level 1 primarily
        # as visual indentation (for example feedback
        # instruction bullets), so do not invent a parent
        # <li> merely because list_level > 0.

        try:

            indentation_level = int(
                list_level
                or 0
            )

        except (
            TypeError,
            ValueError,
        ):

            indentation_level = 0

        indentation_level = max(
            0,
            indentation_level,
        )

        padding_left = (
            2.0
            + (
                indentation_level
                * 1.5
            )
        )

        styles = [
            "margin-top: 0.35em",
            "margin-bottom: 0.75em",
            f"padding-left: {padding_left:g}em",
        ]

        if list_style:
            styles.append(
                "list-style-type: "
                + list_style
            )

        rendered.append(
            "<"
            + tag
            + ' style="'
            + "; ".join(styles)
            + ';">'
            + "\n"
            + "\n".join(items)
            + "\n</"
            + tag
            + ">"
        )

    return "\n".join(
        rendered
    )


# =========================================================
# GENERAL FEEDBACK CONTENT
# =========================================================

def _render_feedback_split_inline_content(
    segments,
    inline_content,
    media_registry=None,
):
    """
    Reconcile authored feedback paragraph boundaries with
    inline rich content.

    Word source text preserves blank-line paragraph
    boundaries, while inline_content preserves embedded
    images but may flatten those boundaries.

    Reconciliation is accepted only when:

    1. exactly two source paragraphs exist,
    2. the first inline text run begins exactly with the
       complete first source paragraph, and
    3. after removing that exact prefix, the remaining
       inline visible text matches the second source
       paragraph after conservative whitespace
       normalization.

    This preserves inline images without guessing where
    source paragraph boundaries belong.
    """

    segments = [
        str(segment or "").strip()
        for segment in (
            segments
            or []
        )
        if str(segment or "").strip()
    ]

    inline_content = list(
        inline_content
        or []
    )

    if (
        len(segments) != 2
        or not inline_content
    ):
        return None

    if not any(
        isinstance(part, dict)
        and part.get("kind") == "image"
        for part in inline_content
    ):
        return None

    first_inline = inline_content[0]

    if (
        not isinstance(first_inline, dict)
        or first_inline.get("kind") != "text"
    ):
        return None

    first_segment = segments[0]
    second_segment = segments[1]

    first_inline_text = str(
        first_inline.get(
            "text",
            "",
        )
        or ""
    )

    # The complete first authored paragraph must be an
    # exact prefix of the first flattened inline text run.
    if not first_inline_text.startswith(
        first_segment
    ):
        return None

    remaining_inline = [
        dict(part)
        if isinstance(part, dict)
        else part
        for part in inline_content
    ]

    remaining_first = (
        remaining_inline[0]
    )

    remaining_first[
        "text"
    ] = (
        first_inline_text[
            len(first_segment):
        ]
    )

    # Remove an empty leading text run after consuming the
    # first source paragraph.
    if not str(
        remaining_first.get(
            "text",
            "",
        )
        or ""
    ):

        remaining_inline = (
            remaining_inline[1:]
        )

    def normalized_text(value):
        return re.sub(
            r"\s+",
            " ",
            str(value or ""),
        ).strip()

    remaining_visible_text = "".join(
        str(
            part.get(
                "text",
                "",
            )
            or ""
        )
        for part in remaining_inline
        if (
            isinstance(part, dict)
            and part.get("kind")
            == "text"
        )
    )

    # Prove that the remaining inline text is exactly the
    # second authored paragraph before retaining its rich
    # image runs.
    if (
        normalized_text(
            remaining_visible_text
        )
        != normalized_text(
            second_segment
        )
    ):
        return None

    from qti.math_renderer import (
        render_embedded_latex,
    )

    first_html = (
        render_embedded_latex(
            first_segment
        )
    )

    second_html = (
        _render_inline_content(
            remaining_inline,
            media_registry=media_registry,
        )
    )

    if (
        not first_html
        or not second_html
    ):
        return None

    return [
        "<p>"
        + first_html
        + "</p>",
        "<p>"
        + second_html
        + "</p>",
    ]


def _render_feedback_text_paragraphs(
    source_text,
    media_registry=None,
    inline_content=None,
    strong=False,
):
    """
    Render one source feedback text block while preserving
    authored blank-line paragraph boundaries.

    Word Heading-5 feedback frequently stores multiple
    visible paragraphs inside one source block, for example:

        In cell C11, enter:

            =150*1000

    Canvas may collapse blank-line <br/> sequences inside a
    single paragraph. Split only true blank-line boundaries
    into separate <p> elements while preserving ordinary
    single line breaks inside each paragraph.

    This is feedback-specific and does not alter shared
    plain-text rendering behavior.
    """

    source_text = str(
        source_text
        or ""
    )

    if not source_text.strip():
        return []

    segments = [
        segment
        for segment in re.split(
            r"\n\s*\n+",
            source_text,
        )
        if segment.strip()
    ]

    rendered = []

    # ---------------------------------------------
    # BLANK-LINE + INLINE RICH CONTENT
    # ---------------------------------------------
    #
    # Word may preserve paragraph boundaries only in
    # source_text while inline_content preserves embedded
    # images but flattens those same boundaries.
    #
    # Reconcile both representations only when their text
    # relationship can be proven exactly.

    if (
        inline_content
        and len(segments) > 1
    ):

        reconciled = (
            _render_feedback_split_inline_content(
                segments,
                inline_content,
                media_registry=media_registry,
            )
        )

        if reconciled is not None:

            if strong:

                return [
                    "<p><strong>"
                    + value[3:-4]
                    + "</strong></p>"
                    if (
                        value.startswith("<p>")
                        and value.endswith("</p>")
                    )
                    else value
                    for value in reconciled
                ]

            return reconciled

    for segment in segments:

        # Preserve inline-content rendering only when the
        # source block remains a single semantic paragraph.
        # Splitting inline runs across independently parsed
        # source segments would lose their source mapping.
        if (
            inline_content
            and len(segments) == 1
        ):

            # -----------------------------------------
            # LEADING INLINE IMAGE
            # -----------------------------------------
            #
            # Word can store a displayed equation image
            # at the beginning of the same paragraph that
            # contains the following feedback sentence:
            #
            #     [equation image]
            #     In cell D11, this calculation...
            #
            # Rendering the complete inline sequence inside
            # one <p> produces:
            #
            #     <img>In cell D11...
            #
            # in Canvas.
            #
            # Preserve only a LEADING image as its own
            # block when visible text follows it. Images
            # between text runs remain genuinely inline
            # (for example scientific units such as J/g°C).

            first_inline = (
                inline_content[0]
                if inline_content
                else None
            )

            has_following_text = any(
                isinstance(part, dict)
                and part.get("kind") == "text"
                and str(
                    part.get("text", "")
                    or ""
                ).strip()
                for part in inline_content[1:]
            )

            leading_image = bool(
                isinstance(
                    first_inline,
                    dict,
                )
                and first_inline.get(
                    "kind"
                )
                == "image"
                and has_following_text
            )

            if leading_image:

                image_value = (
                    _render_inline_content(
                        [first_inline],
                        media_registry=media_registry,
                    )
                )

                if image_value:

                    rendered.append(
                        '<div class="coursecraft-figure" '
                        'style="display: block; width: 100%; '
                        'clear: both; margin: 0.75em 0;">'
                        + image_value
                        + "</div>"
                    )

                from qti.math_renderer import (
                    render_embedded_latex,
                )

                value = (
                    render_embedded_latex(
                        segment.strip()
                    )
                )

            else:

                value = _render_inline_content(
                    inline_content,
                    media_registry=media_registry,
                )

        else:

            from qti.math_renderer import (
                render_embedded_latex,
            )

            value = render_embedded_latex(
                segment.strip()
            )

        if not value:
            continue

        if strong:
            rendered.append(
                "<p><strong>"
                + value
                + "</strong></p>"
            )

        else:
            rendered.append(
                "<p>"
                + value
                + "</p>"
            )

    return rendered


def _feedback_soft_break_pair(
    first,
    second,
):
    """
    Return True only for the conservative DSL feedback
    pattern that should render like Shift+Return in Canvas:

        paragraph: Answer: ...
        paragraph: explanation...

    Heading-styled feedback, rich content, blank-line
    source paragraphs, images, tables, and math remain
    governed by the existing rich feedback renderer.
    """

    if first is None or second is None:
        return False

    first_kind = str(
        _value(
            first,
            "kind",
            _value(
                first,
                "type",
                "",
            ),
        )
        or ""
    ).strip().lower()

    second_kind = str(
        _value(
            second,
            "kind",
            _value(
                second,
                "type",
                "",
            ),
        )
        or ""
    ).strip().lower()

    if (
        first_kind != "paragraph"
        or second_kind != "paragraph"
    ):
        return False

    first_text = str(
        _value(
            first,
            "text",
            "",
        )
        or ""
    ).strip()

    second_text = str(
        _value(
            second,
            "text",
            "",
        )
        or ""
    ).strip()

    if (
        not first_text
        or not second_text
    ):
        return False

    normalized = (
        first_text.lower()
    )

    is_answer_line = (
        normalized.startswith(
            "answer:"
        )
        or normalized.startswith(
            "answers:"
        )
        or normalized.startswith(
            "correct answer:"
        )
        or normalized.startswith(
            "correct answers:"
        )
    )

    if not is_answer_line:
        return False

    # Do not collapse authored multi-paragraph source
    # content into a soft break.
    if (
        "\n\n" in first_text
        or "\n\n" in second_text
    ):
        return False

    # Text-only inline runs are safe to combine and allow
    # us to preserve authored bold/italic formatting.
    #
    # Images or other rich inline objects remain on the
    # existing rich feedback path.

    first_inline = (
        _metadata(
            first
        ).get(
            "inline_content",
            [],
        )
        or []
    )

    second_inline = (
        _metadata(
            second
        ).get(
            "inline_content",
            [],
        )
        or []
    )

    for inline_parts in (
        first_inline,
        second_inline,
    ):

        if any(
            not isinstance(
                part,
                dict,
            )
            or part.get(
                "kind"
            )
            != "text"
            for part in inline_parts
        ):
            return False

    return True


def render_feedback_content_blocks(
    blocks,
    media_registry=None,
):
    """
    Render ordered General Feedback for Canvas.

    DSL curriculum frequently uses Word Heading 5 as a
    visual authoring style for the entire feedback region.
    Those source headings are not semantic Canvas headings.

    Canvas presentation rules:

        Answer:/Answers: -> bold paragraph
        feedback prose   -> normal paragraph
        math             -> normal rich math rendering
        images/tables    -> normal rich rendering

    Source metadata remains unchanged.
    """

    rendered = []

    source_blocks = list(
        blocks
        or []
    )

    index = 0

    while index < len(
        source_blocks
    ):

        block = source_blocks[
            index
        ]

        next_block = (
            source_blocks[
                index + 1
            ]
            if (
                index + 1
                < len(
                    source_blocks
                )
            )
            else None
        )

        # ---------------------------------------------
        # CANVAS SOFT FEEDBACK BREAK
        # ---------------------------------------------
        #
        # Consecutive plain source paragraphs authored as:
        #
        #     Answer: ...
        #     explanation...
        #
        # should display with Shift+Return-like spacing,
        # not as two widely separated Canvas paragraphs.

        if _feedback_soft_break_pair(
            block,
            next_block,
        ):

            first_inline = (
                _metadata(
                    block
                ).get(
                    "inline_content",
                    [],
                )
                or []
            )

            second_inline = (
                _metadata(
                    next_block
                ).get(
                    "inline_content",
                    [],
                )
                or []
            )

            if first_inline:

                answer_html = (
                    _render_inline_content(
                        first_inline,
                        media_registry=(
                            media_registry
                        ),
                    )
                )

            else:

                from qti.math_renderer import (
                    render_embedded_latex,
                )

                answer_html = (
                    render_embedded_latex(
                        str(
                            _value(
                                block,
                                "text",
                                "",
                            )
                            or ""
                        ).strip()
                    )
                )

            if second_inline:

                explanation_html = (
                    _render_inline_content(
                        second_inline,
                        media_registry=(
                            media_registry
                        ),
                    )
                )

            else:

                from qti.math_renderer import (
                    render_embedded_latex,
                )

                explanation_html = (
                    render_embedded_latex(
                        str(
                            _value(
                                next_block,
                                "text",
                                "",
                            )
                            or ""
                        ).strip()
                    )
                )

            rendered.append(
                "<p>"
                + answer_html
                + "<br/>"
                + explanation_html
                + "</p>"
            )

            index += 2
            continue

        kind = str(
            _value(
                block,
                "kind",
                _value(
                    block,
                    "type",
                    "",
                ),
            )
            or ""
        ).strip().lower()

        # -------------------------------------------------
        # FEEDBACK TEXT
        # -------------------------------------------------

        if kind in {
            "paragraph",
            "heading",
        }:

            source_text = str(
                _value(
                    block,
                    "text",
                    "",
                )
                or ""
            )

            if not source_text.strip():
                continue

            metadata = _metadata(
                block
            )

            inline_content = (
                metadata.get(
                    "inline_content",
                    [],
                )
                or []
            )

            if inline_content:

                text = (
                    _render_inline_content(
                        inline_content,
                        media_registry=media_registry,
                    )
                )

            else:

                # Import locally to preserve the existing
                # rich_content <-> math_renderer dependency.
                from qti.math_renderer import (
                    render_embedded_latex,
                )

                text = (
                    render_embedded_latex(
                        source_text
                    )
                )

            normalized = (
                source_text
                .strip()
                .lower()
            )

            is_answer_line = (
                normalized.startswith(
                    "answer:"
                )
                or normalized.startswith(
                    "answers:"
                )
                or normalized.startswith(
                    "correct answer:"
                )
                or normalized.startswith(
                    "correct answers:"
                )
            )

            rendered.extend(
                _render_feedback_text_paragraphs(
                    source_text,
                    media_registry=(
                        media_registry
                    ),
                    inline_content=(
                        inline_content
                    ),
                    strong=(
                        is_answer_line
                    ),
                )
            )

            index += 1
            continue

        # -------------------------------------------------
        # RICH FEEDBACK CONTENT
        # -------------------------------------------------

        value = render_content_block(
            block,
            media_registry=(
                media_registry
            ),
        )

        if value:
            rendered.append(
                value
            )

        index += 1

    return "\n".join(
        rendered
    )
