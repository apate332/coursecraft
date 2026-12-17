import re

from quiz.document_model import (
    ContentBlock,
    DocumentItem,
    RichQuizDocument,
    validate_document_model,
)

from quiz.parser import (
    parse_structured_document,
)


QUESTION_RE = re.compile(
    r"^Question\s+(\d+)"
    r"(?:\s*$|\s*\n)",
    re.IGNORECASE,
)

QUESTION_RANGE_RE = re.compile(
    r"\bQuestions?\s+(\d+)\s*"
    r"(?:-|–|—|through|to)\s*(\d+)\b",
    re.IGNORECASE,
)

QUESTION_LIST_RE = re.compile(
    r"\bQuestions?\s+(\d+)\s+and\s+(\d+)\b",
    re.IGNORECASE,
)

SINGLE_QUESTION_RE = re.compile(
    r"\bQuestion\s+(\d+)\b",
    re.IGNORECASE,
)


RICH_TYPES = {
    "image",
    "table",
    "math",
}

TEXT_TYPES = {
    "paragraph",
    "heading",
}


# =========================================================
# BASIC HELPERS
# =========================================================

def _text(block):
    return str(
        block.get(
            "text",
            "",
        )
        or ""
    ).strip()


def _question_marker(block):
    """
    Return question number only for an actual source
    question marker such as:

        Question 1

    Captions such as:

        Figure used for Questions 1-2

    are NOT question markers.
    """

    if block.get("type") not in TEXT_TYPES:
        return None

    match = QUESTION_RE.match(
        _text(block)
    )

    if not match:
        return None

    return int(
        match.group(1)
    )


