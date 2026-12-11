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


def _content_block(block):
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
    """

    text = _text(
        block
    ).strip()

    if not text:
        return False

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
            # FEEDBACK STATE
            # ---------------------------------------------

            if _is_feedback_marker(
                candidate
            ):

                source_state = "feedback"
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


def _make_text_block(
    blocks,
    index,
    requires_review=False,
):
    metadata = {
        "confidence": "high",
        "source": "document_order",
    }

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
        content=blocks,
        metadata=metadata,
    )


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
        content=content,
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

    # =====================================================
    # FLUSH ORDINARY CONTENT
    # =====================================================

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
                # as a Text Block.

                if _has_content(
                    before_stimulus
                ):

                    text_counter += 1

                    rich = (
                        _has_rich_content(
                            before_stimulus
                        )
                    )

                    document.add_item(
                        _make_text_block(
                            list(
                                before_stimulus
                            ),
                            text_counter,
                            requires_review=rich,
                        )
                    )

                    if rich:

                        document.warnings.append(
                            (
                                "Rich content was preserved "
                                "as a standalone text block "
                                "before shared question "
                                "content."
                            )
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

        text_counter += 1

        rich = _has_rich_content(
            pending_content
        )

        document.add_item(
            _make_text_block(
                list(
                    pending_content
                ),
                text_counter,
                requires_review=rich,
            )
        )

        if rich:
            document.warnings.append(
                "Rich content was preserved as "
                "a standalone text block because "
                "no high-confidence question "
                "association was found."
            )

        pending_content = []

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

            inline_owned_images.add(
                (
                    source_index,
                    asset_id,
                )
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

                            text_counter += 1

                            rich = (
                                _has_rich_content(
                                    before_stimulus
                                )
                            )

                            document.add_item(
                                _make_text_block(
                                    list(
                                        before_stimulus
                                    ),
                                    text_counter,
                                    requires_review=rich,
                                )
                            )

                            if rich:

                                document.warnings.append(
                                    (
                                        "Rich content was "
                                        "preserved as a "
                                        "standalone text "
                                        "block before "
                                        "shared question "
                                        "content."
                                    )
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

                    # Parent stimulus was already emitted.
                    #
                    # Any additional pending content belongs
                    # to normal document flow.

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
                block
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

        document.add_item(
            _make_stimulus(
                stimulus,
                content,
                question_ids_by_stimulus.get(
                    stimulus.get("id"),
                    [],
               ),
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