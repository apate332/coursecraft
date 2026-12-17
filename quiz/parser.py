import re
from html import escape

from quiz.question_types import (
    MULTIPLE_CHOICE,
    MULTIPLE_ANSWER,
    NUMERIC,
    TRUE_FALSE,
    ESSAY,
    FILL_IN_BLANK,
    FILE_UPLOAD,
    MATCHING,
    ORDERING,
    CATEGORIZATION,
    normalize_question_type,
)

# =========================================================
# QUESTION MARKERS
# =========================================================

QUESTION_RE = re.compile(
    r"^Question\s+(\d+)"
    r"(?:\s*$|\s*\n)",
    re.IGNORECASE,
)

CHOICE_RE = re.compile(
    r"^([A-Z])[\.\)]\s*(.+)$",
    re.IGNORECASE,
)

SECTION_BOUNDARY_RE = re.compile(
    r"^("
    r"Objective\s+\d+\s*:|"
    r"Step\s+\d+\s*:|"
    r"Directions\s*$|"
    r"Long description\s*$|"
    r"Figure\s+\d+\s*$|"
    r"Table\s+\d+(?:\.|\s|$)"
    r")",
    re.IGNORECASE,
)

# =========================================================
# EXPLICIT TYPE LABELS
# =========================================================

TYPE_LABEL_PATTERN = (
    r"("
    r"Multiple Choice|"
    r"Multiple Answer|"
    r"Multiple Answers|"
    r"Numeric|"
    r"Numerical|"
    r"True False|"
    r"True/False|"
    r"True or False|"
    r"Essay|"
    r"Open Response|"
    r"Fill in the Blank|"
    r"Fill-in-the-Blank|"
    r"Fill in Blank|"
    r"Short Answer|"
    r"File Upload|"
    r"File Upload Question|"
    r"Matching|"
    r"Matching Question|"
    r"Ordering|"
    r"Order|"
    r"Categorization|"
    r"Categorisation|"
    r"Category"
    r")"
)


TYPE_POINTS_RE = re.compile(
    r"^"
    + TYPE_LABEL_PATTERN
    + r"\s*[—\-–:]\s*"
    + r"(\d+(?:\.\d+)?)"
    + r"\s*points?\s*$",
    re.IGNORECASE,
)


TYPE_ONLY_RE = re.compile(
    r"^"
    + TYPE_LABEL_PATTERN
    + r"\s*$",
    re.IGNORECASE,
)

POINTS_ONLY_RE = re.compile(
    r"^(\d+(?:\.\d+)?)\s*points?\s*$",
    re.IGNORECASE,
)


# =========================================================
# ANSWER / FEEDBACK MARKERS
# =========================================================

FEEDBACK_RE = re.compile(
    r"^(?:Feedback|Explanation|Rationale)"
    r"(?:[ \t]*:[ \t]*|[ \t]*\n[ \t]*|[ \t]*$)"
    r"(.*)$",
    re.IGNORECASE | re.DOTALL,
)

CORRECT_ANSWER_RE = re.compile(
    r"^(?:Correct Answer|Correct Answers|Answer|Answers)"
    r"\s*:\s*(.+)$",
    re.IGNORECASE,
)

NUMERIC_ANSWER_RE = re.compile(
    r"^(?:Numeric Answer|Numerical Answer)"
    r"\s*:\s*(.+)$",
    re.IGNORECASE,
)

TOLERANCE_RE = re.compile(
    r"^Tolerance\s*:\s*"
    r"([+-]?\d+(?:\.\d+)?)"
    r"(?:\s+(absolute|percent|percentage))?"
    r"\s*$",
    re.IGNORECASE,
)

NUMERIC_TYPE_MARKER_RE = re.compile(
    r"^\[\s*(?:NUMERIC|NUMERICAL)\s+"
    r"(?:ANSWER|RESPONSE)\s*\]$",
    re.IGNORECASE,
)

MARGIN_RE = re.compile(
    r"^[+±/−\-\s]*margin\s*:\s*"
    r"([+-]?\d+(?:\.\d+)?)"
    r"\s*$",
    re.IGNORECASE,
)

TOLERANCE_TYPE_RE = re.compile(
    r"^Type\s*:\s*"
    r"(Absolute|Percent|Percentage)"
    r"\s*$",
    re.IGNORECASE,
)

REQUIREMENT_RE = re.compile(
    r"^Requirement\s*:\s*(.+)$",
    re.IGNORECASE,
)

CORRECT_MARKER_RE = re.compile(
    r"\s*\[(?:CORRECT|\*)\]\s*",
    re.IGNORECASE,
)


# =========================================================
# FILL-IN-THE-BLANK
# =========================================================

BLANK_RE = re.compile(
    r"("
    r"_{3,}|"
    r"\[\s*blank\s*\]|"
    r"\{\s*blank\s*\}|"
    r"□{2,}"
    r")",
    re.IGNORECASE,
)

ACCEPTED_ANSWER_RE = re.compile(
    r"^(?:Accepted Answer|Accepted Answers|"
    r"Possible Answer|Possible Answers)"
    r"\s*:\s*(.+)$",
    re.IGNORECASE,
)


# =========================================================
# TRUE / FALSE
# =========================================================

TRUE_FALSE_TEXT_RE = re.compile(
    r"^(true|false)$",
    re.IGNORECASE,
)


# =========================================================
# QUESTION RELATIONSHIPS
# =========================================================

QUESTION_RANGE_RE = re.compile(
    r"\bQuestions?\s+(\d+)\s*"
    r"(?:-|–|—|through|to)\s*(\d+)\b",
    re.IGNORECASE,
)

QUESTION_LIST_RE = re.compile(
    r"\bQuestions?\s+(\d+)\s+and\s+(\d+)\b",
    re.IGNORECASE,
)

SINGLE_QUESTION_REF_RE = re.compile(
    r"\bQuestion\s+(\d+)\b",
    re.IGNORECASE,
)


# =========================================================
# LANGUAGE HINTS
# =========================================================

MULTIPLE_ANSWER_HINT_RE = re.compile(
    r"\b("
    r"select all|"
    r"choose all|"
    r"select every|"
    r"choose every|"
    r"all that apply|"
    r"which of the following are|"
    r"which statements are"
    r")\b",
    re.IGNORECASE,
)

ESSAY_HINT_RE = re.compile(
    r"\b("
    r"essay\s+answer|"
    r"essay\s+response|"
    r"open\s+response|"
    r"open[-\s]?ended|"
    r"written\s+response|"
    r"explain|"
    r"describe|"
    r"discuss|"
    r"justify|"
    r"summarize|"
    r"analyse|"
    r"analyze|"
    r"evaluate|"
    r"compare and contrast|"
    r"provide your reasoning|"
    r"support your answer|"
    r"write a response|"
    r"write your response|"
    r"in your own words"
    r")\b",
    re.IGNORECASE,
)

EXPLICIT_ESSAY_MARKER_RE = re.compile(
    r"[\[\(\{]\s*"
    r"(?:"
    r"essay\s+answer|"
    r"essay\s+response|"
    r"open\s+response|"
    r"open[-\s]?ended|"
    r"written\s+response"
    r")"
    r"\s*[\]\)\}]",
    re.IGNORECASE,
)

NUMERIC_HINT_RE = re.compile(
    r"\b("
    r"calculate|"
    r"compute|"
    r"how many|"
    r"how much|"
    r"what value|"
    r"what number|"
    r"what percentage|"
    r"what percent"
    r")\b",
    re.IGNORECASE,
)

# =========================================================
# FILE UPLOAD
# =========================================================

FILE_UPLOAD_HINT_RE = re.compile(
    r"\b("
    r"upload|"
    r"submit|"
    r"attach"
    r")\b"
    r"(?:(?![.!?]).){0,120}"
    r"\b("
    r"file|"
    r"document|"
    r"pdf|"
    r"docx|"
    r"word\s+document|"
    r"image|"
    r"photo|"
    r"spreadsheet|"
    r"workbook|"
    r"presentation|"
    r"report|"
    r"assignment|"
    r"attachment"
    r")\b",
    re.IGNORECASE,
)


# =========================================================
# MATCHING
# =========================================================

MATCHING_HINT_RE = re.compile(
    r"\b("
    r"match\s+(?:each|the|these)|"
    r"match\s+the\s+following|"
    r"match\s+each\s+.+?\s+with|"
    r"pair\s+each|"
    r"pair\s+the\s+following|"
    r"connect\s+each"
    r")\b",
    re.IGNORECASE,
)


# =========================================================
# ORDERING
# =========================================================

ORDERING_HINT_RE = re.compile(
    r"\b("
    r"put\s+.+?\s+in\s+(?:the\s+)?correct\s+order|"
    r"place\s+.+?\s+in\s+(?:the\s+)?correct\s+order|"
    r"arrange\s+.+?\s+in\s+(?:the\s+)?correct\s+order|"
    r"order\s+the\s+following|"
    r"rank\s+the\s+following|"
    r"sequence\s+the\s+following|"
    r"arrange\s+the\s+following"
    r")\b",
    re.IGNORECASE,
)


# =========================================================
# CATEGORIZATION
# =========================================================

CATEGORIZATION_HINT_RE = re.compile(
    r"\b("
    r"categorize\s+the\s+following|"
    r"categorise\s+the\s+following|"
    r"classify\s+the\s+following|"
    r"sort\s+.+?\s+into\s+(?:the\s+)?"
    r"(?:correct\s+)?categor(?:y|ies)|"
    r"place\s+.+?\s+into\s+(?:the\s+)?"
    r"(?:correct\s+)?categor(?:y|ies)|"
    r"group\s+.+?\s+by\s+category"
    r")\b",
    re.IGNORECASE,
)

# =========================================================
# MATCHING
# =========================================================

MATCH_PAIR_RE = re.compile(
    r"^(?:Match|Pair)\s*:\s*"
    r"(.+?)\s*(?:=>|->|=)\s*(.+?)\s*$",
    re.IGNORECASE,
)


# =========================================================
# ORDERING
# =========================================================

ORDER_ITEM_RE = re.compile(
    r"^(?:Order|Position)\s*"
    r"(\d+)\s*:\s*(.+?)\s*$",
    re.IGNORECASE,
)


# =========================================================
# CATEGORIZATION
# =========================================================

CATEGORY_RE = re.compile(
    r"^Category\s*:\s*(.+?)\s*$",
    re.IGNORECASE,
)

CATEGORY_ITEM_RE = re.compile(
    r"^(?:Categorize|Classify)\s*:\s*"
    r"(.+?)\s*(?:=>|->)\s*(.+?)\s*$",
    re.IGNORECASE,
)

# =========================================================
# TYPE NORMALIZATION
# =========================================================

def _normalize_type(
    value,
):
    """
    Backward-compatible parser wrapper around the
    canonical CourseCraft question-type contract.
    """

    canonical = (
        normalize_question_type(
            value
        )
    )

    return (
        canonical
        if canonical is not None
        else "other"
    )

# =========================================================
# HTML TABLE
# =========================================================

def _table_to_html(rows):
    if not rows:
        return ""

    parts = [
        '<table border="1" '
        'cellpadding="6" '
        'cellspacing="0">'
    ]

    parts.append(
        "<thead><tr>"
    )

    for cell in rows[0]:
        parts.append(
            f"<th>{escape(str(cell))}</th>"
        )

    parts.append(
        "</tr></thead>"
    )

    if len(rows) > 1:

        parts.append(
            "<tbody>"
        )

        for row in rows[1:]:

            parts.append(
                "<tr>"
            )

            for cell in row:

                parts.append(
                    f"<td>{escape(str(cell))}</td>"
                )

            parts.append(
                "</tr>"
            )

        parts.append(
            "</tbody>"
        )

    parts.append(
        "</table>"
    )

    return "".join(
        parts
    )


# =========================================================
# CONTENT BLOCK NORMALIZATION
# =========================================================

