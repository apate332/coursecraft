from pathlib import Path
import subprocess
import tempfile

import pymupdf


# =========================================================
# CONSTANTS
# =========================================================

POINTS_PER_INCH = 72.0

DEFAULT_DIMENSION_TOLERANCE = 2.0


# =========================================================
# SOURCE VISUALS
# =========================================================

def grouped_drawing_assets(
    assets,
):
    """
    Return unresolved canonical Word grouped drawings in
    source order.
    """

    return [
        asset
        for asset in assets
        if (
            asset.get("visual_type")
            == "grouped_drawing"
            and asset.get(
                "requires_render",
                False,
            )
        )
    ]


def expected_size_points(
    asset,
):
    """
    Convert canonical Word display dimensions from inches
    to PDF/Word points.
    """

    width = asset.get(
        "width_inches"
    )

    height = asset.get(
        "height_inches"
    )

    if (
        width is None
        or height is None
    ):
        return (
            None,
            None,
        )

    return (
        float(width)
        * POINTS_PER_INCH,
        float(height)
        * POINTS_PER_INCH,
    )


# =========================================================
# PDF VECTOR INVENTORY
# =========================================================

def pdf_vector_candidates(
    pdf_path,
):
    """
    Return Word-rendered PDF vector drawing candidates in
    page/drawing order.
    """

    candidates = []

    document = pymupdf.open(
        str(pdf_path)
    )

    try:

        for page_index in range(
            document.page_count
        ):

            page = document[
                page_index
            ]

            drawings = (
                page.get_drawings()
            )

            for drawing_index, drawing in enumerate(
                drawings,
                start=1,
            ):

                rect = drawing.get(
                    "rect"
                )

                if rect is None:
                    continue

                rect = pymupdf.Rect(
                    rect
                )

                candidates.append(
                    {
                        "page_number": (
                            page_index + 1
                        ),

                        "drawing_number": (
                            drawing_index
                        ),

                        "rect": (
                            rect
                        ),

                        "width_points": (
                            rect.width
                        ),

                        "height_points": (
                            rect.height
                        ),
                    }
                )

    finally:

        document.close()

    return candidates


# =========================================================
# DIMENSION MATCHING
# =========================================================

def dimensions_match(
    asset,
    candidate,
    tolerance=DEFAULT_DIMENSION_TOLERANCE,
):
    """
    Return True when a rendered PDF vector rectangle is
    dimensionally consistent with a canonical Word grouped
    drawing.
    """

    (
        expected_width,
        expected_height,
    ) = expected_size_points(
        asset
    )

    if (
        expected_width is None
        or expected_height is None
    ):
        return False

    return (
        abs(
            candidate[
                "width_points"
            ]
            - expected_width
        )
        <= tolerance
        and
        abs(
            candidate[
                "height_points"
            ]
            - expected_height
        )
        <= tolerance
    )


# =========================================================
# RENDER ONE PDF REGION
# =========================================================

def render_pdf_candidate(
    pdf_path,
    candidate,
    *,
    scale=3.0,
    padding=2.0,
):
    """
    Render one matched Word/PDF vector rectangle to PNG
    bytes.
    """

    document = pymupdf.open(
        str(pdf_path)
    )

    try:

        page = document[
            candidate[
                "page_number"
            ]
            - 1
        ]

        rect = pymupdf.Rect(
            candidate[
                "rect"
            ]
        )

        clip = pymupdf.Rect(
            rect.x0 - padding,
            rect.y0 - padding,
            rect.x1 + padding,
            rect.y1 + padding,
        )

        pixmap = page.get_pixmap(
            matrix=pymupdf.Matrix(
                scale,
                scale,
            ),
            clip=clip,
            alpha=False,
        )

        return {
            "bytes": pixmap.tobytes(
                "png"
            ),

            "pixel_width": (
                pixmap.width
            ),

            "pixel_height": (
                pixmap.height
            ),

            "content_type": (
                "image/png"
            ),
        }

    finally:

        document.close()


# =========================================================
# SOURCE TEXT ANCHORS
# =========================================================

def _meaningful_text(
    block,
):
    """
    Return meaningful paragraph/heading text suitable for
    locating a source position in Word's rendered PDF.
    """

    if block.get("type") not in {
        "paragraph",
        "heading",
    }:
        return None

    text = str(
        block.get("text")
        or ""
    ).strip()

    return text or None


