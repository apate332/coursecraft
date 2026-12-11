import html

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
            "runs",
            "hyperlinks",
            "inline_content",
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
    existing = str(
        _value(
            block,
            "html",
            "",
        )
        or ""
    ).strip()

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

    rendered_rows = []

    for row in rows:

        cells = []

        for cell in (
            row
            or []
        ):

            cells.append(
                "<td>"
                + _escape_text(
                    cell
                )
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
        '<table border="1">'
        "<tbody>"
        + "".join(
            rendered_rows
        )
        + "</tbody>"
        "</table>"
    )


# =========================================================
# IMAGE
# =========================================================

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

        raise ValueError(
            "Rich image block has no asset identity."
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
    ]

    # Preserve Word dimensions as closely as practical
    # while still preventing an image from overflowing
    # the Canvas content area.

    if width is not None:

        styles.append(
            f"width: {width:g}in"
        )

    if height is not None:

        styles.append(
            f"height: {height:g}in"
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
        '<p style="text-align: '
        + alignment
        + ';">'
        + image
        + "</p>"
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
# CONTENT BLOCK LIST
# =========================================================

def render_content_blocks(
    blocks,
    media_registry=None,
    inline_images=False,
):
    """
    Render an ordered list of canonical ContentBlocks.

    Source order is preserved exactly.
    """

    rendered = []

    for block in (
        blocks
        or []
    ):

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

    return "\n".join(
        rendered
    )


# =========================================================
# GENERAL FEEDBACK CONTENT
# =========================================================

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

    for block in (
        blocks
        or []
    ):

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

            if is_answer_line:

                rendered.append(
                    "<p><strong>"
                    + text
                    + "</strong></p>"
                )

            else:

                rendered.append(
                    "<p>"
                    + text
                    + "</p>"
                )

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

    return "\n".join(
        rendered
    )