def _content_block(block):
    block_type = block.get(
        "type"
    )

    if block_type in {
        "paragraph",
        "heading",
    }:

        return {
            "type": block_type,

            # Preserve the original extracted block identity
            # through parser normalization. This allows
            # CourseCraft to distinguish repeated source
            # content that has identical visible text/URLs.
            "source_index": block.get(
                "index"
            ),

            "text": block.get(
                "text",
                "",
            ),

            "level": block.get(
                "level"
            ),

            # Preserve the original Word paragraph style.
            # This is structural source metadata used for
            # DSL heading, feedback, and accessibility
            # validation.
            "style": block.get(
                "style",
                "",
            ),

            # Preserve Word run-level formatting so later
            # stages can render source formatting faithfully
            # instead of reconstructing it from plain text.
            "runs": list(
                block.get(
                    "runs",
                    [],
                )
                or []
            ),

            # Preserve source hyperlinks independently
            # from their provider or destination type.
            "hyperlinks": list(
                block.get(
                    "hyperlinks",
                    [],
                )
                or []
            ),

            "inline_content": list(
                block.get(
                    "inline_content",
                    [],
                )
                or []
            ),
        }

    if block_type == "image":

        return {
            "type": "image",

            # Preserve the original extracted-document
            # occurrence so downstream ownership can map
            # this rich block back to its exact DOCX
            # position.
            "source_index": block.get(
                "index"
            ),

            "id": block.get(
                "id"
            ),

            # ---------------------------------------------
            # WORD VISUAL REPRESENTATION
            # ---------------------------------------------

            "visual_type": block.get(
                "visual_type",
                "picture",
            ),

            "requires_render": block.get(
                "requires_render",
                False,
            ),

            "drawing_xml": block.get(
                "drawing_xml"
            ),

            # ---------------------------------------------
            # WORD FALLBACK REPRESENTATION
            # ---------------------------------------------

            "has_placeholder_fallback": (
                block.get(
                    "has_placeholder_fallback",
                    False,
                )
            ),

            "fallback_relationship_id": block.get(
                "fallback_relationship_id"
            ),

            "fallback_filename": block.get(
                "fallback_filename"
            ),

            "fallback_content_type": block.get(
                "fallback_content_type"
            ),

            "fallback_pixel_width": block.get(
                "fallback_pixel_width"
            ),

            "fallback_pixel_height": block.get(
                "fallback_pixel_height"
            ),

            "filename": block.get(
                "filename"
            ),

            "content_type": block.get(
                "content_type"
            ),

            "title": block.get(
                "title"
            ),

            "alt_text": block.get(
                "alt_text"
            ),

            # ---------------------------------------------
            # WORD PRESENTATION
            # ---------------------------------------------

            "width_emu": block.get(
                "width_emu"
            ),

            "height_emu": block.get(
                "height_emu"
            ),

            "width_inches": block.get(
                "width_inches"
            ),

            "height_inches": block.get(
                "height_inches"
            ),

            # ---------------------------------------------
            # INTRINSIC IMAGE / SOURCE INTEGRITY
            # ---------------------------------------------

            "pixel_width": block.get(
                "pixel_width"
            ),

            "pixel_height": block.get(
                "pixel_height"
            ),

            "suspicious_placeholder": (
                block.get(
                    "suspicious_placeholder",
                    False,
                )
            ),

            "alignment": block.get(
                "alignment",
                "left",
            ),
        }

    if block_type == "table":

        rows = block.get(
            "rows",
            [],
        )

        return {
            "type": "table",

            "source_index": block.get(
                "index"
            ),

            "id": block.get(
                "id"
            ),
            "rows": rows,
            "html": _table_to_html(
                rows
            ),
        }

    if block_type == "math":

        return {
            "type": "math",

            "source_index": block.get(
                "index"
            ),

            "id": block.get(
                "id"
            ),
            "latex": block.get(
                "latex",
                "",
            ),
            "marker": (
                "{{"
                + str(
                    block.get(
                        "id",
                        "",
                    )
                )
                + "}}"
            ),
        }

    return {
        "type": (
            block_type
            or "unknown"
        ),
        "text": block.get(
            "text",
            "",
        ),
    }


def _inline_asset_ids(
    content_block,
):
    """
    Return image asset IDs already represented inline
    inside one structured content block.

    Word paragraphs/headings may contain inline pictures
    while the extractor also exposes those same picture
    occurrences as standalone image blocks.

    The parser preserves the inline representation as the
    authoritative ownership relationship. Callers can use
    these IDs to avoid adding the identical asset again as
    standalone rich content.
    """

    if not isinstance(
        content_block,
        dict,
    ):
        return set()

    inline_content = (
        content_block.get(
            "inline_content",
            [],
        )
        or []
    )

    asset_ids = set()

    for part in inline_content:

        if not isinstance(
            part,
            dict,
        ):
            continue

        if (
            part.get("kind")
            != "image"
        ):
            continue

        asset_id = part.get(
            "asset_id"
        )

        if asset_id:
            asset_ids.add(
                asset_id
            )

    return asset_ids


def _feedback_inline_asset_ids(
    question,
):
    """
    Return image asset IDs already owned inline by the
    question's ordered feedback parts.
    """

    asset_ids = set()

    if not isinstance(
        question,
        dict,
    ):
        return asset_ids

    for part in (
        question.get(
            "feedback_parts",
            [],
        )
        or []
    ):

        asset_ids.update(
            _inline_asset_ids(
                part
            )
        )

    return asset_ids


def _deduplicate_inline_feedback_images(
    question,
):
    """
    Remove standalone feedback image parts when the exact
    same asset is already represented inline anywhere in
    the completed feedback region.

    Deduplication runs after collection so ownership works
    regardless of whether Word exposes the standalone image
    before or after its owning paragraph/heading.

    Only exact asset identity is used. Image size, alt text,
    wording, and curriculum-specific content are ignored.
    """

    if not isinstance(
        question,
        dict,
    ):
        return question

    parts = list(
        question.get(
            "feedback_parts",
            [],
        )
        or []
    )

    inline_asset_ids = set()

    for part in parts:

        inline_asset_ids.update(
            _inline_asset_ids(
                part
            )
        )

    if not inline_asset_ids:
        return question

    filtered = []

    for part in parts:

        is_duplicate_image = bool(
            isinstance(
                part,
                dict,
            )
            and part.get(
                "type"
            )
            == "image"
            and part.get(
                "id"
            )
            in inline_asset_ids
        )

        if is_duplicate_image:
            continue

        filtered.append(
            part
        )

    question[
        "feedback_parts"
    ] = filtered

    return question


def _feedback_remainder_block(
    block,
    feedback_text,
):
    """
    Return a derived source block containing only authored
    content after a leading Feedback/Explanation/Rationale
    marker while preserving inline rich content.

    Example source:

        Feedback
        Answer: 363,000 [inline unit image]

    becomes:

        Answer: 363,000 [inline unit image]

    The original extracted block is never mutated.
    """

    if not isinstance(
        block,
        dict,
    ):
        return None

    feedback_text = str(
        feedback_text
        or ""
    ).strip()

    if not feedback_text:
        return None

    derived = dict(
        block
    )

    derived[
        "text"
    ] = feedback_text

    inline_content = []

    for part in (
        block.get(
            "inline_content",
            [],
        )
        or []
    ):

        if not isinstance(
            part,
            dict,
        ):
            inline_content.append(
                part
            )
            continue

        copied = dict(
            part
        )

        if (
            copied.get(
                "kind"
            )
            == "text"
        ):

            inline_text = str(
                copied.get(
                    "text",
                    "",
                )
                or ""
            )

            inline_text = re.sub(
                r"^(?:Feedback|Explanation|Rationale)"
                r"\s*",
                "",
                inline_text,
                count=1,
                flags=re.IGNORECASE,
            )

            copied[
                "text"
            ] = inline_text

        inline_content.append(
            copied
        )

    derived[
        "inline_content"
    ] = inline_content

    return derived


# =========================================================
# QUESTION REFERENCES
# =========================================================

def _question_numbers(text):
    text = str(
        text
        or ""
    )

    match = (
        QUESTION_RANGE_RE.search(
            text
        )
    )

    if match:

        start = int(
            match.group(1)
        )

        end = int(
            match.group(2)
        )

        if end >= start:

            return list(
                range(
                    start,
                    end + 1,
                )
            )

    match = (
        QUESTION_LIST_RE.search(
            text
        )
    )

    if match:

        return [
            int(
                match.group(1)
            ),
            int(
                match.group(2)
            ),
        ]

    match = (
        SINGLE_QUESTION_REF_RE.search(
            text
        )
    )

    if match:

        return [
            int(
                match.group(1)
            )
        ]

    return []

def _is_choice_description(
    text,
    choice,
):
    """
    Detect descriptive text explicitly associated with
    the active answer choice.

    Example:

        choice: Figure A
        text:   Figure A long description
    """

    text = str(
        text
        or ""
    ).strip()

    choice_text = str(
        choice.get(
            "text",
            "",
        )
        or ""
    ).strip()

    if (
        not text
        or not choice_text
    ):
        return False

    return text.lower().startswith(
        choice_text.lower()
        + " "
    )

def _is_equation_punctuation_companion(
    block,
    next_block,
):
    """
    Return True when Word extracted punctuation from the
    same paragraph as an adjacent OMML equation.

    Word may represent:

        <equation>,

    as two extracted blocks sharing one source index:

        heading/paragraph: ","
        math:              <equation>

    The punctuation must not become a standalone Canvas
    paragraph or heading.
    """

    if next_block is None:
        return False

    text = str(
        block.get("text")
        or ""
    ).strip()

    if text not in {
        ",",
        ".",
        ";",
        ":",
    }:
        return False

    if (
        next_block.get("type")
        != "math"
    ):
        return False

    source_index = block.get(
        "index"
    )

    next_source_index = (
        next_block.get(
            "index"
        )
    )

    return (
        source_index is not None
        and source_index
        == next_source_index
    )


def _previous_meaningful_block(
    blocks,
    index,
):
    """
    Return the previous meaningful source block before
    ``index``.

    This is the backward-looking companion to
    ``_next_meaningful_block``.

    Punctuation-only equation companions are skipped so
    structural ownership decisions are based on meaningful
    source content rather than Word/OMML artifacts.
    """

    previous_index = index - 1

    while previous_index >= 0:

        candidate = blocks[
            previous_index
        ]

        following = (
            blocks[previous_index + 1]
            if previous_index + 1 < len(blocks)
            else None
        )

        if _is_equation_punctuation_companion(
            candidate,
            following,
        ):
            previous_index -= 1
            continue

        return candidate

    return None


def _starts_standalone_structural_group(
    block,
    next_block,
):
    """
    Return True when the current source block begins a new
    standalone rich-content group rather than continuing the
    semantic region that precedes it.

    Initial supported structures:

        Figure N
        <image>

        Table N
        <table>

    This is intentionally structural. It does not classify
    arbitrary images/tables as boundaries, because rich media
    may legitimately occur inside question prompts, choices,
    and feedback.
    """

    if not isinstance(
        block,
        dict,
    ):
        return False

    if not isinstance(
        next_block,
        dict,
    ):
        return False

    text = str(
        block.get(
            "text",
            "",
        )
        or ""
    ).strip()

    next_type = str(
        next_block.get(
            "type",
            "",
        )
        or ""
    ).strip().lower()

    # -----------------------------------------------------
    # STANDALONE FIGURE GROUP
    # -----------------------------------------------------

    if (
        re.match(
            r"^Figure\s+\d+\s*$",
            text,
            re.IGNORECASE,
        )
        and next_type == "image"
    ):
        return True

    # -----------------------------------------------------
    # STANDALONE TABLE GROUP
    # -----------------------------------------------------

    if (
        re.match(
            r"^Table\s+\d+(?:\.|\s|$)",
            text,
            re.IGNORECASE,
        )
        and next_type == "table"
    ):
        return True

    return False


def _next_meaningful_block(
    blocks,
    index,
):
    """
    Return the next source block after ``index`` while
    ignoring punctuation-only companions that Word stores
    beside an OMML equation.

    Example:

        paragraph: "which simplifies to become"
        heading:   "."
        math:      <equation>

    should treat the math block as the next meaningful
    structural block.
    """

    next_index = index + 1

    while next_index < len(blocks):

        candidate = blocks[
            next_index
        ]

        following = (
            blocks[next_index + 1]
            if next_index + 1 < len(blocks)
            else None
        )

        if _is_equation_punctuation_companion(
            candidate,
            following,
        ):
            next_index += 1
            continue

        return candidate

    return None