def grouped_drawing_contexts(
    blocks,
):
    """
    Return grouped Word drawings together with their nearest
    meaningful source-text anchors.

    Source order is preserved.
    """

    contexts = []

    for position, block in enumerate(
        blocks
    ):

        if not (
            block.get("type") == "image"
            and block.get("visual_type")
            == "grouped_drawing"
        ):
            continue

        previous_text = None
        next_text = None

        for candidate in reversed(
            blocks[:position]
        ):

            previous_text = (
                _meaningful_text(
                    candidate
                )
            )

            if previous_text:
                break

        for candidate in blocks[
            position + 1:
        ]:

            next_text = (
                _meaningful_text(
                    candidate
                )
            )

            if next_text:
                break

        contexts.append(
            {
                "asset_id": block.get(
                    "id"
                ),

                "source_index": block.get(
                    "index"
                ),

                "width_inches": block.get(
                    "width_inches"
                ),

                "height_inches": block.get(
                    "height_inches"
                ),

                "previous_text": (
                    previous_text
                ),

                "next_text": (
                    next_text
                ),
            }
        )

    return contexts


# =========================================================
# PDF TEXT OCCURRENCES
# =========================================================

def pdf_text_occurrences(
    pdf_path,
    text,
):
    """
    Locate every occurrence of source text in the rendered
    Word PDF.

    Results are returned in document order.
    """

    if not text:
        return []

    occurrences = []

    document = pymupdf.open(
        str(pdf_path)
    )

    try:

        for page_index in range(
            document.page_count
        ):

            page = document[
                page_index
            ]

            rectangles = page.search_for(
                text
            )

            for rect in rectangles:

                occurrences.append(
                    {
                        "page_number": (
                            page_index + 1
                        ),

                        "rect": (
                            pymupdf.Rect(
                                rect
                            )
                        ),
                    }
                )

    finally:

        document.close()

    return occurrences


# =========================================================
# PDF DOCUMENT POSITIONS
# =========================================================

def _pdf_position(
    occurrence,
):
    """
    Comparable PDF document position.

    PyMuPDF coordinates increase downward, so page + y + x
    gives a stable forward ordering.
    """

    rect = occurrence[
        "rect"
    ]

    return (
        occurrence[
            "page_number"
        ],
        rect.y0,
        rect.x0,
    )


def _pdf_end_position(
    occurrence,
):
    """
    Comparable position immediately after a PDF text
    occurrence.
    """

    rect = occurrence[
        "rect"
    ]

    return (
        occurrence[
            "page_number"
        ],
        rect.y1,
        rect.x1,
    )


def _after_position(
    occurrence,
    position,
):
    if position is None:
        return True

    return (
        _pdf_position(
            occurrence
        )
        > position
    )


# =========================================================
# ORDERED TEXT-ANCHOR PAIRING
# =========================================================

def ordered_anchor_pairs(
    pdf_path,
    contexts,
):
    """
    Resolve grouped-drawing source anchors monotonically
    through the rendered PDF.

    This deliberately does not assume anchor text is unique.

    For each grouped drawing:

        previous anchor
            <
        visual
            <
        next anchor

    and each successive visual must occur at or after the
    previously resolved source region.

    This function returns localization evidence only.
    It does not render or mutate canonical assets.
    """

    results = []

    cursor = None

    for context in contexts:

        previous_hits = (
            pdf_text_occurrences(
                pdf_path,
                context.get(
                    "previous_text"
                ),
            )
        )

        next_hits = (
            pdf_text_occurrences(
                pdf_path,
                context.get(
                    "next_text"
                ),
            )
        )

        candidates = []

        for previous in previous_hits:

            if not _after_position(
                previous,
                cursor,
            ):
                continue

            previous_position = (
                _pdf_position(
                    previous
                )
            )

            for next_hit in next_hits:

                next_position = (
                    _pdf_position(
                        next_hit
                    )
                )

                if (
                    next_position
                    <= previous_position
                ):
                    continue

                page_span = (
                    next_hit[
                        "page_number"
                    ]
                    - previous[
                        "page_number"
                    ]
                )

                # Prefer anchors on the same page.
                # A one-page span remains possible for
                # visuals crossing a page boundary.
                if page_span > 1:
                    continue

                if page_span == 0:

                    vertical_gap = (
                        next_hit[
                            "rect"
                        ].y0
                        - previous[
                            "rect"
                        ].y1
                    )

                else:

                    vertical_gap = None

                candidates.append(
                    {
                        "previous": previous,
                        "next": next_hit,
                        "page_span": page_span,
                        "vertical_gap": (
                            vertical_gap
                        ),
                    }
                )

        # ---------------------------------------------
        # Candidate ranking
        # ---------------------------------------------
        #
        # 1. same-page anchors
        # 2. smallest positive region
        # 3. earliest remaining document position

        def candidate_key(
            candidate,
        ):
            """
            Prefer the earliest plausible source region.

            Repeated labels may occur throughout the
            document, so locality in forward PDF order is
            more important than finding the globally
            smallest anchor gap.
            """

            previous_position = (
                _pdf_position(
                    candidate[
                        "previous"
                    ]
                )
            )

            page_span = candidate[
                "page_span"
            ]

            gap = candidate[
                "vertical_gap"
            ]

            if gap is None:
                gap_score = float(
                    "inf"
                )
            else:
                gap_score = abs(
                    gap
                )

            return (
                previous_position,
                page_span,
                gap_score,
            )

        candidates.sort(
            key=candidate_key
        )

        chosen = (
            candidates[0]
            if candidates
            else None
        )

        if chosen:

            # Advance only to the previous anchor rather
            # than the next anchor. The next anchor for one
            # visual may legitimately become the previous
            # anchor for the following visual.
            cursor = _pdf_end_position(
                chosen[
                    "previous"
                ]
            )

        results.append(
            {
                **context,
                "anchor_match": chosen,
                "anchor_candidate_count": (
                    len(candidates)
                ),
            }
        )

    return results