def _question_numbers(text):
    """
    Extract explicit references such as:

        Questions 1-2
        Questions 1 through 2
        Questions 1 to 2
        Questions 1 and 2
        Question 3
    """

    text = str(
        text or ""
    )

    match = QUESTION_RANGE_RE.search(
        text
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

    match = QUESTION_LIST_RE.search(
        text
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

    match = SINGLE_QUESTION_RE.search(
        text
    )

    if match:
        return [
            int(
                match.group(1)
            )
        ]

    return []


def _content_block(
    block,
    *,
    omit_inline_images=None,
):
    """
    Extractor block -> canonical V3 ContentBlock.

    Preserve source presentation metadata so later
    renderers can reproduce the Word document as closely
    as Canvas allows.
    """

    block_type = (
        block.get("type")
        or "paragraph"
    )

    # =====================================================
    # HEADING
    # =====================================================

    if block_type == "heading":

        return ContentBlock(
            kind="heading",
            text=_text(block),
            level=block.get(
                "level"
            ),
            metadata={
                "source_index": (
                    block.get(
                        "source_index"
                    )
                    if block.get(
                        "source_index"
                    )
                    is not None
                    else block.get(
                        "index"
                    )
                ),

                # Preserve Word structural and run-level
                # formatting for DSL validation and
                # Canvas rich-content rendering.
                "source_style": block.get(
                    "style",
                    "",
                ),

                # Preserve effective Word paragraph
                # alignment for Canvas rendering.
                "alignment": block.get(
                    "alignment"
                ),

                "runs": list(
                    block.get(
                        "runs",
                        [],
                    )
                    or []
                ),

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

                "is_list_item": bool(
                    block.get(
                        "is_list_item",
                        False,
                    )
                ),

                "list_level": block.get(
                    "list_level"
                ),

                "num_id": block.get(
                    "num_id"
                ),

                "list_format": block.get(
                    "list_format"
                ),

                "list_marker": block.get(
                    "list_marker"
                ),
            },
        )

    # =====================================================
    # PARAGRAPH
    # =====================================================

    if block_type == "paragraph":

        return ContentBlock(
            kind="paragraph",
            text=_text(block),
            metadata={
                "source_index": (
                    block.get(
                        "source_index"
                    )
                    if block.get(
                        "source_index"
                    )
                    is not None
                    else block.get(
                        "index"
                    )
                ),

                # Preserve Word structural and run-level
                # formatting for DSL validation and
                # Canvas rich-content rendering.
                "source_style": block.get(
                    "style",
                    "",
                ),

                # Preserve effective Word paragraph
                # alignment for Canvas rendering.
                "alignment": block.get(
                    "alignment"
                ),

                "runs": list(
                    block.get(
                        "runs",
                        [],
                    )
                    or []
                ),

                "hyperlinks": list(
                    block.get(
                        "hyperlinks",
                        [],
                    )
                    or []
                ),

                "inline_content": [
                    dict(part)
                    if isinstance(
                        part,
                        dict,
                    )
                    else part
                    for part in (
                        block.get(
                            "inline_content",
                            [],
                        )
                        or []
                    )
                    if not (
                        isinstance(
                            part,
                            dict,
                        )
                        and part.get(
                            "kind"
                        )
                        == "image"
                        and (
                            block.get(
                                "index"
                            ),
                            part.get(
                                "asset_id"
                            ),
                        )
                        in (
                            omit_inline_images
                            or set()
                        )
                    )
                ],

                "is_list_item": bool(
                    block.get(
                        "is_list_item",
                        False,
                    )
                ),

                "list_level": block.get(
                    "list_level"
                ),

                "num_id": block.get(
                    "num_id"
                ),

                "list_format": block.get(
                    "list_format"
                ),

                "list_marker": block.get(
                    "list_marker"
                ),
            },
        )

    # =====================================================
    # IMAGE
    # =====================================================

    if block_type == "image":

        return ContentBlock(
            kind="image",

            asset_id=block.get(
                "id"
            ),

            filename=block.get(
                "filename"
            ),

            alt_text=block.get(
                "alt_text",
                "",
            ),

            title=block.get(
                "title",
                "",
            ),

            metadata={
                "source_index": block.get(
                    "index"
                ),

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

                # -----------------------------------------
                # INTRINSIC IMAGE / SOURCE INTEGRITY
                # -----------------------------------------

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

                # Preserve recoverable grouped-drawing
                # review state through the canonical V3
                # ContentBlock boundary.
                "requires_review": bool(
                    block.get(
                        "requires_review",
                        False,
                    )
                ),

                "review_reason": block.get(
                    "review_reason"
                ),

                "requires_render": bool(
                    block.get(
                        "requires_render",
                        False,
                    )
                ),

                "alignment": block.get(
                    "alignment",
                    "left",
                ),
            },
        )

    # =====================================================
    # TABLE
    # =====================================================

    if block_type == "table":

        return ContentBlock(
            kind="table",

            rows=block.get(
                "rows",
                [],
            ),

            html=block.get(
                "html",
                "",
            ),

            metadata={
                "source_index": block.get(
                    "index"
                ),

                # Preserve rich Word table presentation
                # metadata for Canvas rendering while the
                # existing rows field remains available to
                # parsers and older callers.
                "rich_rows": block.get(
                    "rich_rows",
                    [],
                ),

                "table_alignment": block.get(
                    "table_alignment"
                ),

                "width_twips": block.get(
                    "width_twips"
                ),

                "width_inches": block.get(
                    "width_inches"
                ),
            },
        )

    # =====================================================
    # MATH
    # =====================================================

    if block_type == "math":

        return ContentBlock(
            kind="math",

            latex=block.get(
                "latex",
                "",
            ),

            metadata={
                "source_index": block.get(
                    "index"
                ),

                # Preserve the alignment of the Word
                # paragraph containing this equation.
                "alignment": block.get(
                    "alignment"
                ),
            },
        )

    # =====================================================
    # FALLBACK
    # =====================================================

    return ContentBlock(
        kind="paragraph",

        text=_text(
            block
        ),

        metadata={
            "source_type": (
                block_type
            ),

            "source_index": block.get(
                "index"
            ),
        },
    )

def _is_document_content_boundary(
    block,
):
    """
    Return True when a source block clearly marks the
    beginning of ordinary instructional/document content
    rather than continuation of the current question.

    This is intentionally conservative.

    Examples:

        Step 4: ...
        Objective 2: ...
        Directions
        Figure 3
        Table 1...
        Long description

    These structures belong to normal document flow and
    should not be swallowed into the previous question.
    """

    block_type = (
        block.get(
            "type"
        )
    )

    text = (
        _text(
            block
        )
        .strip()
    )

    if not text:
        return False

    lower = (
        text.lower()
    )

    # -----------------------------------------------------
    # STRUCTURAL HEADINGS
    # -----------------------------------------------------

    if block_type == "heading":

        if re.match(
            r"^step\s+\d+\s*:",
            text,
            re.IGNORECASE,
        ):
            return True

        if re.match(
            r"^objective\s+\d+\s*:",
            text,
            re.IGNORECASE,
        ):
            return True

        if re.match(
            r"^figure\s+\d+\s*$",
            text,
            re.IGNORECASE,
        ):
            return True

        if re.match(
            r"^table\s+\d+",
            text,
            re.IGNORECASE,
        ):
            return True

        if lower == "directions":
            return True

        if lower == "long description":
            return True

    # -----------------------------------------------------
    # SAME STRUCTURES MAY ARRIVE AS PARAGRAPHS
    # -----------------------------------------------------

    if re.match(
        r"^step\s+\d+\s*:",
        text,
        re.IGNORECASE,
    ):
        return True

    if re.match(
        r"^objective\s+\d+\s*:",
        text,
        re.IGNORECASE,
    ):
        return True

    if re.match(
        r"^figure\s+\d+\s*$",
        text,
        re.IGNORECASE,
    ):
        return True

    if re.match(
        r"^table\s+\d+(?:\.|\s|$)",
        text,
        re.IGNORECASE,
    ):
        return True

    if lower == "directions":
        return True

    if lower == "long description":
        return True

    return False

def _has_content(blocks):
    for block in blocks:

        if block.kind in {
            "image",
            "table",
            "math",
        }:
            return True

        if str(
            block.text
            or block.html
            or block.latex
            or ""
        ).strip():
            return True

    return False


def _has_rich_content(blocks):
    return any(
        block.kind in {
            "image",
            "table",
            "math",
        }
        for block in blocks
    )


def _question_id(number):
    return (
        f"question_{number}"
    )


# =========================================================
# QUESTION SOURCE SPANS
# =========================================================

def _question_starts(
    blocks,
    parsed=None,
):
    """
    Return ordered:

[
    (
        block_index,
        question_number,
        source_index,
    ),
    ...
]

    Supports both:

        Question 7

    and source-declared numbered questions:

        Questions 1 through 6...
        1. Question prompt
        2. Question prompt
    """

    starts = []

        # =====================================================
    # QUESTION OCCURRENCE IDENTITY
    # =====================================================
    #
    # Source numbering may restart in later document
    # sections:
    #
    #     Q1 Q2 Q3 ... Q8
    #     Q1 Q2 Q3 ... Q7
    #     Q1 Q2 Q3
    #
    # Track every parsed occurrence independently so a
    # source question number is not treated as a globally
    # unique identity.
    # =====================================================

    parsed_indexes_by_number = {}

    if parsed is not None:

        for source_index, question in enumerate(
            parsed.get(
                "questions",
                [],
            )
        ):

            number = question.get(
                "number"
            )

            if number is None:
                continue

            parsed_indexes_by_number.setdefault(
                number,
                [],
            ).append(
                source_index
            )

    occurrence_cursor = {
        number: 0
        for number
        in parsed_indexes_by_number
    }

    def question_occurrence(
        number,
    ):

        indexes = (
            parsed_indexes_by_number.get(
                number,
                [],
            )
        )

        cursor = occurrence_cursor.get(
            number,
            0,
        )

        if cursor >= len(
            indexes
        ):
            return None

        source_index = indexes[
            cursor
        ]

        occurrence_cursor[
            number
        ] = cursor + 1

        return source_index

    parsed_numbers = set()

    if parsed is not None:

        parsed_numbers = {
            question.get(
                "number"
            )
            for question in parsed.get(
                "questions",
                [],
            )
            if question.get(
                "number"
            )
            is not None
        }

    declared_question_numbers = set()

    for index, block in enumerate(
        blocks
    ):

        text = _text(
            block
        )

        # ---------------------------------------------
        # EXPLICIT QUESTION N MARKER
        # ---------------------------------------------

        number = _question_marker(
            block
        )

        if number is not None:

            source_index = (
                question_occurrence(
                    number
                )
            )

            starts.append(
                (
                    index,
                    number,
                    source_index,
                )
            )

            continue

        # ---------------------------------------------
        # QUESTION DECLARATION
        # ---------------------------------------------
        #
        # Curriculum may introduce upcoming questions
        # using either a range:
        #
        #     answer questions 3 through 6
        #
        # or a single explicit question:
        #
        #     use Figures A, B, and C to answer
        #     Question 1
        #
        # A single reference is accepted only when the
        # surrounding text clearly instructs the learner
        # to answer that question. This avoids treating
        # retrospective references such as:
        #
        #     As you calculated in Question 1...
        #
        # as new question declarations.
        # ---------------------------------------------

        referenced = _question_numbers(
            text
        )

        if len(
            referenced
        ) >= 2:

            declared_question_numbers.update(
                referenced
            )

        elif len(
            referenced
        ) == 1:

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
                    referenced
                )

        # ---------------------------------------------
        # NUMBERED QUESTION
        # ---------------------------------------------

        numbered_match = re.match(
            r"^\s*(\d+)\.\s+(.+)$",
            text,
            re.DOTALL,
        )

        interaction_prefixed_match = None

        # ---------------------------------------------
        # INTERACTION-PREFIXED NUMBERED QUESTION
        # ---------------------------------------------
        #
        # Keep this synchronized with parser.py.
        #
        # Some curriculum DSL documents place an explicit
        # interaction marker before the numbered prompt:
        #
        #     [File Upload] 15. Submit your completed file.
        #
        # The parser recognizes this as Question 15. The
        # canonical builder must recognize the same physical
        # source block so the question is emitted in source
        # order rather than falling to the late-question
        # fallback.

        if numbered_match is None:

            interaction_prefixed_match = re.match(
                r"^\s*"
                r"\[\s*"
                r"File\s+Upload"
                r"\s*\]"
                r"\s*"
                r"(\d+)\.\s+"
                r"(.+)$",
                text,
                re.IGNORECASE
                | re.DOTALL,
            )

            if interaction_prefixed_match:

                numbered_match = re.match(
                    r"^\s*(\d+)\.\s+(.+)$",
                    (
                        interaction_prefixed_match.group(1)
                        + ". "
                        + interaction_prefixed_match.group(2).strip()
                    ),
                    re.DOTALL,
                )

        # ---------------------------------------------
        # EMBEDDED NUMBERED QUESTION
        # ---------------------------------------------
        #
        # Keep this synchronized with parser.py.
        #
        # Word may store instructional text and the first
        # numbered question in the SAME paragraph:
        #
        #     Use Figure 3 to answer questions 1 through 3.
        #
        #     1. Based on Figure 3, which statements...
        #
        # The parser already recognizes this structure.
        # The builder must recognize the same physical
        # question start so occurrence identity does not
        # shift when source numbering restarts later.
        # ---------------------------------------------

        if numbered_match is None:

            embedded_match = re.match(
                r"^(.*?)\n+\s*(\d+)\.\s+(.+)$",
                text,
                re.DOTALL,
            )

            if embedded_match:

                embedded_number = int(
                    embedded_match.group(
                        2
                    )
                )

                if (
                    embedded_number
                    in declared_question_numbers
                ):

                    numbered_match = re.match(
                        r"^\s*(\d+)\.\s+(.+)$",
                        (
                            f"{embedded_match.group(2)}. "
                            f"{embedded_match.group(3).strip()}"
                        ),
                        re.DOTALL,
                    )

        if not numbered_match:
            continue

        numbered_number = int(
            numbered_match.group(
                1
            )
        )

        # ---------------------------------------------
        # STRUCTURAL NUMBERED QUESTION
        # ---------------------------------------------
        #
        # Some real curriculum documents contain a
        # numbered question without a preceding declaration
        # such as "Answer Questions 1 through 6."
        #
        # A numbered non-list paragraph followed by a Word
        # list item is strong evidence of a selected-response
        # question:
        #
        #     1. Which figure shows...?
        #     Figure A
        #     Figure B
        #     Figure C [*]
        #
        # Keep this rule synchronized with parser.py so the
        # parser and rich-document builder agree about where
        # questions begin.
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

        is_declared_numbered_question = (
            numbered_number
            in declared_question_numbers
        )

        if not (
            is_declared_numbered_question
            or is_structural_numbered_question
            or interaction_prefixed_match
            is not None
        ):
            continue

        if (
            parsed_numbers
            and numbered_number
            not in parsed_numbers
        ):
            continue

        source_index = (
            question_occurrence(
                numbered_number
            )
        )

        starts.append(
            (
                index,
                numbered_number,
                source_index,
            )
        )

    return starts


def _is_shared_content_boundary(
    block,
    known_stimulus_numbers,
):
    """
    Determine whether a block clearly starts shared
    instructional content for future questions.

    This prevents:

        Q2 feedback
        Data table for Questions 3-4
        TABLE

    from all becoming part of Q2's source span.
    """

    block_type = block.get(
        "type"
    )

    text = _text(
        block
    )

    referenced = _question_numbers(
        text
    )

    if (
        referenced
        and any(
            number
            in known_stimulus_numbers
            for number
            in referenced
        )
    ):
        return True

    return False
def _is_feedback_marker(
    block,
):
    """
    Return True when a source block explicitly begins
    a feedback region.
    """

    text = _text(
        block
    ).strip()

    return bool(
        re.match(
            r"^(?:Feedback|Explanation|Rationale)"
            r"(?:[ \\t]*:[ \\t]*|[ \\t]*\\n|[ \\t]*$)",
            text,
            re.IGNORECASE,
        )
    )


def _is_answer_choice_block(
    block,
):
    """
    Detect source blocks that structurally represent
    answer choices.

    Supports both literal A./B./C. choices and Word
    automatic-list choices preserved by the extractor.
    """

    text = _text(
        block
    ).strip()

    if block.get(
        "is_list_item",
        False,
    ):
        return True

    return bool(
        re.match(
            r"^[A-Z][\.\)]\s+.+$",
            text,
            re.IGNORECASE,
        )
    )


def _is_strong_question_exit(
    block,
):
    """
    Detect positive evidence that the current question
    has ended and ordinary document flow has resumed.

    Rich content alone is intentionally NOT a boundary.

    High-level Word headings are also strong document
    section boundaries. Lower-level headings remain
    eligible for question feedback/content because real
    curriculum uses them for feedback explanations.
    """

    text = _text(
        block
    ).strip()

    if not text:
        return False

    # -----------------------------------------------------
    # HIGH-LEVEL WORD SECTION HEADING
    # -----------------------------------------------------
    #
    # A Heading 1/2/3 after question content represents a
    # strong transition back to ordinary document flow.
    #
    # Do not treat Heading 4+ as an automatic exit:
    # feedback explanations and other question-owned
    # content may legitimately use those lower levels.

    if block.get(
        "type"
    ) == "heading":

        style = str(
            block.get(
                "style",
                "",
            )
            or ""
        ).strip()

        heading_match = re.match(
            r"^Heading\s+([1-3])$",
            style,
            re.IGNORECASE,
        )

        if heading_match:
            return True

    # -----------------------------------------------------
    # EXPLICIT DOCUMENT TRANSITIONS
    # -----------------------------------------------------

    return bool(
        re.match(
            r"^(?:"
            r"Objective\s+\d+\b|"
            r"Step\s+\d+\s*:|"
            r"Directions\s*$"
            r")",
            text,
            re.IGNORECASE,
        )
    )


def _question_spans(
    blocks,
    parsed,
):
    """
    Identify raw source blocks belonging to each parsed
    question.

    Critical V3 rule:

        A question does NOT automatically own everything
        until the next Question N marker.

    Real curriculum frequently contains:

        Question 7
        <question prompt>

        <warning>

        Step 4
        <instructional content>

        Figure 3

        Question 8

    Only the actual Question 7 material should be consumed
    by Question 7.

    Ordinary instructional content must remain available
    to the ordered source walk so it can become Text Block
    content.
    """

    starts = (
        _question_starts(
            blocks,
            parsed=parsed,
        )
    )

    consumed = {}

    # =====================================================
    # KNOWN SHARED-CONTENT QUESTION NUMBERS
    # =====================================================

    stimulus_numbers = set()

    for stimulus in parsed.get(
        "stimuli",
        [],
    ):

        for number in stimulus.get(
            "question_numbers",
            [],
        ):

            stimulus_numbers.add(
                number
            )

    # =====================================================
    # EACH QUESTION
    # =====================================================

    for position, (
        start_index,
        question_number,
        source_index,
    ) in enumerate(
        starts
    ):

        # -------------------------------------------------
        # DEFAULT END = NEXT QUESTION
        # -------------------------------------------------

        if (
            position + 1
            < len(starts)
        ):

            next_question_index = (
                starts[
                    position + 1
                ][0]
            )

        else:

            next_question_index = (
                len(
                    blocks
                )
            )

        end_index = (
            next_question_index
        )

        # -------------------------------------------------
        # QUESTION SOURCE STATE
        # -------------------------------------------------
        #
        # Rich content must be interpreted in context.
        #
        # An image following an answer choice is part of
        # that choice. An image/table/math encountered after
        # Feedback: belongs to feedback.
        #
        # Rich content by itself is therefore not enough
        # evidence that a question has ended.
        # -------------------------------------------------

        source_state = "question"

        # Track whether this feedback region uses Word
        # Heading 5 styling.
        #
        # Existing curriculum may style:
        #
        #     Feedback:
        #     Answer: ...
        #     explanation...
        #
        # entirely as Heading 5, followed by ordinary
        # closing/instructional prose. The parser already
        # treats the first unrelated normal paragraph as
        # the return to document flow. Question source-span
        # ownership must make the same decision.
        feedback_uses_heading_style = False

        # -------------------------------------------------
        # SEARCH FOR EARLIER DOCUMENT BOUNDARY
        # -------------------------------------------------

        for index in range(
            start_index + 1,
            next_question_index,
        ):

            candidate = (
                blocks[
                    index
                ]
            )

            candidate_type = (
                candidate.get(
                    "type"
                )
            )

            # ---------------------------------------------
            # NEXT SOURCE BLOCK
            # ---------------------------------------------

            next_block = None

            if (
                index + 1
                < next_question_index
            ):

                next_block = (
                    blocks[
                        index + 1
                    ]
                )

            next_is_strong_exit = bool(
                next_block is not None
                and _is_strong_question_exit(
                    next_block
                )
            )

            # ---------------------------------------------
            # STRONG SOURCE-SEPARATION FEEDBACK BOUNDARY
            # ---------------------------------------------
            #
            # Keep the rich-document source span aligned
            # with parser feedback ownership.
            #
            # Word may separate the final feedback
            # explanation from closing document prose using
            # two or more truly blank paragraphs:
            #
            #     feedback explanation
            #     <blank>
            #     <blank>
            #     closing narrative
            #
            # A single blank paragraph remains valid inside
            # feedback. Once Feedback has been established,
            # 2+ blank source paragraphs return subsequent
            # prose to ordinary document flow.

            blank_paragraphs_before = int(
                candidate.get(
                    "blank_paragraphs_before",
                    0,
                )
                or 0
            )

            if (
                source_state
                == "feedback"
                and candidate_type
                == "paragraph"
                and blank_paragraphs_before
                >= 2
            ):

                end_index = (
                    index
                )

                break

            # ---------------------------------------------
            # FEEDBACK → DOCUMENT TRANSITION
            # ---------------------------------------------
            #
            # A normal paragraph immediately before a
            # strong section boundary belongs to ordinary
            # document flow rather than to the preceding
            # question's feedback.
            #
            # Example:
            #
            #   feedback explanation
            #   Now that you have considered...
            #   Step 2: ...
            #
            # Keep both the transition paragraph and the
            # following section outside the question.
            # ---------------------------------------------

            if (
                source_state
                == "feedback"
                and candidate_type
                == "paragraph"
                and next_is_strong_exit
            ):

                end_index = (
                    index
                )

                break

            # ---------------------------------------------
            # HEADING-STYLED FEEDBACK → DOCUMENT FLOW
            # ---------------------------------------------
            #
            # Keep source-span ownership synchronized with
            # parser.py.
            #
            # Some curriculum styles the entire feedback
            # region as Heading 5 and then returns to Normal
            # style for closing/instructional prose.
            #
            # Preserve normal paragraphs inside feedback
            # only when they are structurally tied to rich
            # feedback media:
            #
            #   normal paragraph -> rich media
            #
            # or:
            #
            #   rich media -> normal paragraph
            #              -> Heading 5 feedback
            #
            # Otherwise the first Normal paragraph after an
            # established Heading-5 feedback region returns
            # to ordinary document flow.

            candidate_style = str(
                candidate.get(
                    "style"
                )
                or ""
            ).strip()

            candidate_is_heading_5 = bool(
                candidate_type == "heading"
                and re.match(
                    r"^Heading\s+5$",
                    candidate_style,
                    re.IGNORECASE,
                )
            )

            previous_block = (
                blocks[
                    index - 1
                ]
                if index - 1
                >= start_index
                else None
            )

            previous_is_rich_media = bool(
                previous_block is not None
                and previous_block.get(
                    "type"
                )
                in {
                    "image",
                    "table",
                    "math",
                }
            )

            next_is_rich_media = bool(
                next_block is not None
                and next_block.get(
                    "type"
                )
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
                and next_block.get(
                    "type"
                )
                == "heading"
                and re.match(
                    r"^Heading\s+5$",
                    next_style,
                    re.IGNORECASE,
                )
            )

            paragraph_continues_feedback = bool(
                candidate_type == "paragraph"
                and (
                    next_is_rich_media
                    or (
                        previous_is_rich_media
                        and next_is_heading_5
                    )
                )
            )

            if (
                source_state
                == "feedback"
                and feedback_uses_heading_style
                and candidate_type
                == "paragraph"
                and not paragraph_continues_feedback
            ):

                end_index = (
                    index
                )

                break

            if (
                source_state
                == "feedback"
                and candidate_is_heading_5
            ):

                feedback_uses_heading_style = True

            # ---------------------------------------------
            # FEEDBACK STATE
            # ---------------------------------------------

            if _is_feedback_marker(
                candidate
            ):

                source_state = "feedback"

                # The Feedback marker itself does not prove
                # that the feedback BODY uses Heading 5.
                #
                # Two real source patterns exist:
                #
                #   Feedback        Heading 5
                #   Answer/body     Normal
                #
                # and:
                #
                #   Feedback        Heading 5
                #   Answer/body     Heading 5
                #   explanation    Heading 5
                #
                # Establish heading-styled feedback only
                # from subsequent feedback content.

                feedback_uses_heading_style = False

                continue

            # ---------------------------------------------
            # ANSWER-CHOICE STATE
            # ---------------------------------------------

            if (
                source_state
                != "feedback"
                and _is_answer_choice_block(
                    candidate
                )
            ):

                source_state = "choice"
                continue

            # ---------------------------------------------
            # SHARED CONTENT FOR FUTURE QUESTIONS
            # ---------------------------------------------

            if _is_shared_content_boundary(
                candidate,
                stimulus_numbers,
            ):

                referenced = (
                    _question_numbers(
                        _text(
                            candidate
                        )
                    )
                )

                if any(
                    number
                    > question_number
                    for number
                    in referenced
                ):

                    end_index = (
                        index
                    )

                    break

            # ---------------------------------------------
            # ORDINARY DOCUMENT STRUCTURE
            # ---------------------------------------------

            if (
                source_state
                == "feedback"
                and _is_strong_question_exit(
                    candidate
                )
            ):

                end_index = (
                    index
                )

                break

            if (
                source_state
                != "feedback"
                and _is_document_content_boundary(
                    candidate
                )
            ):

                end_index = (
                    index
                )

                break

            # ---------------------------------------------
            # UNCONSUMED RICH CONTENT
            # ---------------------------------------------
            #
            # Rich content that was not explicitly
            # classified as shared stimulus content should
            # remain in normal document flow.
            #
            # This prevents a small warning image after a
            # question from becoming part of the question.
            # ---------------------------------------------


            if candidate_type in {
                "image",
                "table",
                "math",
            }:
                # -----------------------------------------
                # QUESTION-OWNED RICH CONTENT
                # -----------------------------------------
                #
                # Rich content following an answer choice
                # belongs to that choice/question.
                #
                # Once Feedback: has started, rich content
                # belongs to General Feedback.
                # -----------------------------------------

                if source_state in {
                    "choice",
                    "feedback",
                }:
                    continue

                candidate_text = (
                    _text(
                        candidate
                    )
                )

                candidate_refs = (
                    _question_numbers(
                        candidate_text
                    )
                )

                if not candidate_refs:

                    # =====================================
                    # PRESERVE ADJACENT DOCUMENT TEXT
                    # =====================================
                    #
                    # Real curriculum often represents a
                    # visual callout as:
                    #
                    #     warning/instruction paragraph
                    #     image
                    #     next section heading
                    #
                    # If the image is ordinary document
                    # content rather than question content,
                    # the immediately preceding paragraph
                    # may belong with that image instead of
                    # with the question.
                    #
                    # Only move ONE preceding paragraph,
                    # and only when doing so cannot remove
                    # the first actual question-content
                    # block.
                    # =====================================

                    boundary_index = (
                        index
                    )

                    previous_index = (
                        index - 1
                    )

                    if (
                        previous_index
                        > start_index
                    ):

                        previous = (
                            blocks[
                                previous_index
                            ]
                        )

                        previous_type = (
                            previous.get(
                                "type"
                            )
                        )

                        previous_text = (
                            _text(
                                previous
                            )
                        )

                        if (
                            previous_type
                            == "paragraph"
                            and previous_text
                            and _question_marker(
                                previous
                            )
                            is None
                        ):

                            # Do not move a paragraph that
                            # looks like the actual numbered
                            # question prompt.
                            #
                            # Examples:
                            #
                            #   7. What is...
                            #   12) Calculate...
                            #
                            # Those remain part of the
                            # question.

                            numbered_prompt = (
                                re.match(
                                    r"^\s*\d+\s*[\.\)]",
                                    previous_text,
                                )
                            )

                            if not numbered_prompt:

                                boundary_index = (
                                    previous_index
                                )

                    end_index = (
                        boundary_index
                    )

                    break

        # -------------------------------------------------
        # MARK ONLY THE TRUE QUESTION SOURCE SPAN
        # -------------------------------------------------

        for index in range(
            start_index,
            end_index,
        ):

            consumed[
                index
            ] = (
                source_index
            )

    # =====================================================
    # EXPLICIT PARSED FEEDBACK OWNERSHIP
    # =====================================================
    #
    # Question-span boundaries are intentionally
    # conservative so normal instructional content is not
    # swallowed by the preceding question.
    #
    # The parser, however, may have stronger evidence:
    #
    #     feedback_parts = [
    #         {"source_index": 228, ...},
    #         {"source_index": 229, ...},
    #     ]
    #
    # Those exact source blocks are already known to belong
    # to the question and must not leak back into the
    # ordinary document stream as standalone Text Blocks.

    block_positions_by_source_index = {}

    for block_position, block in enumerate(
        blocks
    ):

        block_source_index = block.get(
            "index"
        )

        if block_source_index is None:
            continue

        block_positions_by_source_index.setdefault(
            block_source_index,
            [],
        ).append(
            block_position
        )

    for parsed_source_index, question in enumerate(
        parsed.get(
            "questions",
            [],
        )
    ):

        for feedback_part in (
            question.get(
                "feedback_parts",
                [],
            )
            or []
        ):

            if not isinstance(
                feedback_part,
                dict,
            ):
                continue

            feedback_source_index = (
                feedback_part.get(
                    "source_index"
                )
            )

            if feedback_source_index is None:
                continue

            for block_position in (
                block_positions_by_source_index.get(
                    feedback_source_index,
                    [],
                )
            ):

                consumed[
                    block_position
                ] = (
                    parsed_source_index
                )

    return consumed


# =========================================================
# V2 STIMULUS ASSOCIATIONS
# =========================================================

def _stimulus_maps(parsed):
    stimuli_by_id = {}

    stimulus_for_question = {}

    for stimulus in parsed.get(
        "stimuli",
        [],
    ):

        stimulus_id = (
            stimulus.get(
                "id"
            )
        )

        if not stimulus_id:
            continue

        stimuli_by_id[
            stimulus_id
        ] = stimulus

        for number in stimulus.get(
            "question_numbers",
            [],
        ):

            stimulus_for_question[
                number
            ] = stimulus_id

    return (
        stimuli_by_id,
        stimulus_for_question,
    )


# =========================================================
# DOCUMENT ITEMS
# =========================================================

def _make_question(question):
    number = question.get(
        "number"
    )

    export_number = question.get(
        "export_number"
    )

    identity_number = (
        export_number
        if export_number is not None
        else number
    )

    return DocumentItem(
        id=_question_id(
            identity_number
        ),
        type="question",
        title=(
            question.get(
                "title"
            )
            or f"Question {number}"
        ),
        question=question,
        metadata={
            "parent_stimulus": (
                question.get(
                    "parent_stimulus"
                )
            ),
        },
    )


def _normalize_figure_caption_order(
    blocks,
):
    """
    Return canonical content with proven Word figure
    caption/image pairs placed in Canvas reading order.

    Word may expose:

        Figure N heading
        Figure N. caption paragraph
        IMAGE
        long-description link

    when the caption paragraph and standalone image share
    the same source occurrence.

    Canvas reading order should instead be:

        Figure N heading
        IMAGE
        Figure N. caption paragraph
        long-description link

    Only an immediately adjacent caption/image pair with
    the same source index is reordered.
    """

    blocks = list(
        blocks
        or []
    )

    normalized = []

    index = 0

    while index < len(
        blocks
    ):

        current = blocks[
            index
        ]

        following = (
            blocks[index + 1]
            if index + 1 < len(blocks)
            else None
        )

        current_metadata = (
            getattr(
                current,
                "metadata",
                {},
            )
            or {}
        )

        following_metadata = (
            getattr(
                following,
                "metadata",
                {},
            )
            or {}
            if following is not None
            else {}
        )

        current_text = str(
            getattr(
                current,
                "text",
                "",
            )
            or ""
        ).strip()

        current_style = str(
            current_metadata.get(
                "source_style",
                "",
            )
            or ""
        ).strip().lower()

        is_figure_caption = (
            getattr(
                current,
                "kind",
                None,
            )
            == "paragraph"
            and bool(
                re.match(
                    r"^figure\s+\d+\s*\.",
                    current_text,
                    re.IGNORECASE,
                )
            )
        )

        following_is_image = (
            following is not None
            and getattr(
                following,
                "kind",
                None,
            )
            == "image"
        )

        same_source = (
            current_metadata.get(
                "source_index"
            )
            is not None
            and current_metadata.get(
                "source_index"
            )
            == following_metadata.get(
                "source_index"
            )
        )

        # Subtitle is supporting Word-format evidence.
        # The Figure N. text pattern + same source index +
        # adjacent standalone image are the structural
        # requirements.
        if (
            is_figure_caption
            and following_is_image
            and same_source
        ):

            normalized.append(
                following
            )

            normalized.append(
                current
            )

            index += 2
            continue

        normalized.append(
            current
        )

        index += 1

    return normalized


def _is_procedural_section_start(
    section,
):
    """
    Return True when a canonical instructional section
    clearly begins procedural/activity content rather than
    introductory/background material.

    This intentionally uses structural wording only as a
    secondary signal after the major Heading 2 split.
    """

    if not section:
        return False

    first = section[0]

    if getattr(
        first,
        "kind",
        None,
    ) != "heading":
        return False

    text = str(
        getattr(
            first,
            "text",
            "",
        )
        or ""
    ).strip()

    return bool(
        re.match(
            r"^(?:"
            r"experimental\s+procedures?"
            r"|procedures?"
            r"|instructions?"
            r"|step\s+\d+\s*:"
            r"|objective\s+\d+\s*:"
            r")",
            text,
            re.IGNORECASE,
        )
    )


def _is_objective_heading(
    block,
):
    """
    Return True when a canonical heading begins an
    explicit numbered Objective section.

    Supported source structures include:

        Mission Objective 1
        Objective 1: ...
        Objective 2 (LAB): ...

    Heading levels 1 and 2 are accepted because existing
    curriculum uses both for major Objective boundaries.

    This helper recognizes source structure only. It does
    not move, merge, split, or rewrite content.
    """

    if getattr(
        block,
        "kind",
        None,
    ) != "heading":
        return False

    metadata = (
        getattr(
            block,
            "metadata",
            {},
        )
        or {}
    )

    level = getattr(
        block,
        "level",
        None,
    )

    source_style = str(
        metadata.get(
            "source_style",
            "",
        )
        or ""
    ).strip().lower()

    is_major_heading = bool(
        level in {
            1,
            2,
        }
        or source_style
        in {
            "heading 1",
            "heading 2",
        }
    )

    if not is_major_heading:
        return False

    text = str(
        getattr(
            block,
            "text",
            "",
        )
        or ""
    ).strip()

    return bool(
        re.match(
            r"^(?:mission\s+)?objective\s+\d+\b",
            text,
            re.IGNORECASE,
        )
    )


def _split_opening_mission_context(
    sections,
):
    """
    Split opening mission/instructor context from the first
    Mission Objective when both currently occupy the same
    canonical section.

    Example:

        logo
        CPO Level
        greeting
        mission memo
        signature
        Heading 1: Mission Objective 1
        Heading 1: objective title
        ...

    becomes:

        opening context
        Mission Objective 1 instructional body

    This preserves the opening context for Canvas
    Instructions without swallowing the first objective.
    """

    sections = [
        list(section)
        for section in (
            sections
            or []
        )
        if section
    ]

    if not sections:
        return []

    first = sections[0]

    boundary = None

    for position, block in enumerate(
        first
    ):

        if _is_objective_heading(
            block
        ):

            boundary = position
            break

    # No Mission Objective in the opening section, or the
    # section itself already begins with Mission Objective.
    if (
        boundary is None
        or boundary == 0
    ):
        return sections

    before = first[
        :boundary
    ]

    objective = first[
        boundary:
    ]

    result = []

    if _has_content(
        before
    ):
        result.append(
            before
        )

    if _has_content(
        objective
    ):
        result.append(
            objective
        )

    result.extend(
        sections[1:]
    )

    return result


def _merge_opening_introduction_sections(
    sections,
):
    """
    Merge opening title/context sections into one
    introduction candidate until procedural/activity
    content begins.

    Example:

        Heading 1: How does pH affect...?
        Heading 2: Background
        background paragraphs
        Figure 1
        caption

        Heading 2: Experimental Procedures

    becomes:

        Introduction candidate:
            Heading 1 + Background content

        Instructional section:
            Experimental Procedures
    """

    sections = [
        list(section)
        for section in (
            sections
            or []
        )
        if section
    ]

    if not sections:
        return []

    first = sections[0]

    first_block = first[0]

    first_is_heading_one = (
        getattr(
            first_block,
            "kind",
            None,
        )
        == "heading"
        and (
            getattr(
                first_block,
                "level",
                None,
            )
            == 1
            or str(
                (
                    getattr(
                        first_block,
                        "metadata",
                        {},
                    )
                    or {}
                ).get(
                    "source_style",
                    "",
                )
                or ""
            ).strip().lower()
            == "heading 1"
        )
    )

    if not first_is_heading_one:
        return sections

    introduction = list(
        first
    )

    remaining = []

    for section in sections[1:]:

        if _is_procedural_section_start(
            section
        ):

            remaining.append(
                section
            )

            continue

        if remaining:

            remaining.append(
                section
            )

            continue

        introduction.extend(
            section
        )

    return [
        introduction,
        *remaining,
    ]


def _split_major_instructional_sections(
    blocks,
):
    """
    Split ordinary instructional content at major Word
    Heading 2 boundaries while preserving subordinate
    content inside its parent section.

    The opening content before the first Heading 2 section
    remains its own section.

    Examples:

        Heading 1: activity question
        Heading 2: Background
        paragraphs / figures

        Heading 2: Experimental Procedures
        overview

        Heading 2: Step 1
        subordinate content

        Heading 3: Figure 2
        image / caption

    becomes several coherent sections without splitting
    figures, captions, Heading 3 subsections, or ordinary
    paragraphs into separate Text Blocks.
    """

    blocks = list(
        blocks
        or []
    )

    if not blocks:
        return []

    sections = []
    current = []

    for block in blocks:

        metadata = (
            getattr(
                block,
                "metadata",
                {},
            )
            or {}
        )

        source_style = str(
            metadata.get(
                "source_style",
                "",
            )
            or ""
        ).strip().lower()

        is_major_heading = (
            getattr(
                block,
                "kind",
                None,
            )
            == "heading"
            and (
                getattr(
                    block,
                    "level",
                    None,
                )
                == 2
                or source_style
                == "heading 2"
            )
        )

        if (
            is_major_heading
            and current
        ):

            sections.append(
                current
            )

            current = []

        current.append(
            block
        )

    if current:

        sections.append(
            current
        )

    return [
        section
        for section in sections
        if _has_content(
            section
        )
    ]


def _make_text_block(
    blocks,
    index,
    requires_review=False,
    semantic_role=None,
):
    metadata = {
        "confidence": "high",
        "source": "document_order",
    }

    if semantic_role:

        metadata[
            "semantic_role"
        ] = semantic_role

    if requires_review:

        metadata[
            "requires_review"
        ] = True

        metadata[
            "review_reason"
        ] = (
            "Rich instructional content was "
            "preserved without automatically "
            "attaching it to a question."
        )

    return DocumentItem(
        id=f"text_block_{index}",
        type="text_block",
        content=_normalize_figure_caption_order(
            blocks
        ),
        metadata=metadata,
    )


def _normalize_visible_text(
    value,
):
    """
    Normalize rendered/source text for conservative
    duplicate-content comparisons.
    """

    value = str(
        value
        or ""
    )

    # Remove HTML markup from V2 rendered content.
    value = re.sub(
        r"<[^>]+>",
        " ",
        value,
    )

    # Normalize common HTML entities used by rendered
    # fallback content.
    value = (
        value
        .replace("&nbsp;", " ")
        .replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
    )

    value = re.sub(
        r"\s+",
        " ",
        value,
    )

    return value.strip()


def _document_contains_visible_text(
    document,
    value,
):
    """
    Return True when meaningful V2 fallback text is
    already represented in canonical document content.

    This prevents late fallback Stimuli from duplicating
    instructions that were successfully preserved during
    the ordered source walk.
    """

    target = _normalize_visible_text(
        value
    )

    if not target:
        return False

    for item in document.items:

        for block in (
            getattr(
                item,
                "content",
                [],
            )
            or []
        ):

            candidates = [
                getattr(
                    block,
                    "text",
                    "",
                ),
                getattr(
                    block,
                    "html",
                    "",
                ),
            ]

            for candidate in candidates:

                normalized = (
                    _normalize_visible_text(
                        candidate
                    )
                )

                if (
                    normalized
                    and (
                        target == normalized
                        or target in normalized
                        or normalized in target
                    )
                ):
                    return True

    return False


def _stimulus_has_meaningful_content(
    content,
):
    """
    Return True when canonical stimulus content contains
    visible text or meaningful rich media.

    Blank V2 fallback paragraphs do not count.
    """

    for block in (
        content
        or []
    ):

        kind = getattr(
            block,
            "kind",
            None,
        )

        if kind in {
            "image",
            "table",
            "math",
        }:
            return True

        text = str(
            getattr(
                block,
                "text",
                "",
            )
            or ""
        ).strip()

        if text:
            return True

        html_value = str(
            getattr(
                block,
                "html",
                "",
            )
            or ""
        ).strip()

        if html_value:
            return True

    return False


def _make_stimulus(
    stimulus,
    content,
    child_question_ids=None,
):
    numbers = stimulus.get(
        "question_numbers",
        [],
    )

    return DocumentItem(
        id=stimulus["id"],
        type="stimulus",
        title=(
            stimulus.get(
                "title"
            )
            or "Shared content"
        ),
        content=_normalize_figure_caption_order(
            content
        ),
        child_question_ids=list(
            child_question_ids
            or []
        ),
        metadata={
            "confidence": "high",
            "source": (
                "explicit_or_v2_association"
            ),
            "question_numbers": (
                numbers
            ),
        },
    )


# =========================================================
# CONTENT CLASSIFICATION
# =========================================================

def _content_question_references(
    content_blocks,
):
    """
    Look for explicit question references in canonical
    content blocks.
    """

    numbers = []

    for block in content_blocks:

        if block.kind not in {
            "paragraph",
            "heading",
        }:
            continue

        for number in _question_numbers(
            block.text
        ):

            if number not in numbers:
                numbers.append(
                    number
                )

    return numbers

# =========================================================
# STIMULUS SECTION START
# =========================================================

def _stimulus_section_start(
    pending_content,
    reference_index,
):
    """
    Recover the nearest Step heading that introduces the
    shared-question context.

    If no reliable Step heading exists, preserve the
    original explicit-reference boundary.
    """

    if (
        reference_index is None
        or reference_index <= 0
    ):
        return reference_index

    # -----------------------------------------------------
    # ADJACENT DIRECTIONS HEADING
    # -----------------------------------------------------
    #
    # A Word document commonly introduces shared-question
    # content as:
    #
    #     Directions
    #     Complete questions 8 and 9.
    #
    # The Directions heading belongs to the same Canvas
    # Stimulus. Leaving it behind would create a useless
    # one-line Text Block immediately before the Stimulus.
    #
    # Keep this deliberately local: only the immediately
    # preceding meaningful block may be absorbed.

    previous_index = (
        reference_index - 1
    )

    while previous_index >= 0:

        previous = (
            pending_content[
                previous_index
            ]
        )

        previous_text = str(
            previous.text
            or ""
        ).strip()

        if not previous_text:

            previous_index -= 1
            continue

        if (
            getattr(
                previous,
                "kind",
                None,
            )
            == "heading"
            and previous_text.lower()
            == "directions"
        ):

            return previous_index

        break

    for index in range(
        reference_index - 1,
        -1,
        -1,
    ):

        block = pending_content[
            index
        ]

        text = str(
            block.text
            or ""
        ).strip()

        if not text:
            continue

        if re.match(
            r"^Step\s+\d+\s*:",
            text,
            re.IGNORECASE,
        ):

            return index

    return reference_index


def _referenced_structural_numbers(
    blocks,
):
    """
    Recover explicitly referenced numbered Tables/Figures
    from shared instructional content.

    Examples:

        Analyze Tables 3 and 4.
        Use Figures 2 and 3.

    Returns:

        {
            "table": {3, 4},
            "figure": {2, 3},
        }
    """

    references = {
        "table": set(),
        "figure": set(),
    }

    for block in (
        blocks
        or []
    ):

        if getattr(
            block,
            "kind",
            None,
        ) not in {
            "paragraph",
            "heading",
        }:
            continue

        text = str(
            getattr(
                block,
                "text",
                "",
            )
            or ""
        )

        for match in re.finditer(
            r"\b(Tables?|Figures?)\s+"
            r"(\d+(?:\s*(?:,|and)\s*\d+)*)",
            text,
            re.IGNORECASE,
        ):

            kind = (
                "table"
                if match.group(1)
                .lower()
                .startswith("table")
                else "figure"
            )

            numbers = re.findall(
                r"\d+",
                match.group(2),
            )

            references[kind].update(
                int(number)
                for number in numbers
            )

    return references


def _structural_group_identity(
    blocks,
):
    """
    Return the numbered Table/Figure represented by a
    coherent canonical content group.

    The group must begin with a matching structural label,
    for example:

        Heading 3: Table 4. ...
        <table>

    or:

        Heading 3: Figure 2
        <image>
        caption
    """

    blocks = list(
        blocks
        or []
    )

    if not blocks:
        return None

    first = blocks[0]

    if getattr(
        first,
        "kind",
        None,
    ) != "heading":
        return None

    text = str(
        getattr(
            first,
            "text",
            "",
        )
        or ""
    ).strip()

    match = re.match(
        r"^(Table|Figure)\s+(\d+)\b",
        text,
        re.IGNORECASE,
    )

    if not match:
        return None

    kind = match.group(1).lower()
    number = int(
        match.group(2)
    )

    required_kind = (
        "table"
        if kind == "table"
        else "image"
    )

    if not any(
        getattr(
            block,
            "kind",
            None,
        )
        == required_kind
        for block in blocks[1:]
    ):
        return None

    return (
        kind,
        number,
    )


def _find_matching_stimulus(
    pending_content,
    parsed,
    emitted_stimuli,
    expected_stimulus_id=None,
):
    """
    Match pending instructional content to a parsed
    stimulus and identify exactly where the shared
    question content begins.

    Returns:

        (stimulus, start_index)

    or:

        (None, None)

    This prevents unrelated instructional material before
    a shared-question instruction from being absorbed into
    the stimulus.

    Example:

        Step 4
        explanatory paragraphs
        Figure 3
        caption
        Directions
        Use ... to answer Questions 8-10.
        Report each answer...

    becomes:

        Text Block:
            Step 4 ... Directions

        Stimulus:
            Use ... Questions 8-10.
            Report each answer...
    """

    if not pending_content:

        return (
            None,
            None,
        )

    # =====================================================
    # SEARCH EACH CONTENT BLOCK INDIVIDUALLY
    # =====================================================

    for content_index, block in enumerate(
        pending_content
    ):

        if block.kind not in {
            "paragraph",
            "heading",
        }:
            continue

        references = (
            _question_numbers(
                block.text
            )
        )

        if not references:
            continue

        # -------------------------------------------------
        # FIND A STIMULUS WHOSE QUESTION SET MATCHES
        # -------------------------------------------------

        for stimulus in parsed.get(
            "stimuli",
            [],
        ):

            stimulus_id = (
                stimulus.get(
                    "id"
                )
            )

            if (
                not stimulus_id
                or stimulus_id
                in emitted_stimuli
            ):
                continue

            # The parser already associates each question
            # occurrence with its canonical parent stimulus.
            #
            # Source-visible question numbers may restart in
            # every objective or section, so they must not be
            # used to choose among otherwise similar stimuli.
            #
            # When the current question declares an expected
            # parent, consider only that stimulus. The visible
            # question-number reference remains useful as a
            # local structural confirmation.
            if (
                expected_stimulus_id is not None
                and stimulus_id
                != expected_stimulus_id
            ):
                continue

            numbers = list(
                stimulus.get(
                    "question_numbers",
                    [],
                )
                or []
            )

            if not numbers:
                continue

            # Require a meaningful relationship between
            # the explicit source reference and the parsed
            # stimulus.
            #
            # Prefer exact sets, but allow the reference
            # to be a subset of the stimulus relationship.

            reference_set = set(
                references
            )

            number_set = set(
                numbers
            )

            if (
                reference_set
                == number_set
                or reference_set.issubset(
                    number_set
                )
                or number_set.issubset(
                    reference_set
                )
            ):

                section_start = (
                    _stimulus_section_start(
                        pending_content,
                        content_index,
                    )
                )

                return (
                    stimulus,
                    section_start,
                )

    return (
        None,
        None,
    )


# =========================================================
# UNIVERSAL BUILDER
# =========================================================

def build_rich_document(
    extracted,
):
    """
    Build V3 canonical rich-document representation.

    Core rule:

    Parsed question source text is consumed exactly once.

    Therefore prompts, answer choices, numeric-answer
    metadata and feedback cannot leak into later stimuli
    or text blocks.
    """

    blocks = list(
        extracted.get(
            "blocks",
            [],
        )
    )

    assets = list(
        extracted.get(
            "assets",
            [],
        )
    )

    parsed = (
        parse_structured_document(
            extracted
        )
    )

    title = (
        parsed.get(
            "title"
        )
        or "CourseCraft Quiz"
    )

    # =====================================================
    # CANONICAL DOCUMENT
    # =====================================================

    document = (
        RichQuizDocument(
            title=title,
            assets=assets,
        )
    )

    questions = parsed.get(
        "questions",
        [],
    )


    # =====================================================
    # QUESTION IDENTITY
    # =====================================================

    for source_index, question in enumerate(
        questions
    ):

        question[
            "source_index"
        ] = source_index

        question[
            "export_number"
        ] = source_index + 1

    questions_by_number = {
        question["number"]:
        question
        for question
        in questions
    }

    questions_by_source_index = {
        question["source_index"]:
        question
        for question
        in questions
    }

    question_ids_by_stimulus = {}

    for question in questions:

        parent_id = question.get(
            "parent_stimulus"
        )

        if not parent_id:
            continue

        export_number = question.get(
            "export_number"
        )

        if export_number is None:
            continue

        question_ids_by_stimulus.setdefault(
            parent_id,
            [],
        ).append(
            _question_id(
                export_number
            )
        )

    (
        stimuli_by_id,
        stimulus_for_question,
    ) = _stimulus_maps(
        parsed
    )

    consumed_question_blocks = (
        _question_spans(
            blocks,
            parsed,
        )
    )

    question_start_positions = {
        index: (
            number,
            source_index,
        )
        for (
            index,
            number,
            source_index,
        )
        in _question_starts(
            blocks,
            parsed=parsed,
        )
    }

    emitted_questions = set()
    emitted_stimuli = set()

    pending_content = []

    text_counter = 0

    # Canvas Instructions may be sourced from exactly one
    # opening document region. Later Heading 1 sections are
    # normal instructional content, not new introductions.
    introduction_emitted = False

    # =====================================================
    # FLUSH ORDINARY CONTENT
    # =====================================================

    def emit_text_sections(
        content,
    ):
        """
        Emit ordinary instructional content as coherent
        major sections rather than one oversized Text Block.

        Opening Heading 1/background material is preserved
        as an introduction candidate. Later major sections
        remain ordinary instructional Text Blocks.
        """

        nonlocal text_counter
        nonlocal introduction_emitted

        sections = (
            _split_major_instructional_sections(
                content
            )
        )

        # Mission-style documents may begin with a logo,
        # memo, greeting, and signature before the first
        # Heading 1 Mission Objective. Separate that true
        # opening context before applying the older
        # Heading-1/background normalization.
        sections = (
            _split_opening_mission_context(
                sections
            )
        )

        sections = (
            _merge_opening_introduction_sections(
                sections
            )
        )

        for section_position, section in enumerate(
            sections
        ):

            if not _has_content(
                section
            ):
                continue

            first = section[0]

            first_metadata = (
                getattr(
                    first,
                    "metadata",
                    {},
                )
                or {}
            )

            first_is_heading_one = (
                getattr(
                    first,
                    "kind",
                    None,
                )
                == "heading"
                and (
                    getattr(
                        first,
                        "level",
                        None,
                    )
                    == 1
                    or str(
                        first_metadata.get(
                            "source_style",
                            "",
                        )
                        or ""
                    ).strip().lower()
                    == "heading 1"
                )
            )

            next_is_mission_objective = (
                section_position == 0
                and len(
                    sections
                )
                > 1
                and bool(
                    sections[1]
                )
                and _is_objective_heading(
                    sections[1][0]
                )
            )

            semantic_role = None

            if (
                not introduction_emitted
                and section_position == 0
                and (
                    first_is_heading_one
                    or next_is_mission_objective
                )
            ):

                semantic_role = (
                    "introduction_candidate"
                )

                introduction_emitted = True

            text_counter += 1

            rich = _has_rich_content(
                section
            )

            document.add_item(
                _make_text_block(
                    list(
                        section
                    ),
                    text_counter,
                    requires_review=rich,
                    semantic_role=(
                        semantic_role
                    ),
                )
            )

            if rich:

                document.warnings.append(
                    (
                        "Rich content was preserved "
                        "inside an instructional "
                        "Text Block."
                    )
                )


    def flush_pending(
        force_text=False,
    ):
        nonlocal pending_content
        nonlocal text_counter

        if not _has_content(
            pending_content
        ):
            pending_content = []
            return

        if not force_text:

            stimulus, stimulus_start = (
                _find_matching_stimulus(
                    pending_content,
                    parsed,
                    emitted_stimuli,
                )
            )

            if stimulus is not None:

                # -----------------------------------------
                # CONTENT BEFORE STIMULUS
                # -----------------------------------------

                before_stimulus = (
                    pending_content[
                        :stimulus_start
                    ]
                )

                stimulus_content = (
                    pending_content[
                        stimulus_start:
                    ]
                )

                # Preserve ordinary document content before
                # the explicit shared-question instruction
                # as coherent major instructional sections.

                if _has_content(
                    before_stimulus
                ):

                    emit_text_sections(
                        before_stimulus
                    )

                # -----------------------------------------
                # ACTUAL STIMULUS
                # -----------------------------------------

                document.add_item(
                    _make_stimulus(
                        stimulus,
                        list(
                            stimulus_content
                        ),
                        question_ids_by_stimulus.get(
                            stimulus.get("id"),
                            [],
                        ),
                    )
                )

                emitted_stimuli.add(
                    stimulus[
                        "id"
                    ]
                )

                pending_content = []

                return

        emit_text_sections(
            pending_content
        )

        pending_content = []

    # =====================================================
    # FIGURE-CAPTION INLINE IMAGE OCCURRENCES
    # =====================================================
    #
    # Word may store a figure as:
    #
    #     caption paragraph:
    #         [inline IMAGE X] Figure N. Caption text...
    #
    # while the extractor also emits the same IMAGE X as
    # its canonical standalone image block.
    #
    # For true figure captions, the standalone image owns
    # the visual. The caption paragraph keeps only its text.
    #
    # This differs from ordinary inline icons, where the
    # paragraph should retain ownership of the image.

    figure_caption_images = set()

    for source_block in blocks:

        if source_block.get(
            "type"
        ) != "paragraph":
            continue

        caption_text = str(
            source_block.get(
                "text",
                "",
            )
            or ""
        ).strip()

        source_style = str(
            source_block.get(
                "style",
                "",
            )
            or ""
        ).strip().lower()

        is_figure_caption = bool(
            re.match(
                r"^figure\s+\d+\s*\.",
                caption_text,
                re.IGNORECASE,
            )
        )

        # Word's Subtitle style is strong supporting
        # evidence in the current curriculum documents,
        # but the Figure N. text pattern remains the
        # primary semantic signal.
        if not is_figure_caption:
            continue

        source_index = source_block.get(
            "index"
        )

        for part in (
            source_block.get(
                "inline_content",
                [],
            )
            or []
        ):

            if not isinstance(
                part,
                dict,
            ):
                continue

            if part.get(
                "kind"
            ) != "image":
                continue

            asset_id = part.get(
                "asset_id"
            )

            if (
                source_index is None
                or not asset_id
            ):
                continue

            figure_caption_images.add(
                (
                    source_index,
                    asset_id,
                )
            )

    # =====================================================
    # INLINE-OWNED IMAGE OCCURRENCES
    # =====================================================
    #
    # Some Word paragraphs contain drawings inline with
    # text or hyperlinks. The extractor preserves those
    # drawings inside the paragraph's ordered
    # ``inline_content`` while also emitting the normal
    # standalone image block for the same source occurrence.
    #
    # Record the exact source occurrence here so the ordered
    # source walk can avoid representing that same image
    # twice.
    #
    # Identity is deliberately:
    #
    #     (source_index, asset_id)
    #
    # rather than filename, relationship ID, dimensions, or
    # URL. Word may reuse the same underlying media multiple
    # times in the document.

    inline_owned_images = set()

    for source_block in blocks:

        source_index = (
            source_block.get(
                "index"
            )
        )

        for part in (
            source_block.get(
                "inline_content",
                [],
            )
            or []
        ):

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

            asset_id = (
                part.get(
                    "asset_id"
                )
            )

            if (
                source_index is None
                or not asset_id
            ):
                continue

            occurrence = (
                source_index,
                asset_id,
            )

            # Figure-caption images are represented by
            # their canonical standalone image block.
            # Do not let the caption paragraph suppress
            # that standalone occurrence.
            if (
                occurrence
                in figure_caption_images
            ):
                continue

            inline_owned_images.add(
                occurrence
            )

    # =====================================================
    # ORDERED SOURCE WALK
    # =====================================================

    index = 0

    while index < len(
        blocks
    ):

        block = blocks[
            index
        ]

        # -------------------------------------------------
        # QUESTION START
        # -------------------------------------------------

        question_start = (
            question_start_positions.get(
                index
            )
        )

        if question_start is not None:

            (
                question_number,
                source_index,
            ) = question_start

            question = (
                questions_by_source_index.get(
                    source_index
                )
            )

            parent_id = (
                question.get(
                    "parent_stimulus"
                )
                if question
                else None
            )

            # ---------------------------------------------
            # EMBEDDED INSTRUCTION BEFORE QUESTION
            # ---------------------------------------------
            #
            # Word may store an instructional stimulus
            # reference and the first numbered question in
            # the SAME paragraph:
            #
            #     Use Figure 3 to answer questions 1-3.
            #
            #     1. Based on Figure 3...
            #
            # _question_starts() correctly recognizes this
            # physical block as the question start. Preserve
            # the instructional prefix in pending_content so
            # stimulus matching can still recover the shared
            # content before the question is emitted.
            # ---------------------------------------------

            block_text = (
                _text(
                    block
                )
            )

            embedded_match = re.match(
                r"^(.*?)\n+\s*(\d+)\.\s+(.+)$",
                block_text,
                re.DOTALL,
            )

            if embedded_match:

                embedded_number = int(
                    embedded_match.group(
                        2
                    )
                )

                embedded_prefix = (
                    embedded_match.group(
                        1
                    ).strip()
                )

                if (
                    embedded_prefix
                    and embedded_number
                    == question_number
                ):

                    pending_content.append(
                        ContentBlock(
                            kind="paragraph",
                            text=embedded_prefix,
                            metadata={
                                "source_index": (
                                    block.get(
                                        "index"
                                    )
                                ),
                                "source_style": (
                                    block.get(
                                        "style",
                                        "",
                                    )
                                ),
                                "source": (
                                    "embedded_question_prefix"
                                ),
                            },
                        )
                    )

            # ---------------------------------------------
            # CONTENT BEFORE QUESTION
            # ---------------------------------------------
            #
            # CourseCraft must preserve source structure.
            #
            # Ordinary content immediately before a
            # question is NOT automatically a stimulus.
            #
            # A stimulus is emitted only when:
            #
            #   1. the parser explicitly associated the
            #      question with a stimulus, AND
            #
            #   2. the pending source content actually
            #      matches that stimulus.
            #
            # Otherwise the pending content remains an
            # ordinary Text Block.
            # ---------------------------------------------

            if parent_id:

                if (
                    parent_id
                    not in emitted_stimuli
                ):

                    expected = (
                        stimuli_by_id.get(
                            parent_id
                        )
                    )

                    matched,  matched_start = (
                        _find_matching_stimulus(
                            pending_content,
                            parsed,
                            emitted_stimuli,
                            expected_stimulus_id=parent_id,
                        )
                    )

                    # -------------------------------------
                    # HIGH-CONFIDENCE STIMULUS
                    # -------------------------------------

                    if (
                        expected is not None
                        and matched is not None
                        and matched.get(
                            "id"
                        )
                        == parent_id
                    ):

                        before_stimulus = (
                            pending_content[
                                :matched_start
                            ]
                        )

                        stimulus_content = (
                            pending_content[
                                matched_start:
                            ]
                        )

                        # ---------------------------------
                        # ORDINARY CONTENT FIRST
                        # ---------------------------------

                        if _has_content(
                            before_stimulus
                        ):

                            emit_text_sections(
                                before_stimulus
                            )

                        # ---------------------------------
                        # SHARED CONTENT
                        # ---------------------------------

                        document.add_item(
                            _make_stimulus(
                                expected,
                                list(
                                    stimulus_content
                                ),
                                    question_ids_by_stimulus.get(
                                        expected.get("id"),
                                        [],
                                ),
                            )
                        )

                        emitted_stimuli.add(
                            parent_id
                        )

                        pending_content = []

                    # -------------------------------------
                    # NO HIGH-CONFIDENCE MATCH
                    # -------------------------------------
                    #
                    # Do NOT force nearby content into a
                    # stimulus merely because the question
                    # has parent_stimulus metadata.
                    #
                    # Preserve it as ordinary document
                    # content instead.
                    # -------------------------------------

                    else:

                        flush_pending(
                            force_text=True
                        )

                else:

                    # -------------------------------------
                    # ADDITIONAL REFERENCED SHARED CONTENT
                    # -------------------------------------
                    #
                    # Shared source material may be
                    # interleaved with child questions:
                    #
                    #     Analyze Tables 3 and 4.
                    #     Table 3
                    #     Question 16
                    #     Table 4
                    #     Question 17
                    #
                    # The Stimulus is emitted when the first
                    # child question is reached, so Table 4
                    # appears later in pending_content.
                    #
                    # Attach that later structural group only
                    # when the original Stimulus explicitly
                    # references the same numbered resource.
                    # Otherwise preserve normal document flow.

                    existing_stimulus = next(
                        (
                            item
                            for item in document.items
                            if (
                                item.type
                                == "stimulus"
                                and item.id
                                == parent_id
                            )
                        ),
                        None,
                    )

                    group_identity = (
                        _structural_group_identity(
                            pending_content
                        )
                    )

                    references = (
                        _referenced_structural_numbers(
                            (
                                existing_stimulus.content
                                if existing_stimulus
                                is not None
                                else []
                            )
                        )
                    )

                    should_attach = False

                    if (
                        existing_stimulus
                        is not None
                        and group_identity
                        is not None
                    ):

                        (
                            group_kind,
                            group_number,
                        ) = group_identity

                        should_attach = (
                            group_number
                            in references.get(
                                group_kind,
                                set(),
                            )
                        )

                    if should_attach:

                        existing_stimulus.content.extend(
                            pending_content
                        )

                        pending_content = []

                    else:

                        flush_pending(
                            force_text=True
                        )

            else:

                flush_pending(
                    force_text=True
                )

            # ---------------------------------------------
            # QUESTION
            # ---------------------------------------------

            if (
                source_index
                not in emitted_questions
            ):

                question = (
                    questions_by_source_index.get(source_index)
                )

                if question:

                    document.add_item(
                        _make_question(
                            question
                        )
                    )

                    emitted_questions.add(
                        source_index
                    )

            # ---------------------------------------------
            # SKIP COMPLETE QUESTION SOURCE SPAN
            # ---------------------------------------------

            index += 1

            while (
                index
                < len(blocks)
                and consumed_question_blocks.get(
                    index
                )
                == source_index
            ):
                index += 1

            continue

        # -------------------------------------------------
        # QUESTION SOURCE CONTENT
        # -------------------------------------------------
        #
        # Normally skipped by the logic above. This guard
        # prevents accidental duplication if source layout
        # is unusual.
        # -------------------------------------------------

        if (
            index
            in consumed_question_blocks
        ):
            index += 1
            continue

        # -------------------------------------------------
        # ORDINARY DOCUMENT CONTENT
        # -------------------------------------------------

        text = _text(
            block
        )

        # Quiz title is metadata, not body content.
        if (
            text == title
            and not document.items
            and not pending_content
        ):
            index += 1
            continue

        # -------------------------------------------------
        # INLINE IMAGE OWNERSHIP
        # -------------------------------------------------
        #
        # If this exact image occurrence is already owned by
        # the source paragraph's ordered inline content, do
        # not emit it again as a standalone ContentBlock.
        #
        # This preserves:
        #
        #     icon -> hyperlink
        #
        # without producing a duplicate icon immediately
        # afterward. Ordinary standalone figures are
        # unaffected because their identity is absent from
        # ``inline_owned_images``.

        if (
            block.get("type")
            == "image"
            and (
                block.get("index"),
                block.get("id"),
            )
            in inline_owned_images
        ):
            index += 1
            continue

        pending_content.append(
            _content_block(
                block,
                omit_inline_images=(
                    figure_caption_images
                ),
            )
        )

        index += 1

    # =====================================================
    # TRAILING CONTENT
    # =====================================================

    flush_pending(
        force_text=True
    )

    # =====================================================
    # SAFETY: PARSED QUESTIONS NOT EMITTED
    # =====================================================

    for question in questions:

        number = question.get(
            "number"
        )

        source_index = question.get(
            "source_index"
        )

        if source_index in emitted_questions:
            continue

        document.add_item(
            _make_question(
                question
            )
        )

        emitted_questions.add(
            source_index
        )

        document.warnings.append(
            (
                f"Source Question {number} "
                f"(export Question "
                f"{question.get('export_number')}) "
                "was parsed but its exact source "
                "position could not be recovered."
            )
        )

    # =====================================================
    # SAFETY: PARSED STIMULI NOT EMITTED
    # =====================================================

    for stimulus in parsed.get(
        "stimuli",
        [],
    ):

        stimulus_id = stimulus.get(
            "id"
        )

        if (
            not stimulus_id
            or stimulus_id
            in emitted_stimuli
        ):
            continue

        fallback_html = str(
            stimulus.get(
                "content",
                "",
            )
            or ""
        )

        # The ordered canonical walk may already have
        # preserved this instruction in its true source
        # position. In that case the late V2 stimulus is
        # duplicate fallback metadata, not another Canvas
        # content item.
        if _document_contains_visible_text(
            document,
            fallback_html,
        ):

            emitted_stimuli.add(
                stimulus_id
            )

            document.warnings.append(
                f"{stimulus_id} V2 fallback was omitted "
                "because its content was already preserved "
                "in canonical document order."
            )

            continue

        content = []

        if fallback_html.strip():

            content.append(
                ContentBlock(
                    kind="paragraph",
                    html=fallback_html,
                    metadata={
                        "format": "html",
                        "source": (
                            "v2_fallback"
                        ),
                    },
                )
            )

        child_question_ids = (
            question_ids_by_stimulus.get(
                stimulus.get("id"),
                [],
            )
            or []
        )

        # A late V2 fallback with neither valid child
        # questions nor meaningful visible content is not
        # a Canvas Stimulus. It is parser residue and must
        # not create an empty orphan item at the end of the
        # exported quiz.
        if (
            not child_question_ids
            and not _stimulus_has_meaningful_content(
                content
            )
        ):

            emitted_stimuli.add(
                stimulus_id
            )

            document.warnings.append(
                f"{stimulus_id} was omitted because "
                "its V2 fallback had no child questions "
                "and no meaningful content."
            )

            continue

        document.add_item(
            _make_stimulus(
                stimulus,
                content,
                child_question_ids,
            )
        )

        emitted_stimuli.add(
            stimulus_id
        )

        document.warnings.append(
            f"{stimulus_id} was preserved "
            "using its V2 rendered content "
            "because its exact source position "
            "could not be recovered."
        )

    # =====================================================
    # REPAIR UNRESOLVED STIMULUS RELATIONSHIPS
    # =====================================================
    #
    # A real curriculum document may reference a question
    # that the parser could not recognize.
    #
    # Do not allow that uncertain relationship to make the
    # entire RichQuizDocument invalid.
    #
    # Conservative rule:
    #
    #   valid children remain attached
    #
    #   stimulus with NO valid children
    #       -> Text Block + Needs Review
    #
    # This preserves instructional content without
    # inventing a question relationship.
    # =====================================================

    valid_question_ids = {
        item.id
        for item in document.items
        if item.type == "question"
    }

    repaired_items = []

    for item in document.items:

        if item.type != "stimulus":

            repaired_items.append(
                item
            )

            continue

        original_children = list(
            item.child_question_ids
            or []
        )

        valid_children = [
            child_id
            for child_id
            in original_children
            if child_id
            in valid_question_ids
        ]

        missing_children = [
            child_id
            for child_id
            in original_children
            if child_id
            not in valid_question_ids
        ]

        # ---------------------------------------------
        # ZERO-CHILD STIMULUS
        # ---------------------------------------------
        #
        # A Canvas Stimulus exists to provide shared
        # content for one or more questions. An item with
        # no canonical child questions must therefore not
        # survive as an empty/orphan Stimulus.
        #
        # Preserve meaningful instructional content as a
        # Text Block when necessary. If the fallback is
        # empty, omit it entirely.

        if not valid_children:

            if _stimulus_has_meaningful_content(
                item.content
            ):

                item.type = "text_block"

                item.child_question_ids = []

                item.metadata[
                    "requires_review"
                ] = True

                item.metadata[
                    "confidence"
                ] = "low"

                item.metadata[
                    "review_reason"
                ] = (
                    "Shared content had no valid "
                    "recognized child questions and "
                    "was preserved as instructional "
                    "content."
                )

                repaired_items.append(
                    item
                )

                document.warnings.append(
                    item.metadata[
                        "review_reason"
                    ]
                )

            else:

                document.warnings.append(
                    (
                        f"{item.id} was omitted because "
                        "it had no valid child questions "
                        "and no meaningful content."
                    )
                )

            continue

        # ---------------------------------------------
        # COMPLETELY VALID STIMULUS
        # ---------------------------------------------

        if not missing_children:

            repaired_items.append(
                item
            )

            continue

        # ---------------------------------------------
        # RECORD REVIEW INFORMATION
        # ---------------------------------------------

        item.metadata[
            "requires_review"
        ] = True

        item.metadata[
            "confidence"
        ] = "low"

        item.metadata[
            "missing_question_ids"
        ] = missing_children

        item.metadata[
            "review_reason"
        ] = (
            "Shared content referenced "
            "question(s) that CourseCraft "
            "could not recognize: "
            + ", ".join(
                missing_children
            )
        )

        document.warnings.append(
            item.metadata[
                "review_reason"
            ]
        )

        # ---------------------------------------------
        # SOME CHILD QUESTIONS ARE STILL VALID
        # ---------------------------------------------
        #
        # Keep the stimulus, but remove relationships
        # that point to nonexistent questions.
        # ---------------------------------------------

        if valid_children:

            item.child_question_ids = (
                valid_children
            )

            repaired_items.append(
                item
            )

            continue

        # ---------------------------------------------
        # NO VALID CHILD QUESTIONS
        # ---------------------------------------------
        #
        # This is no longer a defensible stimulus.
        #
        # Preserve it as an ordinary Text Block.
        # ---------------------------------------------

        item.type = "text_block"

        item.child_question_ids = []

        item.metadata[
            "classification"
        ] = "text_block"

        item.metadata[
            "demoted_from"
        ] = "stimulus"

        item.metadata[
            "review_reason"
        ] = (
            "Content looked like shared "
            "question material, but none "
            "of its referenced questions "
            "were recognized. It was "
            "preserved as a Text Block."
        )

        repaired_items.append(
            item
        )

    document.items = (
        repaired_items
    )

    # =====================================================
    # VALIDATE REPAIRED MODEL
    # =====================================================

    validation = (
        validate_document_model(
            document
        )
    )

    if validation[
        "errors"
    ]:

        raise ValueError(
            "Rich document model "
            "is invalid: "
            + "; ".join(
                validation[
                    "errors"
                ]
            )
        )

    document.warnings.extend(
        validation[
            "warnings"
        ]
    )

    return document


# =========================================================
# SUMMARY
# =========================================================

def summarize_rich_document(
    document,
):
    counts = {
        "text_blocks": 0,
        "stimuli": 0,
        "questions": 0,
        "images": 0,
        "tables": 0,
        "math": 0,
    }

    for item in document.items:

        if (
            item.type
            == "text_block"
        ):
            counts[
                "text_blocks"
            ] += 1

        elif (
            item.type
            == "stimulus"
        ):
            counts[
                "stimuli"
            ] += 1

        elif (
            item.type
            == "question"
        ):
            counts[
                "questions"
            ] += 1

        for block in (
            item.content
        ):

            if (
                block.kind
                == "image"
            ):
                counts[
                    "images"
                ] += 1

            elif (
                block.kind
                == "table"
            ):
                counts[
                    "tables"
                ] += 1

            elif (
                block.kind
                == "math"
            ):
                counts[
                    "math"
                ] += 1

    return counts