def _parse_numeric_answer_value(
    raw,
):
    """
    Parse a source-authored numeric answer conservatively.

    Supported examples:

        363000
        363,000
        -12.5
        +4.2
        1.25e-3
        7,260,000 J
        2.42 J/g
        20 °C

    Thousands separators and a simple trailing unit are
    permitted.

    Returns None when the source cannot be interpreted as
    one unambiguous numeric value.
    """

    if raw is None:
        return None

    value = str(
        raw
    ).strip()

    if not value:
        return None

    value = (
        value
        .replace("−", "-")
        .replace("–", "-")
    )

    match = re.fullmatch(
        r"""
        \s*
        (
            [+-]?
            (?:
                \d{1,3}
                (?:,\d{3})+
                |
                \d+
            )
            (?:\.\d+)?
            (?:[eE][+-]?\d+)?
        )
        (?:
            \s+
            (?:
                %
                |
                °[A-Za-z]+
                |
                [A-Za-zµμ]+
                (?:
                    [/\-·*^]
                    [A-Za-z0-9°µμ]+
                )*
            )
        )?
        \s*
        """,
        value,
        re.VERBOSE,
    )

    if not match:
        return None

    numeric_text = (
        match.group(1)
        .replace(",", "")
    )

    try:

        number = float(
            numeric_text
        )

    except ValueError:
        return None

    return (
        int(number)
        if number.is_integer()
        else number
    )


# =========================================================
# QUESTION MODEL
# =========================================================

def _new_question(number):
    return {
        "number": number,

        "type": None,
        "type_source": None,

        "prompt_parts": [],
        "points": None,

        "choices": [],

        # Tracks the choice currently receiving adjacent
        # rich content such as images, descriptions, tables,
        # or math.
        "_active_choice_index": None,

        "feedback": None,
        "feedback_parts": [],

        "_collecting_feedback": False,

        # True only when this source document continues
        # feedback content using Heading 5 after the initial
        # Feedback marker. This supports legacy/current DSL
        # documents without requiring future documents to
        # format all feedback body text as headings.
        "_feedback_uses_heading_style": False,

        "numeric_answer": None,
        "numeric_tolerance": None,
        "numeric_tolerance_type": None,

        "_numeric_metadata": False,

        "accepted_answers": [],

        "zero_point": False,

        "requires_review": False,
        "review_reason": None,

        "math": [],
        "assets": [],
        "tables": [],

                # Structured interaction data.

        "matching_pairs": [],

        "ordering_items": [],

        "categories": [],

        "categorization_items": [],

        # File-upload constraints may later contain:
        #
        # accepted_extensions
        # max_files
        # max_file_size
        #
        "file_upload": {},

        # Recognition metadata.

        "confidence": None,

        "parent_stimulus": None,

        "_correct_answer_raw": None,
    }


def _append_review_reason(
    question,
    reason,
):
    question[
        "requires_review"
    ] = True

    existing = question.get(
        "review_reason"
    )

    if existing:

        question[
            "review_reason"
        ] = (
            existing
            + "; "
            + reason
        )

    else:

        question[
            "review_reason"
        ] = reason


# =========================================================
# ANSWER HELPERS
# =========================================================

def _split_answers(value):
    value = str(
        value
        or ""
    ).strip()

    if not value:
        return []

    pieces = re.split(
        r"\s*(?:,|;|\band\b)\s*",
        value,
        flags=re.IGNORECASE,
    )

    return [
        piece.strip()
        for piece in pieces
        if piece.strip()
    ]


def _normalize_answer_token(value):
    """
    Normalize answer text for comparison without changing
    its instructional meaning.

    Ignore presentation-only wrappers and terminal
    punctuation so equivalent source forms match:

        Answer: example
        example.
        (A)
        A.
    """

    value = str(
        value
        or ""
    ).strip()

    # Remove optional surrounding answer-token wrappers.
    value = re.sub(
        r"^[\(\[]",
        "",
        value,
    )

    value = re.sub(
        r"[\)\]]$",
        "",
        value,
    )

    # Terminal punctuation is not semantically meaningful
    # when matching a feedback answer to an existing
    # selected-response choice.
    value = re.sub(
        r"[\.:]+$",
        "",
        value,
    )

    return value.strip()


def _apply_correct_answer(
    question,
):
    """
    Reconcile:

        Correct Answer: B

        Correct Answers: A, C

        Answer: True

    against parsed choices.
    """

    raw = question.get(
        "_correct_answer_raw"
    )

    if not raw:
        return

    answers = _split_answers(
        raw
    )

    if not answers:
        return

    choices = (
        question.get(
            "choices"
        )
        or []
    )

    if not choices:
        return

    matched = 0

    for answer in answers:

        normalized = (
            _normalize_answer_token(
                answer
            )
        )

        # Letter answer.
        if (
            len(normalized) == 1
            and normalized.isalpha()
        ):

            index = (
                ord(
                    normalized.upper()
                )
                - ord("A")
            )

            if (
                0 <= index
                < len(choices)
            ):

                choices[
                    index
                ][
                    "correct"
                ] = True

                matched += 1

                continue

        # Text answer.
        for choice in choices:

            choice_text = (
                _normalize_answer_token(
                    choice.get(
                        "text",
                        "",
                    )
                )
            )

            if (
                choice_text.casefold()
                == normalized.casefold()
            ):

                choice[
                    "correct"
                ] = True

                matched += 1

                break

    if (
        matched == 0
        and not any(
            choice.get(
                "correct",
                False,
            )
            for choice in choices
        )
    ):

        _append_review_reason(
            question,
            (
                "A correct-answer marker was "
                "found but could not be matched "
                "to an answer choice."
            ),
        )


# =========================================================
# TYPE INFERENCE
# =========================================================

def _looks_true_false(
    choices,
):
    if len(choices) != 2:
        return False

    values = {
        str(
            choice.get(
                "text",
                "",
            )
        ).strip().lower()
        for choice in choices
    }

    return values == {
        "true",
        "false",
    }


def _infer_question_type(
    question,
):
    """
    Infer the canonical CourseCraft interaction type.

    Recognition priority:

        explicit type
        ↓
        specialized structural evidence
        ↓
        selected-response structure
        ↓
        open response
        ↓
        unresolved

    CourseCraft should preserve uncertain questions for
    review rather than inventing an interaction.
    """

    existing = (
        normalize_question_type(
            question.get(
                "type"
            )
        )
    )

    if existing is not None:

        question[
            "confidence"
        ] = "high"

        return existing

    prompt = str(
        question.get(
            "prompt",
            "",
        )
        or ""
    ).strip()

    choices = (
        question.get(
            "choices"
        )
        or []
    )

    correct_count = sum(
        bool(
            choice.get(
                "correct"
            )
        )
        for choice in choices
    )

    # =====================================================
    # FILE UPLOAD
    # =====================================================

    if (
        prompt
        and FILE_UPLOAD_HINT_RE.search(
            prompt
        )
    ):

        question[
            "type_source"
        ] = "file_upload_language"

        question[
            "confidence"
        ] = "high"

        return FILE_UPLOAD

    # =====================================================
    # MATCHING
    # =====================================================

    if (
        question.get(
            "matching_pairs"
        )
    ):

        question[
            "type_source"
        ] = "matching_structure"

        question[
            "confidence"
        ] = "high"

        return MATCHING

    if (
        prompt
        and MATCHING_HINT_RE.search(
            prompt
        )
    ):

        question[
            "type_source"
        ] = "matching_language"

        question[
            "confidence"
        ] = "medium"

        _append_review_reason(
            question,
            (
                "Matching interaction was inferred "
                "from the question instructions. "
                "Verify the matching pairs."
            ),
        )

        return MATCHING

    # =====================================================
    # ORDERING
    # =====================================================

    if (
        question.get(
            "ordering_items"
        )
    ):

        question[
            "type_source"
        ] = "ordering_structure"

        question[
            "confidence"
        ] = "high"

        return ORDERING

    if (
        prompt
        and ORDERING_HINT_RE.search(
            prompt
        )
    ):

        question[
            "type_source"
        ] = "ordering_language"

        question[
            "confidence"
        ] = "medium"

        _append_review_reason(
            question,
            (
                "Ordering interaction was inferred "
                "from the question instructions. "
                "Verify the intended order."
            ),
        )

        return ORDERING

    # =====================================================
    # CATEGORIZATION
    # =====================================================

    if (
        question.get(
            "categorization_items"
        )
        or question.get(
            "categories"
        )
    ):

        question[
            "type_source"
        ] = "categorization_structure"

        question[
            "confidence"
        ] = "high"

        return CATEGORIZATION

    if (
        prompt
        and CATEGORIZATION_HINT_RE.search(
            prompt
        )
    ):

        question[
            "type_source"
        ] = "categorization_language"

        question[
            "confidence"
        ] = "medium"

        _append_review_reason(
            question,
            (
                "Categorization interaction was "
                "inferred from the question "
                "instructions. Verify categories "
                "and item assignments."
            ),
        )

        return CATEGORIZATION

    # =====================================================
    # NUMERIC
    # =====================================================

    if (
        question.get(
            "numeric_answer"
        )
        is not None
    ):

        question[
            "type_source"
        ] = "numeric_answer"

        question[
            "confidence"
        ] = "high"

        return NUMERIC

    numeric_prompt_patterns = [
        r"\benter\s+your\s+answer\s+to\s+the\s+nearest\b",
        r"\breport\s+(?:your\s+)?answer\s+to\b",
        r"\bround\s+(?:your\s+)?answer\s+to\b",
        r"\bnearest\s+\d+(?:\.\d+)?\b",
        r"\bdecimal\s+places?\b",
    ]

    if (
        prompt
        and not choices
        and any(
            re.search(
                pattern,
                prompt,
                re.IGNORECASE,
            )
            for pattern
            in numeric_prompt_patterns
        )
    ):

        question[
            "type_source"
        ] = "numeric_prompt"

        question[
            "confidence"
        ] = "high"

        if (
            question.get(
                "numeric_answer"
            )
            is None
        ):

            _append_review_reason(
                question,
                (
                    "Numeric response was inferred "
                    "from the question instructions, "
                    "but no correct numeric answer "
                    "was found in the source."
                ),
            )

        return NUMERIC

    # =====================================================
    # TRUE / FALSE
    # =====================================================

    if _looks_true_false(
        choices
    ):

        question[
            "type_source"
        ] = "true_false_choices"

        question[
            "confidence"
        ] = "high"

        return TRUE_FALSE

    # =====================================================
    # FILL IN THE BLANK
    # =====================================================

    if (
        BLANK_RE.search(
            prompt
        )
        or question.get(
            "accepted_answers"
        )
    ):

        question[
            "type_source"
        ] = "blank_structure"

        question[
            "confidence"
        ] = (
            "high"
            if question.get(
                "accepted_answers"
            )
            else "medium"
        )

        return FILL_IN_BLANK

    # =====================================================
    # EXPLICIT ESSAY / OPEN RESPONSE MARKER
    # =====================================================
    #
    # Explicit source declarations such as:
    #
    #     [ESSAY ANSWER]
    #     [OPEN RESPONSE]
    #
    # are stronger evidence than nearby Word-list
    # formatting. This prevents instructional/help lists
    # from being misclassified as answer choices.
    # =====================================================

    if (
        prompt
        and EXPLICIT_ESSAY_MARKER_RE.search(
            prompt
        )
    ):

        question[
            "type_source"
        ] = "explicit_essay_marker"

        question[
            "confidence"
        ] = "high"

        return ESSAY

    # =====================================================
    # SELECTED RESPONSE
    # =====================================================

    if choices:

        if correct_count > 1:

            question[
                "type_source"
            ] = "multiple_correct_choices"

            question[
                "confidence"
            ] = "high"

            return MULTIPLE_ANSWER

        if (
            MULTIPLE_ANSWER_HINT_RE.search(
                prompt
            )
        ):

            question[
                "type_source"
            ] = "prompt_language"

            question[
                "confidence"
            ] = "high"

            return MULTIPLE_ANSWER

        if correct_count == 1:

            question[
                "type_source"
            ] = "single_correct_choice"

            question[
                "confidence"
            ] = "high"

            return MULTIPLE_CHOICE

        question[
            "type_source"
        ] = "choice_structure"

        question[
            "confidence"
        ] = "medium"

        _append_review_reason(
            question,
            (
                "Answer choices were detected, "
                "but CourseCraft could not determine "
                "which choice is correct."
            ),
        )

        return MULTIPLE_CHOICE

    # =====================================================
    # ESSAY / OPEN RESPONSE
    # =====================================================

    if (
        prompt
        and ESSAY_HINT_RE.search(
            prompt
        )
    ):

        question[
            "type_source"
        ] = "essay_language"

        question[
            "confidence"
        ] = "high"

        return ESSAY

    if (
        prompt
        and len(
            prompt.split()
        )
        >= 5
    ):

        question[
            "type_source"
        ] = "open_response_structure"

        question[
            "confidence"
        ] = "low"

        _append_review_reason(
            question,
            (
                "CourseCraft inferred Essay because "
                "the question contains a written "
                "prompt but no stronger interaction "
                "structure was identified."
            ),
        )

        return ESSAY

    return None

    # -----------------------------------------------------
    # NUMERIC
    # -----------------------------------------------------

    if (
        question.get(
            "numeric_answer"
        )
        is not None
    ):

        question[
            "type_source"
        ] = "numeric_answer"

        return "numeric"

    # -----------------------------------------------------
    # NUMERIC PROMPT STRUCTURE
    # -----------------------------------------------------
    #
    # Real curriculum documents often identify numeric
    # interactions through instructions rather than an
    # explicit "Numeric Answer:" metadata line.
    #
    # Examples:
    #
    #   Enter your answer to the nearest 0.01 dollars.
    #   Enter your answer to the nearest 0.001 dollars.
    #   Enter your answer to two decimal places.
    #
    # These are strong indicators of a numeric response.
    # -----------------------------------------------------

    numeric_prompt_patterns = [
        r"\benter\s+your\s+answer\s+to\s+the\s+nearest\b",
        r"\breport\s+(?:your\s+)?answer\s+to\b",
        r"\bround\s+(?:your\s+)?answer\s+to\b",
        r"\bnearest\s+\d+(?:\.\d+)?\b",
        r"\bdecimal\s+places?\b",
    ]

    if (
        prompt
        and not choices
        and any(
            re.search(
                pattern,
                prompt,
                re.IGNORECASE,
            )
            for pattern
            in numeric_prompt_patterns
        )
    ):

        question[
            "type_source"
        ] = "numeric_prompt"

        # The interaction type is known, but this source
        # document may not contain the correct numeric
        # answer required for automatic scoring.

        if (
            question.get(
                "numeric_answer"
            )
            is None
        ):

            _append_review_reason(
                question,
                (
                    "Numeric response was inferred "
                    "from the question instructions, "
                    "but no correct numeric answer "
                    "was found in the source."
                ),
            )

        return "numeric"

    # -----------------------------------------------------
    # TRUE / FALSE
    # -----------------------------------------------------

    if _looks_true_false(
        choices
    ):

        question[
            "type_source"
        ] = "true_false_choices"

        return "true_false"

    # -----------------------------------------------------
    # FILL IN THE BLANK
    # -----------------------------------------------------

    if (
        BLANK_RE.search(
            prompt
        )
        or question.get(
            "accepted_answers"
        )
    ):

        question[
            "type_source"
        ] = "blank_structure"

        return "fill_in_blank"

    # -----------------------------------------------------
    # MULTIPLE ANSWER
    # -----------------------------------------------------

    if choices:

        if correct_count > 1:

            question[
                "type_source"
            ] = "multiple_correct_choices"

            return "multiple_answer"

        if (
            MULTIPLE_ANSWER_HINT_RE.search(
                prompt
            )
        ):

            question[
                "type_source"
            ] = "prompt_language"

            return "multiple_answer"

    # -------------------------------------------------
    # MULTIPLE CHOICE
    # -------------------------------------------------

        if correct_count == 1:

            question[
                "type_source"
            ] = "single_correct_choice"

            return "multiple_choice"

        # Choices strongly indicate a selected-response
        # question even if the answer key was not detected.
        question[
            "type_source"
        ] = "choice_structure"

        _append_review_reason(
            question,
            (
                "Answer choices were detected, "
                "but CourseCraft could not "
                "determine which choice is correct."
            ),
        )

        return "multiple_choice"

    # -----------------------------------------------------
    # ESSAY
    # -----------------------------------------------------

    if (
        prompt
        and ESSAY_HINT_RE.search(
            prompt
        )
    ):

        question[
            "type_source"
        ] = "essay_language"

        return "essay"

    # A real Question N section containing substantial
    # text but no selected-response/numeric structure is
    # most likely an open-response question.
    if (
        prompt
        and len(
            prompt.split()
        ) >= 5
    ):

        question[
            "type_source"
        ] = "open_response_structure"

        _append_review_reason(
            question,
            (
                "CourseCraft inferred Essay "
                "because the question contains "
                "a written prompt but no answer "
                "choice or numeric interaction."
            ),
        )

        return "essay"

    return None