# =========================================================
# ANCHOR-REGION VECTOR MATCHING
# =========================================================

def vector_candidates_in_anchor_region(
    pdf_candidates,
    anchor_match,
):
    """
    Return PDF vector candidates lying between the matched
    source-text anchors.

    For same-page anchor pairs, require the vector rectangle
    to lie substantially between the previous and next
    anchors.

    For one-page spans, allow candidates on either boundary
    page in the corresponding remaining page region.
    """

    if not anchor_match:
        return []

    previous = anchor_match[
        "previous"
    ]

    next_hit = anchor_match[
        "next"
    ]

    previous_page = previous[
        "page_number"
    ]

    next_page = next_hit[
        "page_number"
    ]

    previous_rect = previous[
        "rect"
    ]

    next_rect = next_hit[
        "rect"
    ]

    results = []

    for candidate in pdf_candidates:

        page_number = candidate[
            "page_number"
        ]

        rect = candidate[
            "rect"
        ]

        if previous_page == next_page:

            if page_number != previous_page:
                continue

            if (
                rect.y0
                < previous_rect.y1
            ):
                continue

            if (
                rect.y1
                > next_rect.y0
            ):
                continue

        else:

            if page_number == previous_page:

                if (
                    rect.y0
                    < previous_rect.y1
                ):
                    continue

            elif page_number == next_page:

                if (
                    rect.y1
                    > next_rect.y0
                ):
                    continue

            else:
                continue

        results.append(
            candidate
        )

    return results


def ranked_vector_matches(
    asset,
    candidates,
):
    """
    Rank PDF vectors by dimensional similarity to a
    canonical grouped Word drawing.
    """

    (
        expected_width,
        expected_height,
    ) = expected_size_points(
        asset
    )

    if (
        expected_width is None
        or expected_height is None
    ):
        return []

    ranked = []

    for candidate in candidates:

        width_error = abs(
            candidate[
                "width_points"
            ]
            - expected_width
        )

        height_error = abs(
            candidate[
                "height_points"
            ]
            - expected_height
        )

        total_error = (
            width_error
            + height_error
        )

        ranked.append(
            {
                "candidate": candidate,
                "width_error": width_error,
                "height_error": height_error,
                "total_error": total_error,
            }
        )

    ranked.sort(
        key=lambda item: (
            # PDF geometry is floating-point data.
            # Differences below 0.001 pt are not
            # meaningful for Word visual identity.
            #
            # Treat effectively equal dimension scores
            # as ties, then preserve rendered PDF order.
            round(
                item["total_error"],
                3,
            ),
            item["candidate"][
                "page_number"
            ],
            item["candidate"][
                "drawing_number"
            ],
        )
    )

    return ranked


# =========================================================
# MATERIALIZE SINGLE-VECTOR MATCH
# =========================================================

def materialize_vector_match(
    pdf_path,
    asset,
    ranked_match,
    *,
    scale=3.0,
    padding=2.0,
):
    """
    Materialize one high-confidence Word grouped drawing
    from its matched PDF vector rectangle.

    Returns a new dictionary of rendered media fields.
    The caller decides whether/how to mutate the canonical
    asset.
    """

    candidate = ranked_match[
        "candidate"
    ]

    rendered = render_pdf_candidate(
        pdf_path,
        candidate,
        scale=scale,
        padding=padding,
    )

    asset_id = str(
        asset.get("id")
        or "grouped_visual"
    )

    safe_id = (
        asset_id
        .strip()
        .lower()
        .replace(" ", "_")
    )

    filename = (
        "coursecraft_"
        + safe_id
        + "_word_render.png"
    )

    return {
        "filename": filename,
        "content_type": "image/png",
        "bytes": rendered[
            "bytes"
        ],
        "pixel_width": rendered[
            "pixel_width"
        ],
        "pixel_height": rendered[
            "pixel_height"
        ],
        "requires_render": False,
        "render_strategy": (
            "single_vector"
        ),
        "render_page_number": (
            candidate[
                "page_number"
            ]
        ),
        "render_drawing_number": (
            candidate[
                "drawing_number"
            ]
        ),
        "render_dimension_error": (
            ranked_match[
                "total_error"
            ]
        ),
    }


# =========================================================
# PAGE-LEVEL VECTOR FALLBACK
# =========================================================

