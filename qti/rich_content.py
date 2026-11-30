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
        return {
            "width_inches": block.get(
                "width_inches"
            ),
            "height_inches": block.get(
                "height_inches"
            ),
            "alignment": block.get(
                "alignment"
            ),
        }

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

    if not filename:

        raise ValueError(
            "Rich image block has no filename."
        )

    packaged = (
        media_registry.use(
            filename=filename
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

    metadata = _metadata(
        block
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

    # Paragraph alignment is more consistently preserved
    # by Canvas than relying on image float rules.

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

        text = _escape_text(
            _value(block, "text", "")
        )

        if not text:
            return ""

        return (
            "<p>"
            + text.replace(
                "\n",
                "<br />"
            )
            + "</p>"
        )

    # -----------------------------------------------------
    # HEADING
    # -----------------------------------------------------

    if kind == "heading":

        text = _escape_text(
            _value(block, "text", "")
        )

        if not text:
            return ""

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

        # Keep canonical LaTeX available to Canvas rather
        # than silently discarding the equation.
        #
        # qti.math_renderer can later provide a richer
        # Canvas equation representation.

        return (
            '<p class="coursecraft-math">'
            + _escape_text(
                latex
            )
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
        )

        if value:
            rendered.append(
                value
            )

    return "\n".join(
        rendered
    )