# =========================================================
# FINALIZE QUESTION
# =========================================================

def _finalize_question(
    question,
):
    if question is None:
        return None

    prompt_parts = []

    for part in question.pop(
        "prompt_parts",
        [],
    ):

        if isinstance(
            part,
            str,
        ):

            if part.strip():

                prompt_parts.append(
                    part.strip()
                )

            continue

        part_type = part.get(
            "type"
        )

        if part_type == "math":

            question[
                "math"
            ].append(
                {
                    "id": part.get(
                        "id"
                    ),
                    "latex": part.get(
                        "latex",
                        "",
                    ),
                    "location": "prompt",
                }
            )

            marker = part.get(
                "marker",
                "",
            )

            if marker:

                prompt_parts.append(
                    marker
                )

        elif part_type == "image":

            question[
                "assets"
            ].append(
                {
                    "id": part.get(
                        "id"
                    ),
                    "type": "image",
                    "filename": part.get(
                        "filename"
                    ),
                    "alt_text": part.get(
                        "alt_text"
                    ),
                    "title": part.get(
                        "title"
                    ),
                    "location": "prompt",
                }
            )

        elif part_type == "table":

            table = {
                "id": part.get(
                    "id"
                ),
                "rows": part.get(
                    "rows",
                    [],
                ),
                "html": part.get(
                    "html",
                    "",
                ),
                "location": "prompt",
            }

            question[
                "tables"
            ].append(
                table
            )

            if table[
                "html"
            ]:

                prompt_parts.append(
                    table[
                        "html"
                    ]
                )

    question[
        "prompt"
    ] = (
        "\n\n".join(
            value
            for value in prompt_parts
            if value
        ).strip()
    )

    # Apply source answer key before inferring type.
    _apply_correct_answer(
        question
    )

    inferred_type = (
        _infer_question_type(
            question
        )
    )

    if inferred_type:

        question[
            "type"
        ] = inferred_type

    else:

        # -------------------------------------------------
        # NO QUESTION INTERACTION COULD BE IDENTIFIED
        # -------------------------------------------------

        has_prompt = bool(
            question.get(
                "prompt"
            )
        )

        has_assets = bool(
            question.get(
                "assets"
            )
        )

        has_tables = bool(
            question.get(
                "tables"
            )
        )

        has_math = bool(
            question.get(
                "math"
            )
        )

        # Media-only candidate:
        # do not manufacture an Other question.
        if (
            not has_prompt
            and (
                has_assets
                or has_tables
                or has_math
            )
        ):

            return None

        if not has_prompt:

            return None

        question[
            "type"
        ] = "other"

        question[
            "type_source"
        ] = "unresolved"

        _append_review_reason(
            question,
            (
                "CourseCraft found a Question "
                "marker but could not determine "
                "the Canvas interaction type."
            ),
        )

    if (
        question.get(
            "points"
        )
        is None
    ):

        question[
            "points"
        ] = 1

    question[
        "zero_point"
    ] = (
        question.get(
            "points"
        )
        == 0
    )

    if not question.get(
        "prompt"
    ):

        _append_review_reason(
            question,
            "Question prompt is empty.",
        )

    # =====================================================
    # ANSWER-KEY COMPLETENESS
    # =====================================================
    #
    # This is a final safety check.
    #
    # If an earlier parser rule already marked the question
    # for review, preserve that more specific reason.
    #
    # CourseCraft must never invent a missing answer.
    # =====================================================

    question_type = (
        question.get(
            "type"
        )
    )

    choices = (
        question.get(
            "choices"
        )
        or []
    )

    correct_choices = [
        choice
        for choice in choices
        if choice.get(
            "correct"
        )
    ]

    # -----------------------------------------------------
    # MULTIPLE CHOICE
    # -----------------------------------------------------

    if (
        question_type
        == "multiple_choice"
        and choices
        and not correct_choices
        and not question.get(
            "requires_review"
        )
    ):

        _append_review_reason(
            question,
            (
                "Multiple Choice answer choices were "
                "recognized, but the correct answer "
                "was not found."
            ),
        )

    # -----------------------------------------------------
    # MULTIPLE ANSWER
    # -----------------------------------------------------

    elif (
        question_type
        == "multiple_answer"
        and choices
        and not correct_choices
        and not question.get(
            "requires_review"
        )
    ):

        _append_review_reason(
            question,
            (
                "Multiple Answer choices were "
                "recognized, but the correct answers "
                "were not found."
            ),
        )

    # -----------------------------------------------------
    # TRUE / FALSE
    # -----------------------------------------------------

    elif (
        question_type
        == "true_false"
        and choices
        and not correct_choices
        and not question.get(
            "requires_review"
        )
    ):

        _append_review_reason(
            question,
            (
                "True/False response was recognized, "
                "but the correct answer was not found."
            ),
        )

    # -----------------------------------------------------
    # NUMERIC
    # -----------------------------------------------------

    elif (
        question_type
        == "numeric"
        and question.get(
            "numeric_answer"
        )
        is None
        and not question.get(
            "requires_review"
        )
    ):

        _append_review_reason(
            question,
            (
                "Numeric response was recognized, "
                "but the correct numeric answer "
                "was not found."
            ),
        )

    # -----------------------------------------------------
    # FILL IN THE BLANK
    # -----------------------------------------------------

    elif (
        question_type
        == "fill_in_blank"
        and not (
            question.get(
                "accepted_answers"
            )
            or []
        )
        and not question.get(
            "requires_review"
        )
    ):

        _append_review_reason(
            question,
            (
                "Fill in the Blank response was "
                "recognized, but no accepted answers "
                "were found."
            ),
        )

    # =====================================================
    # FINAL FEEDBACK OWNERSHIP
    # =====================================================
    #
    # Word may expose the same inline picture twice:
    #
    #   1. inside a paragraph/heading's inline_content
    #   2. as a standalone image block
    #
    # Feedback collection must remain source-ordered while
    # parsing because the standalone occurrence may appear
    # either before or after its owning text block.
    #
    # Now that the complete question has been collected,
    # remove only standalone feedback images whose exact
    # asset ID is already represented inline somewhere in
    # the same feedback region.

    question = (
        _deduplicate_inline_feedback_images(
            question
        )
    )

    # =====================================================
    # FINAL CLEANUP
    # =====================================================

    question.pop(
        "_correct_answer_raw",
        None,
    )

    question.pop(
        "_collecting_feedback",
        None,
    )

    question.pop(
        "_feedback_uses_heading_style",
        None,
    )

    question.pop(
        "_active_choice_index",
        None,
    )

    question.pop(
        "_numeric_metadata",
        None,
    )

    return question


   # =========================================================
   # STIMULUS HTML
   # =========================================================

def _stimulus_html(parts):
    html = []
    assets = []
    tables = []
    math = []

    for part in parts:

        part_type = part.get(
            "type"
        )

        if part_type in {
            "paragraph",
            "heading",
        }:

            text = str(
                part.get(
                    "text",
                    "",
                )
                or ""
            ).strip()

            if not text:
                continue

            if (
                part_type
                == "heading"
            ):

                level = (
                    part.get(
                        "level"
                    )
                    or 3
                )

                level = min(
                    max(
                        int(level),
                        2,
                    ),
                    4,
                )

                html.append(
                    f"<h{level}>"
                    f"{escape(text)}"
                    f"</h{level}>"
                )

            else:

                html.append(
                    f"<p>{escape(text)}</p>"
                )

        elif part_type == "image":

            assets.append(
                {
                    "id": part.get(
                        "id"
                    ),
                    "type": "image",
                    "filename": part.get(
                        "filename"
                    ),
                    "alt_text": part.get(
                        "alt_text"
                    ),
                    "title": part.get(
                        "title"
                    ),
                    "location": "stimulus",
                }
            )

            filename = escape(
                str(
                    part.get(
                        "filename",
                        "",
                    )
                )
            )

            alt_text = escape(
                str(
                    part.get(
                        "alt_text",
                        "",
                    )
                    or ""
                )
            )

            html.append(
                f'<p><img src="{filename}" '
                f'alt="{alt_text}"></p>'
            )

        elif part_type == "table":

            table = {
                "id": part.get(
                    "id"
                ),
                "rows": part.get(
                    "rows",
                    [],
                ),
                "html": part.get(
                    "html",
                    "",
                ),
                "location": "stimulus",
            }

            tables.append(
                table
            )

            html.append(
                table[
                    "html"
                ]
            )

        elif part_type == "math":

            math.append(
                {
                    "id": part.get(
                        "id"
                    ),
                    "latex": part.get(
                        "latex",
                        "",
                    ),
                    "location": "stimulus",
                }
            )

            html.append(
                part.get(
                    "marker",
                    "",
                )
            )

    return {
        "html": "\n".join(
            value
            for value in html
            if value
        ),
        "assets": assets,
        "tables": tables,
        "math": math,
    }