def page_vector_matches(
    asset,
    pdf_candidates,
    anchor_match,
    *,
    used_candidates=None,
    after_position=None,
):
    """
    Rank dimension-compatible PDF vectors on the page or
    pages identified by the ordered text anchors.

    This is the second vector strategy used when an exact
    vector exists on the correct source page but falls
    outside the strict text-anchor rectangle.

    Already-used PDF vectors are excluded so consecutive
    source visuals cannot silently claim the same rendered
    object.
    """

    if not anchor_match:
        return []

    used_candidates = (
        used_candidates
        or set()
    )

    pages = {
        anchor_match[
            "previous"
        ][
            "page_number"
        ],
        anchor_match[
            "next"
        ][
            "page_number"
        ],
    }

    candidates = []

    for candidate in pdf_candidates:

        if (
            candidate[
                "page_number"
            ]
            not in pages
        ):
            continue

        identity = (
            candidate[
                "page_number"
            ],
            candidate[
                "drawing_number"
            ],
        )

        if identity in used_candidates:
            continue

        if (
            after_position is not None
            and identity <= after_position
        ):
            continue

        candidates.append(
            candidate
        )

    return ranked_vector_matches(
        asset,
        candidates,
    )


# =========================================================
# MATERIALIZE PAGE REGION
# =========================================================

def materialize_page_region(
    pdf_path,
    asset,
    anchor_match,
    *,
    scale=3.0,
    padding=2.0,
):
    """
    Materialize a grouped Word drawing from the rendered
    page region between its ordered text anchors.

    Used only when no trustworthy PDF vector match exists.

    The original Word display dimensions determine the
    crop size. The source anchors determine the page and
    available vertical region.
    """

    if not anchor_match:
        return None

    previous = anchor_match[
        "previous"
    ]

    next_hit = anchor_match[
        "next"
    ]

    # Current page-region strategy requires both anchors
    # on the same rendered PDF page.
    if (
        previous["page_number"]
        != next_hit["page_number"]
    ):
        return None

    (
        expected_width,
        expected_height,
    ) = expected_size_points(
        asset
    )

    if (
        expected_width is None
        or expected_height is None
    ):
        return None

    document = pymupdf.open(
        str(pdf_path)
    )

    try:

        page_number = previous[
            "page_number"
        ]

        page = document[
            page_number - 1
        ]

        previous_rect = previous[
            "rect"
        ]

        next_rect = next_hit[
            "rect"
        ]

        available_top = (
            previous_rect.y1
        )

        available_bottom = (
            next_rect.y0
        )

        available_height = (
            available_bottom
            - available_top
        )

        if available_height <= 0:
            return None

        # Center the expected Word visual vertically inside
        # the source-anchor region.
        #
        # IMAGE 19 demonstrated that Word may insert layout
        # spacing around the visual, so do not simply start
        # at previous_rect.y1.

        y0 = (
            available_top
            + max(
                0.0,
                (
                    available_height
                    - expected_height
                )
                / 2.0,
            )
        )

        y1 = (
            y0
            + expected_height
        )

        # Word's grouped visual is centered horizontally
        # on the rendered page for this fallback strategy.

        x0 = (
            page.rect.width
            - expected_width
        ) / 2.0

        x1 = (
            x0
            + expected_width
        )

        clip = pymupdf.Rect(
            x0 - padding,
            y0 - padding,
            x1 + padding,
            y1 + padding,
        )

        pixmap = page.get_pixmap(
            matrix=pymupdf.Matrix(
                scale,
                scale,
            ),
            clip=clip,
            alpha=False,
        )

        asset_id = str(
            asset.get("id")
            or "grouped_visual"
        )

        safe_id = (
            asset_id
            .strip()
            .lower()
            .replace(" ", "_")
        )

        return {
            "filename": (
                "coursecraft_"
                + safe_id
                + "_word_render.png"
            ),

            "content_type": "image/png",

            "bytes": pixmap.tobytes(
                "png"
            ),

            "pixel_width": (
                pixmap.width
            ),

            "pixel_height": (
                pixmap.height
            ),

            "requires_render": False,

            "render_strategy": (
                "page_region"
            ),

            "render_page_number": (
                page_number
            ),

            "render_drawing_number": None,

            "render_dimension_error": None,

            "render_clip": (
                clip.x0,
                clip.y0,
                clip.x1,
                clip.y1,
            ),
        }

    finally:

        document.close()


# =========================================================
# MATERIALIZE PAGE REGION
# =========================================================