def _nearest_stimulus_heading(
    blocks,
    index,
):
    """
    Find the nearest meaningful source heading before
    an explicit shared-question instruction.

    Prefer Step headings, then Objective headings.
    """

    fallback = None

    for pos in range(
        index - 1,
        -1,
        -1,
    ):

        block = blocks[pos]

        text = str(
            block.get(
                "text",
                "",
            )
            or ""
        ).strip()

        if not text:
            continue

        # Stop if we reach a previous question.
        if QUESTION_RE.match(
            text
        ):
            continue

        # Prefer the nearest Step heading.
        if re.match(
            r"^Step\s+\d+\s*:",
            text,
            re.IGNORECASE,
        ):
            return text

        # Keep the nearest Objective heading as fallback.
        if (
            fallback is None
            and re.match(
                r"^Objective\s+\d+\s*:",
                text,
                re.IGNORECASE,
            )
        ):
            fallback = text

    return fallback


# =========================================================
# CONSERVATIVE STIMULUS BUILDER
# =========================================================

def _build_stimuli(blocks):
    """
    Build high-confidence shared-question stimuli.

    CourseCraft rule:

        An explicit reference to MULTIPLE questions
        establishes a stimulus relationship.

    Examples:

        Use the table to answer Questions 1 and 2.

        Once you have estimated these means,
        answer Questions 11 and 12.

        Questions 1 through 6 present hypothetical cases.

    Important:

        Nearby images, tables, math, headings, directions,
        and instructional paragraphs are NOT automatically
        absorbed into the stimulus.

        They remain in ordinary document flow so the rich
        document builder can preserve them as Text Blocks.

    This prevents large instructional sections from being
    incorrectly converted into Canvas Stimuli.
    """

    stimuli = []

    consumed = set()

    seen_relationships = set()

    for index, block in enumerate(
        blocks
    ):

        # -------------------------------------------------
        # TEXT ONLY
        # -------------------------------------------------

        block_type = block.get(
            "type"
        )

        text = str(
            block.get(
                "text",
                "",
            )
            or ""
        ).strip()

        if block_type not in {
            "paragraph",
            "heading",
        }:
            continue

        text = str(
            block.get(
                "text",
                "",
            )
            or ""
        ).strip()

        if not text:
            continue

        # -------------------------------------------------
        # EXPLICIT QUESTION ASSOCIATION
        # -------------------------------------------------

        numbers = (
            _question_numbers(
                text
            )
        )

        # A stimulus must serve multiple questions.
        if len(numbers) < 2:
            continue

        relationship_key = tuple(
            numbers
        )

        if (
            relationship_key
            in seen_relationships
        ):
            continue

        seen_relationships.add(
            relationship_key
        )

        # -------------------------------------------------
        # STIMULUS CONTENT
        # -------------------------------------------------
        #
        # Only the explicit association block becomes
        # stimulus content.
        #
        # Do not consume nearby images/tables/math.
        # -------------------------------------------------

        stimulus_parts = [
            _content_block(
                block
            )
        ]

        rendered = (
            _stimulus_html(
                stimulus_parts
            )
        )

        if not str(
            rendered.get(
                "html",
                "",
            )
            or ""
        ).strip():
            continue

        # -------------------------------------------------
        # IDENTIFIER + TITLE
        # -------------------------------------------------

        stimulus_id = (
            f"stimulus_"
            f"{len(stimuli) + 1}"
        )

        stimulus_title = (
            _nearest_stimulus_heading(
                blocks,
                index,
            )
        )

        if not stimulus_title:

            stimulus_title = (
                "Questions "
                + ", ".join(
                    map(
                        str,
                        numbers,
                    )
                )
            )

        # -------------------------------------------------
        # CREATE STIMULUS
        # -------------------------------------------------

        stimuli.append(
            {
                "id": stimulus_id,

                "type": "stimulus",

                "title": (
                    stimulus_title
                ),

                "question_numbers": (
                    list(
                        numbers
                    )
                ),

                "content": (
                    rendered[
                        "html"
                    ]
                ),

                "assets": (
                    rendered[
                        "assets"
                    ]
                ),

                "tables": (
                    rendered[
                        "tables"
                    ]
                ),

                "math": (
                    rendered[
                        "math"
                    ]
                ),

                "classification": (
                    "stimulus"
                ),

                "confidence": (
                    "high"
                ),

                "requires_review": (
                    False
                ),

                "review_reason": (
                    None
                ),
            }
        )

    return (
        stimuli,
        consumed,
    )

def _assign_stimuli_by_occurrence(
    questions,
    stimuli,
):
    """
    Associate shared stimuli with question occurrences
    rather than treating source question numbers as
    globally unique.

    Each stimulus consumes the next matching unanswered
    question occurrence for each declared source number.
    """

    next_search_index = 0

    for stimulus in stimuli:

        stimulus_id = stimulus.get(
            "id"
        )

        numbers = list(
            stimulus.get(
                "question_numbers",
                [],
            )
        )

        if (
            not stimulus_id
            or not numbers
        ):
            continue

        matched_indexes = []

        search_from = next_search_index

        for expected_number in numbers:

            match_index = None

            for index in range(
                search_from,
                len(questions),
            ):

                question = questions[
                    index
                ]

                if (
                    question.get(
                        "parent_stimulus"
                    )
                    is not None
                ):
                    continue

                if (
                    question.get(
                        "number"
                    )
                    != expected_number
                ):
                    continue

                match_index = index
                break

            if match_index is None:
                matched_indexes = []
                break

            matched_indexes.append(
                match_index
            )

            search_from = (
                match_index + 1
            )

        if not matched_indexes:
            continue

        for index in matched_indexes:

            questions[
                index
            ][
                "parent_stimulus"
            ] = stimulus_id

        next_search_index = (
            matched_indexes[-1]
            + 1
        )

# =========================================================
# PARSER
# =========================================================

def parse_structured_document(
    extracted,
):
    """
    Deterministic DOCX -> CourseCraft quiz parser.

    Recognition priority:

        explicit source type
        ↓
        structural inference
        ↓
        review-only unresolved item

    No AI or network calls.
    """

    blocks = extracted.get(
        "blocks",
        [],
    )

    assets = extracted.get(
        "assets",
        [],
    )

    # =====================================================
    # TITLE
    # =====================================================

    title = None

    # -----------------------------------------------------
    # EXPLICIT WORD TITLE
    # -----------------------------------------------------
    #
    # A Word Heading 1 is structural document content, not
    # automatically the quiz title.
    #
    # Example:
    #
    #     Mission Objective 1
    #
    # is a body heading in curriculum documents and must
    # remain in the instructional content.
    #
    # Prefer only Word's explicit Title style as document
    # title metadata.

    for block in blocks:

        source_style = str(
            block.get(
                "style",
                "",
            )
            or ""
        ).strip().lower()

        if source_style != "title":
            continue

        candidate = str(
            block.get(
                "text",
                "",
            )
            or ""
        ).strip()

        if candidate:

            title = candidate
            break

    # -----------------------------------------------------
    # SOURCE FILENAME FALLBACK
    # -----------------------------------------------------

    if title is None:

        source_filename = str(
            extracted.get(
                "source_filename",
                "",
            )
            or ""
        ).strip()

        if source_filename:

            title = source_filename

            if title.lower().endswith(
                ".docx"
            ):

                title = title[:-5].strip()

    # -----------------------------------------------------
    # FINAL FALLBACK
    # -----------------------------------------------------

    if not title:

        title = (
            "CourseCraft Quiz"
        )

    # =====================================================
    # SHARED CONTENT
    # =====================================================

    (
        stimuli,
        consumed_rich,
    ) = _build_stimuli(
        blocks
    )

    stimulus_by_question = {}

    for stimulus in stimuli:

        for number in (
            stimulus.get(
                "question_numbers",
                [],
            )
        ):

            stimulus_by_question[
                number
            ] = stimulus[
                "id"
            ]

    # =====================================================
    # DOCUMENT WALK
    # =====================================================

    questions = []

    content_blocks = []

    current = None

    # Numbers explicitly declared by source instructions
    # as quiz questions.
    declared_question_numbers = set()

    for index, block in enumerate(
        blocks
    ):

        block_type = block.get(
            "type"
        )

        text = str(
            block.get(
                "text",
                "",
            )
            or ""
        ).strip()

        # -------------------------------------------------
        # ACTIVE ANSWER CHOICE
        # -------------------------------------------------

        active_choice_index = None

        if current is not None:

            active_choice_index = (
                current.get(
                    "_active_choice_index"
                )
            )

        # -------------------------------------------------
        # RICH CONTENT ALREADY USED BY SHARED STIMULUS
        # -------------------------------------------------

        if (
            index in consumed_rich
            and block_type in {
                "image",
                "table",
                "math",
            }
        ):

            continue

        # -------------------------------------------------
        # RICH CONTENT
        # -------------------------------------------------

        if block_type in {
            "image",
            "table",
            "math",
        }:

            rich = (
                _content_block(
                    block
                )
            )

            if current is not None:

                # -----------------------------------------
                # FEEDBACK RICH CONTENT
                # -----------------------------------------

                if current.get(
                    "_collecting_feedback",
                    False,
                ):

                    current[
                        "feedback_parts"
                    ].append(
                        rich
                    )

                # -----------------------------------------
                # ANSWER-CHOICE RICH CONTENT
                # -----------------------------------------

                elif (
                    active_choice_index
                    is not None
                ):

                    current[
                        "choices"
                    ][
                        active_choice_index
                    ][
                        "content"
                    ].append(
                        rich
                    )

                # -----------------------------------------
                # QUESTION PROMPT RICH CONTENT
                # -----------------------------------------

                else:

                    current[
                        "prompt_parts"
                    ].append(
                        rich
                    )

            continue

        # =================================================
        # DESCRIPTION BELONGING TO ACTIVE CHOICE
        # =================================================

        if (
            current is not None
            and active_choice_index
            is not None
            and block_type
            in {
                "paragraph",
                "heading",
            }
            and active_choice_index
            < len(
                current.get(
                    "choices",
                    [],
                )
            )
        ):

            active_choice = (
                current[
                    "choices"
                ][
                    active_choice_index
                ]
            )

            if _is_choice_description(
                text,
                active_choice,
            ):

                active_choice[
                    "content"
                ].append(
                    _content_block(
                        block
                    )
                )

                continue

        # -------------------------------------------------
        # TEXT
        # -------------------------------------------------

        if not text:
            continue

        # -------------------------------------------------
        # WORD EQUATION PUNCTUATION COMPANION
        # -------------------------------------------------
        #
        # Word may extract punctuation surrounding an OMML
        # equation as a separate text block with the same
        # source index as the following math block.
        #
        # Do not emit that punctuation as its own Canvas
        # paragraph/heading.
        # -------------------------------------------------

        next_block = (
            blocks[index + 1]
            if index + 1 < len(blocks)
            else None
        )

        if _is_equation_punctuation_companion(
            block,
            next_block,
        ):
            continue

        # Don't duplicate title.

        # =================================================
        # DECLARED QUESTION RANGE
        # =================================================
        #
        # Some curriculum documents do not use explicit
        # "Question N" headings. Instead they introduce a
        # group with text such as:
        #
        #     Questions 1 through 6 present...
        #     Answer questions 7 through 10.
        #
        # Record those declared question numbers so that
        # subsequent "1. ...", "2. ...", etc. paragraphs
        # can safely become question boundaries without
        # treating every numbered instructional list as
        # quiz content.
        # =================================================

        declared_numbers = (
            _question_numbers(
                text
            )
        )

        if (
            len(declared_numbers) >= 2
        ):

            declared_question_numbers.update(
                declared_numbers
            )

        elif (
            len(declared_numbers) == 1
        ):

            declaration_text = (
                text.lower()
            )

            is_answer_instruction = bool(
                re.search(
                    r"\banswer\b.*\bquestion\b",
                    declaration_text,
                    re.IGNORECASE,
                )
            )

            if is_answer_instruction:

                declared_question_numbers.update(
                    declared_numbers
                )
            
        if (
            title == text
            and not questions
            and current is None
        ):

            continue

        # =================================================
        # QUESTION BOUNDARY
        # =================================================

        question_match = (
            QUESTION_RE.match(
                text
            )
        )

        numbered_question_match = re.match(
            r"^\s*(\d+)\.\s+(.+)$",
            text,
            re.DOTALL,
        )

        # -------------------------------------------------
        # INTERACTION-PREFIXED NUMBERED QUESTION
        # -------------------------------------------------
        #
        # Some curriculum DSL documents place the Canvas
        # interaction marker before the numbered prompt:
        #
        #     [File Upload] 15. Submit your completed file.
        #
        # The numeric question detector above cannot see
        # the leading number in this form. Preserve the
        # explicit interaction marker while exposing the
        # numbered prompt to the normal question-boundary
        # machinery.

        interaction_prefixed_match = re.match(
            r"^\s*"
            r"\[\s*"
            r"(File\s+Upload)"
            r"\s*\]"
            r"\s*"
            r"(\d+)\.\s+"
            r"(.+)$",
            text,
            re.IGNORECASE
            | re.DOTALL,
        )

        interaction_prefixed_type = None

        if (
            numbered_question_match is None
            and interaction_prefixed_match
        ):

            interaction_prefixed_type = (
                "file_upload"
            )

            numbered_question_match = re.match(
                r"^\s*(\d+)\.\s+(.+)$",
                (
                    interaction_prefixed_match.group(2)
                    + ". "
                    + interaction_prefixed_match.group(3).strip()
                ),
                re.DOTALL,
            )

        # -------------------------------------------------
        # EMBEDDED NUMBERED QUESTION
        # -------------------------------------------------
        #
        # Word sometimes stores an instruction and the first
        # numbered question in the SAME paragraph:
        #
        #     Use Figure 3 to answer questions 1 through 3.
        #
        #     1. Based on Figure 3, which statements...
        #
        # Preserve the instructional prefix as ordinary
        # document content while allowing the numbered
        # question to enter the normal question parser.
        # -------------------------------------------------

        embedded_question_prefix = None

        if numbered_question_match is None:

            embedded_match = re.match(
                r"^(.*?)\n+\s*(\d+)\.\s+(.+)$",
                text,
                re.DOTALL,
            )

            if embedded_match:

                embedded_number = int(
                    embedded_match.group(2)
                )

                if (
                    embedded_number
                    in declared_question_numbers
                ):

                    embedded_question_prefix = (
                        embedded_match.group(1).strip()
                    )

                    numbered_question_match = re.match(
                        r"^\s*(\d+)\.\s+(.+)$",
                        (
                            f"{embedded_match.group(2)}. "
                            f"{embedded_match.group(3).strip()}"
                        ),
                        re.DOTALL,
                    )

        is_declared_numbered_question = False

        is_structural_numbered_question = False

        if numbered_question_match:

            # ---------------------------------------------
            # STRUCTURAL NUMBERED QUESTION
            # ---------------------------------------------
            #
            # Some curriculum documents contain numbered
            # questions without a preceding declaration
            # such as "Answer Questions 1 through 6."
            #
            # A numbered non-list paragraph followed by a
            # Word list item is strong evidence of a real
            # selected-response question:
            #
            #     1. Which figure shows...?
            #     Figure A       <- Word list item
            #     Figure B
            #     Figure C [*]
            #
            # This avoids treating ordinary numbered Word
            # lists as quiz questions.
            # ---------------------------------------------

            next_block = None

            if (
                index + 1
                < len(blocks)
            ):

                next_block = (
                    blocks[
                        index + 1
                    ]
                )

            is_structural_numbered_question = (
                not bool(
                    block.get(
                        "is_list_item",
                        False,
                    )
                )
                and next_block is not None
                and bool(
                    next_block.get(
                        "is_list_item",
                        False,
                    )
                )
            )

            numbered_question_number = int(
                numbered_question_match.group(
                    1
                )
            )

            is_declared_numbered_question = (
                numbered_question_number
                in declared_question_numbers
            )

        if (
            not question_match
            and (
                is_declared_numbered_question
                or is_structural_numbered_question
                or interaction_prefixed_type
                is not None
            )
        ):

            finished = (
                _finalize_question(
                    current
                )
            )

            if finished:

                questions.append(
                    finished
                )

            # Preserve instructional text that shared
            # the original Word paragraph with this question.
            if embedded_question_prefix:

                content_blocks.append(
                    {
                        "type": "paragraph",
                        "text": embedded_question_prefix,
                        "level": block.get(
                            "level"
                        ),
                        "style": block.get(
                            "style",
                            "",
                        ),
                        "runs": [],
                    }
                )

            number = (
                numbered_question_number
            )

            current = (
                _new_question(
                    number
                )
            )

            current[
                "parent_stimulus"
            ] = None

            prompt_text = (
                numbered_question_match.group(
                    2
                ).strip()
            )

            if prompt_text:

                current[
                    "prompt_parts"
                ].append(
                    prompt_text
                )

            continue

        if question_match:

            finished = (
                _finalize_question(
                    current
                )
            )

            if finished:

                questions.append(
                    finished
                )

            number = int(
                question_match.group(
                    1
                )
            )

            current = (
                _new_question(
                    number
                )
            )

            current[
                "parent_stimulus"
            ] = None

            # =============================================
            # QUESTION TEXT IN SAME SOURCE BLOCK
            # =============================================
            #
            # Some real Word documents may extract:
            #
            #     Question 11
            #     11. What is the marginal cost...?
            #
            # as ONE block.
            #
            # QUESTION_RE recognizes the marker at the
            # beginning. Preserve everything following
            # that marker as the beginning of the actual
            # question prompt.
            # =============================================

            remainder = (
                text[
                    question_match.end():
                ]
                .strip()
            )

            if remainder:

                current[
                    "prompt_parts"
                ].append(
                    remainder
                )

            continue

        # =================================================
        # FEEDBACK START BEFORE HEADING BOUNDARY
        # =================================================
        #
        # Real curriculum documents commonly style the
        # literal "Feedback:" marker as a Word heading
        # (often Heading 5).
        #
        # Feedback belongs to the active question and must
        # therefore be recognized BEFORE the generic
        # heading-boundary logic below.
        #
        # Otherwise:
        #
        # Feedback:
        #
        # incorrectly finalizes the question and leaks the
        # feedback into ordinary document content.
        # =================================================

        feedback_match = (
            FEEDBACK_RE.match(
                text
            )
        )

        if (
            current is not None
            and feedback_match
        ):

            feedback_text = (
                feedback_match.group(
                    1
                ).strip()
            )

            current[
                "_active_choice_index"
            ] = None

            current[
                "_collecting_feedback"
            ] = True

            if feedback_text:

                current[
                    "feedback"
                ] = feedback_text

                # -----------------------------------------
                # CONTENT SHARING THE FEEDBACK MARKER
                # -----------------------------------------
                #
                # Word may place authored feedback content
                # in the same source block as the literal
                # Feedback marker:
                #
                #     Feedback
                #     Answer: 363,000 [inline unit]
                #
                # Preserve everything after the marker as a
                # rich feedback part rather than discarding
                # the source block and its inline content.

                remainder_block = (
                    _feedback_remainder_block(
                        block,
                        feedback_text,
                    )
                )

                if remainder_block is not None:

                    current[
                        "feedback_parts"
                    ].append(
                        _content_block(
                            remainder_block
                        )
                    )

                # The captured remainder may itself be an
                # Answer:/Answers: line. Because this branch
                # runs before the ordinary Correct Answer
                # handler, record the same answer metadata
                # here without changing source ownership.

                remainder_answer = (
                    CORRECT_ANSWER_RE.match(
                        feedback_text
                    )
                )

                if remainder_answer:

                    raw_answer = (
                        remainder_answer.group(
                            1
                        ).strip()
                    )

                    is_numeric_question = (
                        current.get(
                            "type"
                        )
                        == "numeric"
                        or current.get(
                            "_numeric_metadata",
                            False,
                        )
                    )

                    if is_numeric_question:

                        numeric_value = (
                            _parse_numeric_answer_value(
                                raw_answer
                            )
                        )

                        if numeric_value is not None:

                            current[
                                "numeric_answer"
                            ] = numeric_value

                        else:

                            _append_review_reason(
                                current,
                                (
                                    "Numeric answer could "
                                    "not be parsed: "
                                    f"{raw_answer}"
                                ),
                            )

                    else:

                        current[
                            "_correct_answer_raw"
                        ] = raw_answer

            continue

        # =================================================
        # CONTINUED HEADING-STYLED FEEDBACK
        # =================================================
        #
        # Some existing DSL documents use Heading 5 for the
        # entire feedback region, not only the Feedback label.
        #
        # Example:
        #
        #     Heading 5  Feedback:
        #     Heading 5  Answer: ...
        #     Heading 5  explanation...
        #     Normal     Nice work, scientist.
        #
        # Record that source pattern while feedback is active.
        # A later transition back to a normal paragraph can
        # then safely return the document to ordinary flow.
        # =================================================

        if (
            current is not None
            and current.get(
                "_collecting_feedback",
                False,
            )
            and block.get("type") == "heading"
            and str(
                block.get("style")
                or ""
            ).strip().lower()
            == "heading 5"
        ):

            current[
                "_feedback_uses_heading_style"
            ] = True

        # =================================================
        # DOCUMENT SECTION BOUNDARY
        # =================================================
        #
        # Questions in real curriculum documents do not
        # necessarily continue until the next Question N.
        #
        # Headings such as Step, Objective, Directions,
        # Figure, etc. terminate the current question and
        # return CourseCraft to ordinary document flow.
        # =================================================

        # =================================================
        # HEADING BOUNDARY
        # =================================================
        #
        # A real Word heading encountered after a question
        # marks the beginning of ordinary document content.
        #
        # Examples:
        #
        #     Closing Instructions
        #     Next Activity
        #     Reflection
        #     Additional Information
        #
        # Do not require every possible heading title to be
        # hard-coded into SECTION_BOUNDARY_RE.
        # =================================================

        block_type = (
            block.get(
                "type"
            )
        )

        block_style = str(
            block.get(
                "style"
            )
            or ""
        ).strip()

        heading_level_match = re.match(
            r"^Heading\s+(\d+)$",
            block_style,
            re.IGNORECASE,
        )

        heading_level = (
            int(
                heading_level_match.group(
                    1
                )
            )
            if heading_level_match
            else None
        )

        is_major_heading = (
            block_type == "heading"
            and heading_level is not None
            and heading_level <= 2
        )

        # ---------------------------------------------
        # QUESTION-METADATA HEADING
        # ---------------------------------------------
        #
        # Curriculum DSL metadata is frequently authored
        # using Word Heading 5 even though it belongs to
        # the active question:
        #
        #     [NUMERIC RESPONSE]
        #     Requirement: Margin of error
        #     Answer: 0
        #     +/- margin: 0
        #     Feedback
        #
        # These blocks must reach the question metadata
        # handlers below rather than terminating the
        # current question as document-level headings.

        is_question_metadata_heading = bool(
            current is not None
            and block_type == "heading"
            and (
                NUMERIC_TYPE_MARKER_RE.match(
                    text
                )
                or REQUIREMENT_RE.match(
                    text
                )
                or CORRECT_ANSWER_RE.match(
                    text
                )
                or NUMERIC_ANSWER_RE.match(
                    text
                )
                or TOLERANCE_RE.match(
                    text
                )
                or MARGIN_RE.match(
                    text
                )
                or TOLERANCE_TYPE_RE.match(
                    text
                )
                or FEEDBACK_RE.match(
                    text
                )
            )
        )

        is_heading_boundary = (
            block_type == "heading"
            and not is_question_metadata_heading
            and (
                is_major_heading
                or not (
                    current is not None
                    and current.get(
                        "_collecting_feedback",
                        False,
                    )
                )
            )
        )

        is_strong_section_boundary = bool(
            re.match(
                r"^(?:"
                r"Objective\s+\d+\s*:|"
                r"Step\s+\d+\s*:|"
                r"Directions\s*$"
                r")",
                text,
                re.IGNORECASE,
            )
        )

        is_regular_section_boundary = bool(
            SECTION_BOUNDARY_RE.match(
                text
            )
        )

        # -------------------------------------------------
        # STANDALONE RICH-CONTENT GROUP
        # -------------------------------------------------
        #
        # A figure/table label followed by its corresponding
        # rich media begins a new document-level structural
        # group. This boundary remains meaningful even while
        # feedback collection is active.
        #
        # Example:
        #
        #     Feedback:
        #     explanation...
        #
        #     Figure 6
        #     <image>
        #
        # Figure 6 must not be swallowed into the preceding
        # question's feedback.
        #
        # Conversely, an image already inside feedback is not
        # itself a boundary.

        next_structural_block = (
            _next_meaningful_block(
                blocks,
                index,
            )
        )

        starts_standalone_group = (
            _starts_standalone_structural_group(
                block,
                next_structural_block,
            )
        )

        if (
            current is not None
            and (
                is_strong_section_boundary
                or is_major_heading
                or starts_standalone_group
                or (
                    not current.get(
                        "_collecting_feedback",
                        False,
                    )
                    and (
                        is_heading_boundary
                        or is_regular_section_boundary
                    )
                )
            )
        ):

            finished = (
                _finalize_question(
                    current
                )
            )

            if finished:

                questions.append(
                    finished
                )

            current = None

            content_blocks.append(
                _content_block(
                    block
                )
            )

            continue
        # =================================================
        # OUTSIDE QUESTION
        # =================================================

        if current is None:

            content_blocks.append(
                _content_block(
                    block
                )
            )

            continue

        # =================================================
        # EXPLICIT TYPE + POINTS
        # =================================================

        type_match = (
            TYPE_POINTS_RE.match(
                text
            )
        )

        if type_match:

            current[
                "type"
            ] = (
                _normalize_type(
                    type_match.group(
                        1
                    )
                )
            )

            current[
                "type_source"
            ] = "explicit"

            points = float(
                type_match.group(
                    2
                )
            )

            current[
                "points"
            ] = (
                int(points)
                if points.is_integer()
                else points
            )

            current[
                "zero_point"
            ] = (
                points == 0
            )

            continue

        # =================================================
        # EXPLICIT TYPE ONLY
        # =================================================

        type_only_match = (
            TYPE_ONLY_RE.match(
                text
            )
        )

        if type_only_match:

            current[
                "type"
            ] = (
                _normalize_type(
                    type_only_match.group(
                        1
                    )
                )
            )

            current[
                "type_source"
            ] = "explicit"

            continue

        # =================================================
        # POINTS ONLY
        # =================================================

        points_match = (
            POINTS_ONLY_RE.match(
                text
            )
        )

        if points_match:

            points = float(
                points_match.group(
                    1
                )
            )

            current[
                "points"
            ] = (
                int(points)
                if points.is_integer()
                else points
            )

            current[
                "zero_point"
            ] = (
                points == 0
            )

            continue

        # =================================================
        # NUMERIC METADATA MARKER
        # =================================================

        if NUMERIC_TYPE_MARKER_RE.match(
            text
        ):

            current[
                "type"
            ] = "numeric"

            current[
                "type_source"
            ] = "explicit"

            current[
                "_numeric_metadata"
            ] = True

            continue
        

        # =================================================
        # CORRECT ANSWER
        # =================================================

        correct_match = (
            CORRECT_ANSWER_RE.match(
                text
            )
        )

        if correct_match:

            raw_answer = (
                correct_match.group(
                    1
                ).strip()
            )

            # -------------------------------------------------
            # DSL GENERAL FEEDBACK ANSWER LINE
            # -------------------------------------------------
            #
            # When an Answer:/Answers: line appears inside an
            # active Feedback region, it serves two purposes:
            #
            #   1. answer-key metadata for CourseCraft
            #   2. authored General Feedback for Canvas
            #
            # Preserve the student-facing feedback line while
            # continuing to process the answer normally below.
            # The QTI renderer can later bold this first line
            # according to DSL New Quizzes formatting rules.
            # -------------------------------------------------

            if current.get(
                "_collecting_feedback",
                False,
            ):

                answer_feedback_line = (
                    "Answer: "
                    + raw_answer
                )

                existing_feedback = (
                    current.get(
                        "feedback"
                    )
                    or ""
                )

                if existing_feedback:

                    current[
                        "feedback"
                    ] = (
                        existing_feedback
                        + "\n\n"
                        + answer_feedback_line
                    )

                else:

                    current[
                        "feedback"
                    ] = (
                        answer_feedback_line
                    )

                # Preserve the authored Answer:/Answers:
                # block in the canonical ordered feedback
                # stream as well. This allows QTI rendering
                # to retain its exact position relative to
                # explanatory text, images, tables, and math.
                current[
                    "feedback_parts"
                ].append(
                    _content_block(
                        block
                    )
                )

            is_numeric_question = (
                current.get(
                    "type"
                )
                == "numeric"
                or current.get(
                    "_numeric_metadata",
                    False,
                )
            )

            if is_numeric_question:

                numeric_value = (
                    _parse_numeric_answer_value(
                        raw_answer
                    )
                )

                if numeric_value is not None:

                    current[
                        "numeric_answer"
                    ] = numeric_value

                else:

                    _append_review_reason(
                        current,
                        (
                            "Numeric answer could "
                            "not be parsed: "
                            f"{raw_answer}"
                        ),
                    )

            else:

                current[
                    "_correct_answer_raw"
                ] = raw_answer

            continue

        # =================================================
        # ACCEPTED ANSWERS / FILL BLANK
        # =================================================

        accepted_match = (
            ACCEPTED_ANSWER_RE.match(
                text
            )
        )

        if accepted_match:

            current[
                "accepted_answers"
            ].extend(
                _split_answers(
                    accepted_match.group(
                        1
                    )
                )
            )

            continue


        requirement_match = (
            REQUIREMENT_RE.match(
                text
            )
        )

        if (
            current.get(
                "_numeric_metadata"
            )
            and requirement_match
        ):

            # Requirement describes the numeric-answer
            # configuration and is not student-facing
            # question text.
            continue

        # =================================================
        # NUMERIC ANSWER
        # =================================================

        numeric_match = (
            NUMERIC_ANSWER_RE.match(
                text
            )
        )

        if numeric_match:

            raw = (
                numeric_match.group(
                    1
                ).strip()
            )

            try:

                value = float(
                    raw
                )

                current[
                    "numeric_answer"
                ] = (
                    int(value)
                    if value.is_integer()
                    else value
                )

            except ValueError:

                _append_review_reason(
                    current,
                    (
                        "Numeric answer could "
                        f"not be parsed: {raw}"
                    ),
                )

            continue

        # =================================================
        # NUMERIC TOLERANCE
        # =================================================

        tolerance_match = (
            TOLERANCE_RE.match(
                text
            )
        )

        if tolerance_match:

            value = float(
                tolerance_match.group(
                    1
                )
            )

            current[
                "numeric_tolerance"
            ] = (
                int(value)
                if value.is_integer()
                else value
            )

            tolerance_type = (
                tolerance_match.group(
                    2
                )
                or "absolute"
            ).lower()

            if (
                tolerance_type
                == "percentage"
            ):

                tolerance_type = (
                    "percent"
                )

            current[
                "numeric_tolerance_type"
            ] = tolerance_type

            continue

        margin_match = (
            MARGIN_RE.match(
                text
            )
        )

        tolerance_type_match = (
            TOLERANCE_TYPE_RE.match(
                text
            )
        )

        if (
            current.get(
                "_numeric_metadata"
            )
            and tolerance_type_match
        ):

            tolerance_type = (
                tolerance_type_match.group(
                    1
                ).lower()
            )

            if tolerance_type == "percentage":
                tolerance_type = "percent"

            current[
                "numeric_tolerance_type"
            ] = tolerance_type

            continue

        if (
            current.get(
                "_numeric_metadata"
            )
            and margin_match
        ):

            value = float(
                margin_match.group(
                    1
                )
            )

            current[
                "numeric_tolerance"
            ] = (
                int(value)
                if value.is_integer()
                else value
            )

            continue

        # =================================================
        # MATCHING PAIR
        # =================================================

        match_pair = (
            MATCH_PAIR_RE.match(
                text
            )
        )

        if match_pair:

            current[
                "matching_pairs"
            ].append(
                {
                    "left": (
                        match_pair.group(
                            1
                        ).strip()
                    ),
                    "right": (
                        match_pair.group(
                            2
                        ).strip()
                    ),
                }
            )

            continue

        # =================================================
        # ORDERING ITEM
        # =================================================

        order_item = (
            ORDER_ITEM_RE.match(
                text
            )
        )

        if order_item:

            current[
                "ordering_items"
            ].append(
                {
                    "position": int(
                        order_item.group(
                            1
                        )
                    ),
                    "text": (
                        order_item.group(
                            2
                        ).strip()
                    ),
                }
            )

            continue

        # =================================================
        # CATEGORY DEFINITION
        # =================================================

        category_match = (
            CATEGORY_RE.match(
                text
            )
        )

        if category_match:

            category = (
                category_match.group(
                    1
                ).strip()
            )

            if (
                category
                and category
                not in current[
                    "categories"
                ]
            ):

                current[
                    "categories"
                ].append(
                    category
                )

            continue

        # =================================================
        # CATEGORIZATION ITEM
        # =================================================

        category_item = (
            CATEGORY_ITEM_RE.match(
                text
            )
        )

        if category_item:

            item_text = (
                category_item.group(
                    1
                ).strip()
            )

            category = (
                category_item.group(
                    2
                ).strip()
            )

            current[
                "categorization_items"
            ].append(
                {
                    "text": item_text,
                    "category": category,
                }
            )

            if (
                category
                and category
                not in current[
                    "categories"
                ]
            ):

                current[
                    "categories"
                ].append(
                    category
                )

            continue
        # =================================================
        # NUMBERED QUESTION PROMPT
        # =================================================
        #
        # Some DOCX files use Word automatic numbering for
        # both the question prompt and the answer choices.
        # In those files the prompt may look like:
        #
        #     Question 1
        #     1. Which of the following...?
        #
        # and the second paragraph may also carry
        # is_list_item=True.  It must be captured as the
        # question prompt before the generic Word-list choice
        # handler below sees it.
        # =================================================

        numbered_prompt_match = re.match(
            r"^\s*(\d+)\s*[\.\)]\s*(.+)$",
            text,
        )

        if (
            numbered_prompt_match
            and not bool(
                block.get(
                    "is_list_item",
                    False,
                )
            )
        ):

            prompt_number = int(
                numbered_prompt_match.group(1)
            )

            current_number = current.get(
                "number"
            )

            if prompt_number == current_number:

                prompt_text = (
                    numbered_prompt_match.group(2).strip()
                )

                if prompt_text:
                    current[
                        "prompt_parts"
                    ].append(
                        prompt_text
                    )

                continue

        # =================================================
        # FEEDBACK END BEFORE FUTURE QUESTION CONTENT
        # =================================================
        #
        # A block that explicitly references later
        # questions cannot belong to the current question's
        # feedback.
        #
        # Example:
        #
        #     Question 2
        #     Feedback: ...
        #
        #     Data table for Questions 3-4
        #     <table>
        #
        # The table heading begins shared/document content
        # for Questions 3-4 and must not be absorbed into
        # Question 2 General Feedback.
        # =================================================

        if current.get(
            "_collecting_feedback",
            False,
        ):

            referenced_numbers = (
                _question_numbers(
                    text
                )
            )

            current_number = (
                current.get(
                    "number"
                )
            )

            references_future_question = (
                current_number is not None
                and referenced_numbers
                and any(
                    number
                    > current_number
                    for number
                    in referenced_numbers
                )
            )

            if references_future_question:

                finished = (
                    _finalize_question(
                        current
                    )
                )

                if finished:

                    questions.append(
                        finished
                    )

                current = None

                content_blocks.append(
                    _content_block(
                        block
                    )
                )

                continue

        # =================================================
        # ANSWER CHOICE
        # =================================================
        #
        # CourseCraft supports two common DOCX forms:
        #
        #   1. Literal choice markers:
        #
        #        A. Answer
        #        B. Answer
        #
        #   2. Native Word automatic lists:
        #
        #        a. Answer
        #        b. Answer
        #
        #      Word often strips the visible a./b. marker
        #      from paragraph.text. The extractor therefore
        #      preserves is_list_item metadata.
        # =================================================

        choice_match = (
            CHOICE_RE.match(
                text
            )
        )

        is_word_list_choice = bool(
            block.get(
                "is_list_item",
                False,
            )
        )

        if (
            choice_match
            or is_word_list_choice
        ):

            # ---------------------------------------------
            # LITERAL A. / B. / C. CHOICE
            # ---------------------------------------------

            if choice_match:

                choice_text = (
                    choice_match.group(
                        2
                    ).strip()
                )

            # ---------------------------------------------
            # WORD AUTOMATIC LIST CHOICE
            # ---------------------------------------------

            else:

                choice_text = (
                    text.strip()
                )

            # ---------------------------------------------
            # CORRECTNESS MARKER
            # ---------------------------------------------

            correct = bool(
                CORRECT_MARKER_RE.search(
                    choice_text
                )
            )

            choice_text = (
                CORRECT_MARKER_RE.sub(
                    "",
                    choice_text,
                ).strip()
            )

            if choice_text:

                current[
                    "choices"
                ].append(
                    {
                        "text": (
                            choice_text
                        ),

                        "correct": (
                            correct
                        ),

                        "content": [],

                        "source": (
                            "word_list"
                            if is_word_list_choice
                            and not choice_match
                            else "text_marker"
                        ),

                        "list_level": (
                            block.get(
                                "list_level"
                            )
                        ),

                        "num_id": (
                            block.get(
                                "num_id"
                            )
                        ),
                    }
                )

                current[
                    "_active_choice_index"
                ] = (
                    len(
                        current[
                            "choices"
                        ]
                    )
                    - 1
                )

            continue

        # =================================================
        # STIMULUS DESCRIPTION
        # =================================================

        if (
            _question_numbers(
                text
            )
            and any(
                text
                in stimulus.get(
                    "content",
                    "",
                )
                for stimulus
                in stimuli
            )
        ):

            continue

        # -------------------------------------------------
        # NEXT SOURCE BLOCK
        # -------------------------------------------------

        next_block = None

        if (
            index + 1
            < len(blocks)
        ):

            next_block = (
                blocks[
                    index + 1
                ]
            )

        next_type = (
            next_block.get(
                "type"
            )
            if next_block
            else None
        )

        # =================================================
        # RICH CONTENT BELONGING TO ACTIVE CHOICE
        # =================================================
        #
        # A visual answer choice may be represented in Word
        # as:
        #
        #     Figure A
        #     <image>
        #     Figure A long description
        #
        # or:
        #
        #     Figure B
        #     Figure B long description
        #     <image>
        #
        # Rich content encountered while a choice is active
        # belongs to that choice rather than terminating the
        # question.
        # =================================================

        active_choice_index = (
            current.get(
                "_active_choice_index"
            )
        )

        if (
            active_choice_index
            is not None
            and block_type
            in {
                "image",
                "table",
                "math",
            }
        ):

            current[
                "choices"
            ][
                active_choice_index
            ][
                "content"
            ].append(
                _content_block(
                    block
                )
            )

            continue


        # -------------------------------------------------
        # TEXT DIRECTLY BEFORE ORDINARY RICH CONTENT
        # -------------------------------------------------

        if (
            not current.get(
                "_collecting_feedback",
                False,
            )
            and next_type
            in {
                "image",
                "table",
                "math",
            }
        ):

            # Do not remove the actual numbered question
            # prompt itself.
            #
            # Examples retained:
            #
            #     7. What is...?
            #     12) Calculate...
            #
            # An unnumbered paragraph immediately before
            # rich content is conservatively returned to
            # normal document flow.

            numbered_prompt = (
                re.match(
                    r"^\s*\d+\s*[\.\)]",
                    text,
                )
            )

            if not numbered_prompt:

                finished = (
                    _finalize_question(
                        current
                    )
                )

                if finished:

                    questions.append(
                        finished
                    )

                current = None

                content_blocks.append(
                    _content_block(
                        block
                    )
                )

                continue

        # -------------------------------------------------
        # FEEDBACK CONTENT
        # -------------------------------------------------
        #
        # Once Feedback:, Explanation:, or Rationale:
        # begins, ordinary text belongs to General Feedback
        # rather than to the question prompt.
        # -------------------------------------------------

        if current.get(
            "_collecting_feedback",
            False,
        ):

            block_type = (
                block.get(
                    "type"
                )
            )

            block_style = str(
                block.get(
                    "style"
                )
                or ""
            ).strip()

            # -------------------------------------------------
            # STRONG SOURCE-SEPARATION FEEDBACK BOUNDARY
            # -------------------------------------------------
            #
            # Some curriculum documents end the final question
            # with normal-styled feedback followed by closing
            # instructional/narrative prose.
            #
            # With no next question or heading, that prose would
            # otherwise be swallowed into General Feedback until
            # end-of-file.
            #
            # Preserve Word's source structure:
            #
            #     feedback explanation
            #     <two or more truly blank paragraphs>
            #     closing document prose
            #
            # A single blank paragraph remains legal inside
            # feedback. Require an already-established feedback
            # body so spacing immediately after the Feedback
            # heading cannot prematurely terminate the region.

            blank_paragraphs_before = int(
                block.get(
                    "blank_paragraphs_before",
                    0,
                )
                or 0
            )

            existing_feedback = str(
                current.get(
                    "feedback",
                    "",
                )
                or ""
            ).strip()

            is_feedback_separation_boundary = (
                block_type == "paragraph"
                and blank_paragraphs_before >= 2
                and bool(existing_feedback)
            )

            if is_feedback_separation_boundary:

                finished = (
                    _finalize_question(
                        current
                    )
                )

                if finished:

                    questions.append(
                        finished
                    )

                current = None

                content_blocks.append(
                    _content_block(
                        block
                    )
                )

                continue

            is_heading_5 = bool(
                block_type == "heading"
                and re.match(
                    r"^Heading\\s+5$",
                    block_style,
                    re.IGNORECASE,
                )
            )

            # -------------------------------------------------
            # HEADING-STYLED FEEDBACK REGION
            # -------------------------------------------------
            #
            # Some existing DSL curriculum documents style the
            # entire feedback region as Heading 5:
            #
            #     Feedback:
            #     Answer: ...
            #     explanation...
            #
            # followed by normal instructional/closing prose.
            #
            # Once this pattern has been established, the first
            # normal paragraph marks the return to ordinary
            # document flow. Preserve that paragraph instead of
            # swallowing it into General Feedback.
            #
            # This rule is intentionally conditional. Newer DSL
            # documents may use Heading 5 only for "Feedback"
            # and Normal style for the feedback body.
            # -------------------------------------------------

            previous_block = (
                _previous_meaningful_block(
                    blocks,
                    index,
                )
            )

            next_block = (
                _next_meaningful_block(
                    blocks,
                    index,
                )
            )

            # A normal paragraph may be semantically tied
            # to rich feedback media even when Word does not
            # style that paragraph as Heading 5.
            #
            # Common accessible-media structure:
            #
            #     Feedback:
            #     Answer: Figure C
            #     <image>
            #     Figure C long description
            #     <Heading 5 feedback explanation>
            #
            # Preserve the paragraph inside feedback when:
            #
            #   1. it directly introduces following media, or
            #   2. it follows feedback media and the next
            #      meaningful block continues the Heading-5
            #      feedback region.
            #
            # This is structural and intentionally does not
            # depend on phrases such as "long description".

            next_is_rich_media = bool(
                next_block is not None
                and next_block.get("type")
                in {
                    "image",
                    "table",
                    "math",
                }
            )

            previous_is_rich_media = bool(
                previous_block is not None
                and previous_block.get("type")
                in {
                    "image",
                    "table",
                    "math",
                }
            )

            next_style = (
                str(
                    next_block.get(
                        "style"
                    )
                    or ""
                ).strip()
                if next_block is not None
                else ""
            )

            next_is_heading_5 = bool(
                next_block is not None
                and next_block.get("type")
                == "heading"
                and re.match(
                    r"^Heading\s+5$",
                    next_style,
                    re.IGNORECASE,
                )
            )

            paragraph_continues_feedback = bool(
                block_type == "paragraph"
                and (
                    next_is_rich_media
                    or (
                        previous_is_rich_media
                        and next_is_heading_5
                    )
                )
            )

            if (
                current.get(
                    "_feedback_uses_heading_style",
                    False,
                )
                and block_type == "paragraph"
                and not paragraph_continues_feedback
            ):

                finished = (
                    _finalize_question(
                        current
                    )
                )

                if finished:
                    questions.append(
                        finished
                    )

                current = None

                content_blocks.append(
                    _content_block(
                        block
                    )
                )

                continue

            if is_heading_5:

                current[
                    "_feedback_uses_heading_style"
                ] = True

            existing_feedback = (
                current.get(
                    "feedback"
                )
                or ""
            )

            if existing_feedback:

                current[
                    "feedback"
                ] = (
                    existing_feedback
                    + "\n\n"
                    + text
                )

            else:

                current[
                    "feedback"
                ] = text

            # Preserve the complete Feedback region in
            # source order. The plain ``feedback`` string
            # remains available for backward compatibility,
            # while ``feedback_parts`` becomes the canonical
            # rich representation used by Canvas/QTI.
            current[
                "feedback_parts"
            ].append(
                _content_block(
                    block
                )
            )

            continue

        # -------------------------------------------------
        # NORMAL QUESTION CONTENT
        # -------------------------------------------------

        current[
            "prompt_parts"
        ].append(
            text
        )

    # =====================================================
    # FINAL QUESTION
    # =====================================================

    finished = (
        _finalize_question(
            current
        )
    )

    if finished:

        questions.append(
            finished
        )

    # =====================================================
    # OCCURRENCE-AWARE STIMULUS OWNERSHIP
    # =====================================================
    #
    # Source question numbering may restart in later
    # sections. Associate each stimulus with the next
    # matching question occurrences in document order.
    # =====================================================

    _assign_stimuli_by_occurrence(
        questions,
        stimuli,
    )

    # =====================================================
    # REMOVE BROKEN STIMULUS QUESTION REFERENCES
    # =====================================================

    recognized_numbers = {
        question.get(
            "number"
        )
        for question in questions
        if question.get(
            "number"
        )
        is not None
    }

    clean_stimuli = []

    for stimulus in stimuli:

        original_numbers = list(
            stimulus.get(
                "question_numbers",
                [],
            )
        )

        valid_numbers = [
            number
            for number
            in original_numbers
            if number
            in recognized_numbers
        ]

        missing_numbers = [
            number
            for number
            in original_numbers
            if number
            not in recognized_numbers
        ]

        if missing_numbers:

            stimulus[
                "requires_review"
            ] = True

            stimulus[
                "review_reason"
            ] = (
                "Referenced question(s) "
                "were not recognized: "
                + ", ".join(
                    map(
                        str,
                        missing_numbers,
                    )
                )
            )

        if not valid_numbers:

            # No defensible child relationship.
            # Preserve this content as ordinary content
            # rather than manufacturing a stimulus.
            content_blocks.append(
                {
                    "type": "text_block",
                    "source": "demoted_stimulus",
                    "content": stimulus.get(
                        "content",
                        "",
                    ),
                    "assets": stimulus.get(
                        "assets",
                        [],
                    ),
                    "tables": stimulus.get(
                        "tables",
                        [],
                    ),
                    "math": stimulus.get(
                        "math",
                        [],
                    ),
                    "requires_review": True,
                    "review_reason": (
                        stimulus.get(
                            "review_reason"
                        )
                    ),
                }
            )

            continue

        stimulus[
            "question_numbers"
        ] = valid_numbers

        clean_stimuli.append(
            stimulus
        )

    stimuli = clean_stimuli

    # Reconcile parent stimulus references after cleaning.
    valid_stimulus_ids = {
        stimulus[
            "id"
        ]
        for stimulus in stimuli
    }

    for question in questions:

        parent = question.get(
            "parent_stimulus"
        )

        if (
            parent
            and parent
            not in valid_stimulus_ids
        ):

            question[
                "parent_stimulus"
            ] = None

            _append_review_reason(
                question,
                (
                    "The original shared-content "
                    "relationship could not be "
                    "confirmed."
                ),
            )

    return {
        "title": title,
        "questions": questions,
        "stimuli": stimuli,
        "content_blocks": content_blocks,
        "assets": assets,
    }