def materialize_page_region(
    pdf_path,
    asset,
    anchor_match,
    *,
    scale=3.0,
    padding=2.0,
):
    """
    Materialize a grouped Word drawing from the rendered
    page region between its ordered text anchors.

    Used only when no trustworthy PDF vector match exists.

    The original Word display dimensions determine the
    crop size. The source anchors determine the page and
    available vertical region.
    """

    if not anchor_match:
        return None

    previous = anchor_match[
        "previous"
    ]

    next_hit = anchor_match[
        "next"
    ]

    # Current page-region strategy requires both anchors
    # on the same rendered PDF page.
    if (
        previous["page_number"]
        != next_hit["page_number"]
    ):
        return None

    (
        expected_width,
        expected_height,
    ) = expected_size_points(
        asset
    )

    if (
        expected_width is None
        or expected_height is None
    ):
        return None

    document = pymupdf.open(
        str(pdf_path)
    )

    try:

        page_number = previous[
            "page_number"
        ]

        page = document[
            page_number - 1
        ]

        previous_rect = previous[
            "rect"
        ]

        next_rect = next_hit[
            "rect"
        ]

        available_top = (
            previous_rect.y1
        )

        available_bottom = (
            next_rect.y0
        )

        available_height = (
            available_bottom
            - available_top
        )

        if available_height <= 0:
            return None

        # Center the expected Word visual vertically inside
        # the source-anchor region.
        #
        # IMAGE 19 demonstrated that Word may insert layout
        # spacing around the visual, so do not simply start
        # at previous_rect.y1.

        y0 = (
            available_top
            + max(
                0.0,
                (
                    available_height
                    - expected_height
                )
                / 2.0,
            )
        )

        y1 = (
            y0
            + expected_height
        )

        # Word's grouped visual is centered horizontally
        # on the rendered page for this fallback strategy.

        x0 = (
            page.rect.width
            - expected_width
        ) / 2.0

        x1 = (
            x0
            + expected_width
        )

        clip = pymupdf.Rect(
            x0 - padding,
            y0 - padding,
            x1 + padding,
            y1 + padding,
        )

        pixmap = page.get_pixmap(
            matrix=pymupdf.Matrix(
                scale,
                scale,
            ),
            clip=clip,
            alpha=False,
        )

        asset_id = str(
            asset.get("id")
            or "grouped_visual"
        )

        safe_id = (
            asset_id
            .strip()
            .lower()
            .replace(" ", "_")
        )

        return {
            "filename": (
                "coursecraft_"
                + safe_id
                + "_word_render.png"
            ),

            "content_type": "image/png",

            "bytes": pixmap.tobytes(
                "png"
            ),

            "pixel_width": (
                pixmap.width
            ),

            "pixel_height": (
                pixmap.height
            ),

            "requires_render": False,

            "render_strategy": (
                "page_region"
            ),

            "render_page_number": (
                page_number
            ),

            "render_drawing_number": None,

            "render_dimension_error": None,

            "render_clip": (
                clip.x0,
                clip.y0,
                clip.x1,
                clip.y1,
            ),
        }

    finally:

        document.close()


# =========================================================
# MATERIALIZE PAGE REGION
# =========================================================

def materialize_page_region(
    pdf_path,
    asset,
    anchor_match,
    *,
    scale=3.0,
    padding=2.0,
):
    """
    Materialize a grouped Word drawing from the rendered
    page region between its ordered text anchors.

    Used only when no trustworthy PDF vector match exists.

    The original Word display dimensions determine the
    crop size. The source anchors determine the page and
    available vertical region.
    """

    if not anchor_match:
        return None

    previous = anchor_match[
        "previous"
    ]

    next_hit = anchor_match[
        "next"
    ]

    # Current page-region strategy requires both anchors
    # on the same rendered PDF page.
    if (
        previous["page_number"]
        != next_hit["page_number"]
    ):
        return None

    (
        expected_width,
        expected_height,
    ) = expected_size_points(
        asset
    )

    if (
        expected_width is None
        or expected_height is None
    ):
        return None

    document = pymupdf.open(
        str(pdf_path)
    )

    try:

        page_number = previous[
            "page_number"
        ]

        page = document[
            page_number - 1
        ]

        previous_rect = previous[
            "rect"
        ]

        next_rect = next_hit[
            "rect"
        ]

        available_top = (
            previous_rect.y1
        )

        available_bottom = (
            next_rect.y0
        )

        available_height = (
            available_bottom
            - available_top
        )

        if available_height <= 0:
            return None

        # Center the expected Word visual vertically inside
        # the source-anchor region.
        #
        # IMAGE 19 demonstrated that Word may insert layout
        # spacing around the visual, so do not simply start
        # at previous_rect.y1.

        y0 = (
            available_top
            + max(
                0.0,
                (
                    available_height
                    - expected_height
                )
                / 2.0,
            )
        )

        y1 = (
            y0
            + expected_height
        )

        # Word's grouped visual is centered horizontally
        # on the rendered page for this fallback strategy.

        x0 = (
            page.rect.width
            - expected_width
        ) / 2.0

        x1 = (
            x0
            + expected_width
        )

        clip = pymupdf.Rect(
            x0 - padding,
            y0 - padding,
            x1 + padding,
            y1 + padding,
        )

        pixmap = page.get_pixmap(
            matrix=pymupdf.Matrix(
                scale,
                scale,
            ),
            clip=clip,
            alpha=False,
        )

        asset_id = str(
            asset.get("id")
            or "grouped_visual"
        )

        safe_id = (
            asset_id
            .strip()
            .lower()
            .replace(" ", "_")
        )

        return {
            "filename": (
                "coursecraft_"
                + safe_id
                + "_word_render.png"
            ),

            "content_type": "image/png",

            "bytes": pixmap.tobytes(
                "png"
            ),

            "pixel_width": (
                pixmap.width
            ),

            "pixel_height": (
                pixmap.height
            ),

            "requires_render": False,

            "render_strategy": (
                "page_region"
            ),

            "render_page_number": (
                page_number
            ),

            "render_drawing_number": None,

            "render_dimension_error": None,

            "render_clip": (
                clip.x0,
                clip.y0,
                clip.x1,
                clip.y1,
            ),
        }

    finally:

        document.close()


# =========================================================
# MATERIALIZE ALL GROUPED DRAWINGS
# =========================================================

def render_grouped_drawings(
    pdf_path,
    assets,
    blocks,
    *,
    dimension_threshold=3.0,
    scale=3.0,
    padding=2.0,
):
    """
    Materialize every unresolved Word grouped drawing.

    Strategy order:

        1. LOCAL_VECTOR
        2. PAGE_VECTOR
        3. PAGE_REGION

    Vector ownership is monotonic and unique.

    Returns:

        {
            "rendered": {
                asset_id: rendered_media,
                ...
            },
            "unresolved": [...],
            "summary": {...},
        }

    This function does not mutate the caller's canonical
    assets. Integration can therefore be regression-tested
    separately.
    """

    grouped = grouped_drawing_assets(
        assets
    )

    assets_by_id = {
        asset["id"]: asset
        for asset in grouped
    }

    contexts = grouped_drawing_contexts(
        blocks
    )

    anchor_results = ordered_anchor_pairs(
        pdf_path,
        contexts,
    )

    pdf_candidates = pdf_vector_candidates(
        pdf_path
    )

    used_candidates = set()
    last_vector_position = None

    rendered = {}
    unresolved = []

    local_count = 0
    page_count = 0
    region_count = 0

    for result in anchor_results:

        asset_id = result[
            "asset_id"
        ]

        asset = assets_by_id.get(
            asset_id
        )

        if asset is None:

            unresolved.append(
                {
                    "asset_id": asset_id,
                    "reason": (
                        "canonical_asset_missing"
                    ),
                }
            )

            continue

        anchor_match = result.get(
            "anchor_match"
        )

        chosen = None
        strategy = None

        # =============================================
        # STRATEGY 1 — LOCAL VECTOR
        # =============================================

        local_candidates = (
            vector_candidates_in_anchor_region(
                pdf_candidates,
                anchor_match,
            )
        )

        local_candidates = [
            candidate
            for candidate in local_candidates
            if (
                candidate["page_number"],
                candidate["drawing_number"],
            )
            not in used_candidates
        ]

        if last_vector_position is not None:

            local_candidates = [
                candidate
                for candidate in local_candidates
                if (
                    candidate["page_number"],
                    candidate["drawing_number"],
                )
                > last_vector_position
            ]

        local_ranked = ranked_vector_matches(
            asset,
            local_candidates,
        )

        if (
            local_ranked
            and local_ranked[0][
                "total_error"
            ]
            <= dimension_threshold
        ):

            chosen = local_ranked[0]
            strategy = "local_vector"

        # =============================================
        # STRATEGY 2 — PAGE VECTOR
        # =============================================

        if chosen is None:

            page_ranked = page_vector_matches(
                asset,
                pdf_candidates,
                anchor_match,
                used_candidates=(
                    used_candidates
                ),
                after_position=(
                    last_vector_position
                ),
            )

            if (
                page_ranked
                and page_ranked[0][
                    "total_error"
                ]
                <= dimension_threshold
            ):

                chosen = page_ranked[0]
                strategy = "page_vector"

        # =============================================
        # MATERIALIZE VECTOR
        # =============================================

        if chosen is not None:

            media = materialize_vector_match(
                pdf_path,
                asset,
                chosen,
                scale=scale,
                padding=padding,
            )

            candidate = chosen[
                "candidate"
            ]

            identity = (
                candidate[
                    "page_number"
                ],
                candidate[
                    "drawing_number"
                ],
            )

            used_candidates.add(
                identity
            )

            last_vector_position = (
                identity
            )

            media[
                "render_strategy"
            ] = strategy

            rendered[
                asset_id
            ] = media

            if strategy == "local_vector":
                local_count += 1
            else:
                page_count += 1

            continue

        # =============================================
        # STRATEGY 3 — PAGE REGION
        # =============================================

        media = materialize_page_region(
            pdf_path,
            asset,
            anchor_match,
            scale=scale,
            padding=padding,
        )

        if media is None:

            unresolved.append(
                {
                    "asset_id": asset_id,
                    "reason": (
                        "page_region_failed"
                    ),
                }
            )

            continue

        rendered[
            asset_id
        ] = media

        region_count += 1

    return {
        "rendered": rendered,

        "unresolved": unresolved,

        "summary": {
            "grouped_drawings": len(
                grouped
            ),

            "rendered": len(
                rendered
            ),

            "unresolved": len(
                unresolved
            ),

            "local_vector": (
                local_count
            ),

            "page_vector": (
                page_count
            ),

            "page_region": (
                region_count
            ),

            "unique_vectors": len(
                used_candidates
            ),
        },
    }


# =========================================================
# MERGE RENDERED MEDIA INTO CANONICAL ASSETS
# =========================================================

def merge_rendered_grouped_drawings(
    assets,
    render_result,
):
    """
    Merge rendered grouped-drawing media into canonical
    asset dictionaries while preserving canonical identity
    and original Word/source metadata.

    Returns a new asset list.

    The caller's original asset dictionaries are not
    mutated.
    """

    rendered = (
        render_result.get(
            "rendered",
            {},
        )
        or {}
    )

    merged_assets = []

    for asset in assets:

        merged = dict(
            asset
        )

        asset_id = merged.get(
            "id"
        )

        media = rendered.get(
            asset_id
        )

        if media is not None:

            # -----------------------------------------
            # REAL RENDERED MEDIA
            # -----------------------------------------

            merged[
                "filename"
            ] = media.get(
                "filename"
            )

            merged[
                "content_type"
            ] = media.get(
                "content_type"
            )

            merged[
                "bytes"
            ] = media.get(
                "bytes"
            )

            merged[
                "pixel_width"
            ] = media.get(
                "pixel_width"
            )

            merged[
                "pixel_height"
            ] = media.get(
                "pixel_height"
            )

            merged[
                "requires_render"
            ] = media.get(
                "requires_render",
                False,
            )

            # -----------------------------------------
            # RENDER PROVENANCE
            # -----------------------------------------

            merged[
                "render_strategy"
            ] = media.get(
                "render_strategy"
            )

            merged[
                "render_page_number"
            ] = media.get(
                "render_page_number"
            )

            merged[
                "render_drawing_number"
            ] = media.get(
                "render_drawing_number"
            )

            merged[
                "render_dimension_error"
            ] = media.get(
                "render_dimension_error"
            )

            if (
                media.get(
                    "render_clip"
                )
                is not None
            ):

                merged[
                    "render_clip"
                ] = media.get(
                    "render_clip"
                )

        merged_assets.append(
            merged
        )

    return merged_assets


# =========================================================
# SYNCHRONIZE RESOLVED MEDIA INTO STRUCTURED BLOCKS
# =========================================================

def merge_resolved_assets_into_blocks(
    blocks,
    assets,
):
    """
    Merge resolved canonical image media into structured
    image blocks by canonical asset ID.

    Returns a new block list.

    Original blocks and assets are not mutated.

    Canonical source/block identity and structural metadata
    remain intact; only resolved media/render fields are
    synchronized.
    """

    assets_by_id = {
        asset.get("id"): asset
        for asset in assets
        if asset.get("id")
    }

    # -----------------------------------------------------
    # RESOLVED GROUPED FALLBACK OWNERSHIP
    # -----------------------------------------------------
    #
    # Word grouped drawings may expose a tiny fallback
    # raster relationship inside paragraph inline content.
    #
    # That fallback relationship is not globally unique:
    # many grouped drawings can reuse the same rId.
    #
    # Ownership becomes deterministic only when combined
    # with the canonical source occurrence:
    #
    #     (source_index, fallback_relationship_id)
    #
    # Once the grouped drawing has been successfully
    # rendered, the fallback inline image is obsolete and
    # must not survive into V3/QTI as a second anonymous
    # image.

    resolved_grouped_fallbacks = {}

    for asset in assets:

        if (
            asset.get("visual_type")
            != "grouped_drawing"
        ):
            continue

        if (
            asset.get("requires_render")
            is not False
        ):
            continue

        if not asset.get("bytes"):
            continue

        if not asset.get("filename"):
            continue

        source_index = asset.get(
            "source_index"
        )

        fallback_relationship_id = (
            asset.get(
                "fallback_relationship_id"
            )
        )

        if (
            source_index is None
            or not fallback_relationship_id
        ):
            continue

        key = (
            source_index,
            fallback_relationship_id,
        )

        # Ambiguous ownership must never be silently
        # resolved.
        if key in resolved_grouped_fallbacks:

            raise ValueError(
                "Multiple resolved grouped drawings own "
                "the same source fallback identity: "
                f"{key}."
            )

        resolved_grouped_fallbacks[
            key
        ] = asset.get("id")

    merged_blocks = []

    for block in blocks:

        merged = dict(
            block
        )

        # -------------------------------------------------
        # REMOVE OBSOLETE GROUPED-DRAWING FALLBACKS
        # -------------------------------------------------

        inline = list(
            merged.get(
                "inline_content",
                [],
            )
            or []
        )

        if inline:

            source_index = merged.get(
                "index"
            )

            cleaned_inline = []

            for part in inline:

                if not isinstance(
                    part,
                    dict,
                ):

                    cleaned_inline.append(
                        part
                    )

                    continue

                if part.get("kind") != "image":

                    cleaned_inline.append(
                        dict(part)
                    )

                    continue

                # Canonical inline images already carrying
                # identity are real content, not fallback
                # placeholders.

                if (
                    part.get("asset_id")
                    or part.get("id")
                    or part.get("filename")
                ):

                    cleaned_inline.append(
                        dict(part)
                    )

                    continue

                relationship_id = part.get(
                    "relationship_id"
                )

                fallback_key = (
                    source_index,
                    relationship_id,
                )

                if (
                    fallback_key
                    in resolved_grouped_fallbacks
                ):

                    # Intentionally omit this obsolete
                    # fallback. The canonical grouped image
                    # occurrence already carries the real
                    # rendered PNG.
                    continue

                cleaned_inline.append(
                    dict(part)
                )

            merged[
                "inline_content"
            ] = cleaned_inline

        if merged.get("type") != "image":

            merged_blocks.append(
                merged
            )

            continue

        asset_id = merged.get(
            "id"
        )

        asset = assets_by_id.get(
            asset_id
        )

        if asset is None:

            merged_blocks.append(
                merged
            )

            continue

        # Only synchronize resolved media.
        #
        # An unresolved canonical asset must not erase or
        # overwrite useful block information.

        if (
            asset.get(
                "requires_render"
            )
            is False
            and asset.get(
                "bytes"
            )
            and asset.get(
                "filename"
            )
        ):

            for key in (
                "filename",
                "content_type",
                "pixel_width",
                "pixel_height",
                "requires_render",
                "render_strategy",
                "render_page_number",
                "render_drawing_number",
                "render_dimension_error",
                "render_clip",
            ):

                if key in asset:

                    merged[
                        key
                    ] = asset.get(
                        key
                    )

        merged_blocks.append(
            merged
        )

    return merged_blocks


# =========================================================
# RENDERED VISUAL INTEGRITY
# =========================================================

def grouped_render_integrity(
    asset,
    rendered_media,
    *,
    maximum_aspect_factor=1.25,
):
    """
    Validate the geometry of a rendered grouped drawing
    against its original Word display geometry.

    Returns diagnostic information rather than only a
    boolean so callers can decide whether to retry,
    review, or reject the rendered media.
    """

    source_width = asset.get(
        "width_inches"
    )

    source_height = asset.get(
        "height_inches"
    )

    pixel_width = rendered_media.get(
        "pixel_width"
    )

    pixel_height = rendered_media.get(
        "pixel_height"
    )

    if not all(
        (
            source_width,
            source_height,
            pixel_width,
            pixel_height,
        )
    ):

        return {
            "valid": False,
            "reason": "missing_geometry",
            "source_ratio": None,
            "rendered_ratio": None,
            "aspect_factor": None,
        }

    source_ratio = (
        float(source_width)
        / float(source_height)
    )

    rendered_ratio = (
        float(pixel_width)
        / float(pixel_height)
    )

    aspect_factor = max(
        source_ratio / rendered_ratio,
        rendered_ratio / source_ratio,
    )

    valid = (
        aspect_factor
        <= maximum_aspect_factor
    )

    return {
        "valid": valid,

        "reason": (
            None
            if valid
            else "aspect_ratio_mismatch"
        ),

        "source_ratio": source_ratio,

        "rendered_ratio": rendered_ratio,

        "aspect_factor": aspect_factor,

        "maximum_aspect_factor": (
            maximum_aspect_factor
        ),
    }


def suspicious_grouped_renders(
    assets,
    render_result,
    *,
    maximum_aspect_factor=1.25,
):
    """
    Return grouped drawings whose rendered geometry does
    not plausibly match their original Word geometry.
    """

    assets_by_id = {
        asset.get("id"): asset
        for asset in grouped_drawing_assets(
            assets
        )
    }

    suspicious = []

    for asset_id, media in (
        render_result.get(
            "rendered",
            {},
        )
        or {}
    ).items():

        asset = assets_by_id.get(
            asset_id
        )

        if asset is None:
            continue

        integrity = grouped_render_integrity(
            asset,
            media,
            maximum_aspect_factor=(
                maximum_aspect_factor
            ),
        )

        if integrity["valid"]:
            continue

        suspicious.append(
            {
                "asset_id": asset_id,
                "integrity": integrity,
                "media": media,
            }
        )

    return suspicious
