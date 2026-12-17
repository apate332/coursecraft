import re

from quiz.document_model import (
    DocumentItem,
)


INSTRUCTION_HINTS = re.compile(
    r"^(purpose|instructions?|overview|"
    r"learning objectives?|objectives?|"
    r"before you begin|introduction)\b",
    re.IGNORECASE,
)


OBJECTIVE_HEADING = re.compile(
    r"^(?:Mission\s+)?Objective\s+\d+\b",
    re.IGNORECASE,
)


STEP_HEADING = re.compile(
    r"^Step\s+\d+\s*:",
    re.IGNORECASE,
)


OBJECTIVE_CONTEXT = re.compile(
    r"^(?P<mission>Mission\s+)?Objective\s+"
    r"(?P<number>\d+)\b",
    re.IGNORECASE,
)


STEP_CONTEXT = re.compile(
    r"^Step\s+(?P<number>\d+)\s*:",
    re.IGNORECASE,
)


QUESTION_REFERENCE = re.compile(
    r"\bQuestions?\s+\d+",
    re.IGNORECASE,
)


INSTRUCTOR_APPENDIX_HEADING = re.compile(
    r"^(?:"
    r"Your\s+role\s+as\s+a\s+"
    r"Dreamscape\s+Learn\s+lab\s+"
    r"coordinator"
    r"|Lab\s+Materials"
    r")\b",
    re.IGNORECASE,
)


DEPENDENCY_HINTS = re.compile(
    r"\b("
    r"use|using|refer to|based on|"
    r"shown|diagram|figure|image|table|"
    r"chart|graph|data|passage|scenario|"
    r"equation|formula|map"
    r")\b",
    re.IGNORECASE,
)


RICH_KINDS = {
    "image",
    "table",
    "math",
}


def _block_text(block):
    return str(
        block.text
        or ""
    ).strip()


def _item_text(item):
    parts = []

    for block in item.content:
        text = _block_text(
            block
        )

        if text:
            parts.append(
                text
            )

    return "\n".join(
        parts
    )


def _contains_rich_content(item):
    return any(
        block.kind in RICH_KINDS
        for block in item.content
    )


def _first_rich_index(item):
    for index, block in enumerate(
        item.content
    ):
        if block.kind in RICH_KINDS:
            return index

    return None


def _explicit_question_reference(item):
    return bool(
        QUESTION_REFERENCE.search(
            _item_text(item)
        )
    )


def _dependency_language(item):
    return bool(
        DEPENDENCY_HINTS.search(
            _item_text(item)
        )
    )


def _looks_like_instructions(blocks):
    """
    Determine whether leading content looks like
    quiz-level instructions rather than stimulus content.
    """

    for block in blocks:

        text = _block_text(
            block
        )

        if not text:
            continue

        if INSTRUCTION_HINTS.search(
            text
        ):
            return True

        # Stop after first meaningful block.
        return False

    return False


def _split_leading_instructions(item):
    """
    Split introductory material away from the first
    stimulus when there is a strong structural boundary.

    Example:

        Purpose: ...
        Student context
        Use the diagram...
        IMAGE
        Figure caption

    becomes:

        instructions:
            Purpose: ...

        stimulus:
            Student context
            Use the diagram...
            IMAGE
            Figure caption
    """

    if item.type != "stimulus":
        return None, item

    rich_index = _first_rich_index(
        item
    )

    if (
        rich_index is None
        or rich_index <= 0
    ):
        return None, item

    before_rich = list(
        item.content[
            :rich_index
        ]
    )

    if not _looks_like_instructions(
        before_rich
    ):
        return None, item

    # Find a heading after the initial instructional
    # material. This is a strong section boundary.

    split_index = None

    for index in range(
        1,
        rich_index,
    ):

        block = item.content[
            index
        ]

        if block.kind == "heading":
            split_index = index
            break

    if split_index is None:
        return None, item

    instructions = (
        item.content[
            :split_index
        ]
    )

    stimulus_content = (
        item.content[
            split_index:
        ]
    )

    if not instructions:
        return None, item

    if not stimulus_content:
        return None, item

    instruction_item = DocumentItem(
        id=(
            item.id
            + "_instructions"
        ),
        type="text_block",
        title="Instructions",
        content=list(
            instructions
        ),
        metadata={
            "classification": (
                "instructions"
            ),
            "confidence": "high",
            "source": (
                "semantic_classifier"
            ),
        },
    )

    item.content = list(
        stimulus_content
    )

    item.metadata[
        "classification"
    ] = "stimulus"

    return (
        instruction_item,
        item,
    )


def _first_meaningful_block(
    item,
):
    """
    Return the first canonical content block containing
    meaningful structural or visible content.
    """

    for block in (
        getattr(
            item,
            "content",
            [],
        )
        or []
    ):

        if (
            _block_text(
                block
            )
            or block.kind
            in RICH_KINDS
        ):
            return block

    return None


def _starts_major_section(
    item,
):
    """
    Return True when a Text Block begins with a major
    document heading.

    Heading levels 1 and 2 represent strong section
    boundaries in the canonical document.
    """

    if (
        item is None
        or item.type
        != "text_block"
    ):
        return False

    first = (
        _first_meaningful_block(
            item
        )
    )

    if (
        first is None
        or first.kind
        != "heading"
    ):
        return False

    level = getattr(
        first,
        "level",
        None,
    )

    return (
        isinstance(
            level,
            int,
        )
        and level <= 2
    )


def _classify_contextual_text_blocks(
    items,
):
    """
    Add document-order semantic roles to Text Blocks.

    These roles describe relationships between canonical
    items and intentionally do not depend on curriculum-
    specific phrases.

    section_transition:
        Text Block immediately after a Question and
        immediately before a major instructional section.

    document_closing:
        Text Block after the final Question/Stimulus with
        no later interactive/shared-content item.
    """

    last_structural_index = None

    for index, item in enumerate(
        items
    ):

        if item.type in {
            "question",
            "stimulus",
        }:
            last_structural_index = index

    for index, item in enumerate(
        items
    ):

        if item.type != "text_block":
            continue

        previous_item = (
            items[index - 1]
            if index > 0
            else None
        )

        next_item = (
            items[index + 1]
            if index + 1 < len(items)
            else None
        )

        # Resolve the first meaningful source block once.
        #
        # All contextual recognition below reads this same
        # canonical block. Recognition must never mutate,
        # split, merge, or move the item.

        first_block = (
            _first_meaningful_block(
                item
            )
        )

        # ---------------------------------------------
        # SOURCE-HEADING SEMANTIC RECOGNITION
        # ---------------------------------------------
        #
        # Recognition is metadata-only. Never split,
        # merge, move, or replace canonical items here.
        #
        # Word heading level provides structural evidence;
        # explicit source wording provides semantic
        # evidence. Both must agree before assigning these
        # high-confidence roles.

        first_is_heading = bool(
            first_block is not None
            and first_block.kind
            == "heading"
        )

        first_level = (
            getattr(
                first_block,
                "level",
                None,
            )
            if first_block is not None
            else None
        )

        first_text = (
            _block_text(
                first_block
            )
            if first_block is not None
            else ""
        )

        is_objective = bool(
            first_is_heading
            and first_level
            in {
                1,
                2,
            }
            and OBJECTIVE_HEADING.match(
                first_text
            )
        )

        is_objective_step = bool(
            first_is_heading
            and first_level == 2
            and STEP_HEADING.match(
                first_text
            )
        )

        if is_objective:

            item.metadata[
                "semantic_role"
            ] = "objective"

            item.metadata[
                "classification"
            ] = "objective"

            item.metadata[
                "confidence"
            ] = "high"

            continue

        if is_objective_step:

            item.metadata[
                "semantic_role"
            ] = "objective_step"

            item.metadata[
                "classification"
            ] = "objective_step"

            item.metadata[
                "confidence"
            ] = "high"

            continue

        # ---------------------------------------------
        # DOCUMENT CLOSING
        # ---------------------------------------------
        #
        # Ordinary content after the final Question or
        # Stimulus is closing document content.

        first_is_paragraph = bool(
            first_block is not None
            and first_block.kind
            == "paragraph"
        )

        if (
            last_structural_index
            is not None
            and index
            > last_structural_index
            and first_is_paragraph
        ):

            item.metadata[
                "semantic_role"
            ] = "document_closing"

            item.metadata[
                "classification"
            ] = "document_closing"

            item.metadata[
                "confidence"
            ] = "high"

            continue

        # ---------------------------------------------
        # SECTION TRANSITION
        # ---------------------------------------------

        if (
            previous_item
            is not None
            and previous_item.type
            == "question"
            and first_is_paragraph
            and _starts_major_section(
                next_item
            )
        ):

            item.metadata[
                "semantic_role"
            ] = "section_transition"

            item.metadata[
                "classification"
            ] = "section_transition"

            item.metadata[
                "confidence"
            ] = "high"

    # =====================================================
    # OBJECTIVE / STEP CONTEXT
    # =====================================================
    #
    # Semantic roles above identify Objective and Step
    # blocks independently. This second metadata-only pass
    # records their structural relationship for downstream
    # presentation.
    #
    # Never move, split, merge, replace, or retitle
    # canonical items here.

    current_objective_number = None
    current_objective_label = None
    closing_seen = False

    for item in items:

        if item.type != "text_block":
            continue

        metadata = (
            item.metadata
            or {}
        )

        semantic_role = (
            metadata.get(
                "semantic_role"
            )
        )

        # ---------------------------------------------
        # DOCUMENT CLOSING BOUNDARY
        # ---------------------------------------------

        if semantic_role == "document_closing":

            closing_seen = True
            continue

        first_block = (
            _first_meaningful_block(
                item
            )
        )

        if first_block is None:
            continue

        first_text = (
            _block_text(
                first_block
            )
        )

        # ---------------------------------------------
        # INSTRUCTOR APPENDIX
        # ---------------------------------------------
        #
        # Instructor-only implementation material may
        # follow the learner-facing document closing.
        #
        # Preserve it canonically, but mark it explicitly
        # so learner QTI export can omit it without relying
        # on position alone.

        first_is_heading = (
            getattr(
                first_block,
                "kind",
                None,
            )
            == "heading"
        )

        first_level = (
            getattr(
                first_block,
                "level",
                None,
            )
        )

        if (
            closing_seen
            and semantic_role is None
            and first_is_heading
            and first_level
            in {
                1,
                2,
                3,
            }
            and INSTRUCTOR_APPENDIX_HEADING.match(
                first_text
            )
        ):

            metadata[
                "semantic_role"
            ] = "instructor_appendix"

            metadata[
                "classification"
            ] = "instructor_appendix"

            metadata[
                "confidence"
            ] = "high"

            continue

        if semantic_role not in {
            "objective",
            "objective_step",
        }:
            continue

        if semantic_role == "objective":

            match = (
                OBJECTIVE_CONTEXT.match(
                    first_text
                )
            )

            if not match:
                continue

            current_objective_number = int(
                match.group(
                    "number"
                )
            )

            current_objective_label = (
                "Mission Objective"
                if match.group(
                    "mission"
                )
                else "Objective"
            )

            metadata[
                "objective_number"
            ] = current_objective_number

            metadata[
                "objective_label"
            ] = current_objective_label

            continue

        # ---------------------------------------------
        # OBJECTIVE STEP
        # ---------------------------------------------

        match = (
            STEP_CONTEXT.match(
                first_text
            )
        )

        if not match:
            continue

        metadata[
            "step_number"
        ] = int(
            match.group(
                "number"
            )
        )

        if (
            current_objective_number
            is not None
        ):

            metadata[
                "objective_number"
            ] = current_objective_number

        if (
            current_objective_label
            is not None
        ):

            metadata[
                "objective_label"
            ] = current_objective_label

    return items


def _classify_text_block(item):
    """
    Classify an existing text block without deleting
    or attaching content speculatively.
    """

    text = _item_text(
        item
    )

    if _looks_like_instructions(
        item.content
    ):

        item.metadata[
            "classification"
        ] = "instructions"

        item.metadata[
            "confidence"
        ] = "high"

        return item

    item.metadata[
        "classification"
    ] = "text_block"

    if _contains_rich_content(
        item
    ):

        item.metadata[
            "requires_review"
        ] = True

        item.metadata[
            "confidence"
        ] = "medium"

        item.metadata[
            "review_reason"
        ] = (
            "Rich content is not associated "
            "with a question stimulus."
        )

    else:

        item.metadata[
            "confidence"
        ] = "high"

    return item


def _classify_stimulus(item):
    """
    Record why something is considered a stimulus.
    """

    score = 0
    reasons = []

    if item.child_question_ids:
        score += 4

        reasons.append(
            "has child questions"
        )

    if _contains_rich_content(
        item
    ):
        score += 2

        reasons.append(
            "contains rich content"
        )

    if _explicit_question_reference(
        item
    ):
        score += 2

        reasons.append(
            "explicitly references questions"
        )

    if _dependency_language(
        item
    ):
        score += 1

        reasons.append(
            "contains dependency language"
        )

    if score >= 5:
        confidence = "high"

    elif score >= 3:
        confidence = "medium"

    else:
        confidence = "low"

    # ---------------------------------------------
    # STIMULUS SEMANTIC ROLE
    # ---------------------------------------------
    #
    # Describe the canonical stimulus that already
    # exists. Do not change its title, content, child
    # questions, source ownership, or document position.
    #
    # Two source structures are recognized:
    #
    #   Step N: ...
    #   shared instructional content
    #   Directions
    #
    # versus:
    #
    #   Directions
    #   question-specific shared context

    first_block = (
        _first_meaningful_block(
            item
        )
    )

    semantic_role = None

    if first_block is not None:

        first_kind = getattr(
            first_block,
            "kind",
            None,
        )

        first_level = getattr(
            first_block,
            "level",
            None,
        )

        first_text = _block_text(
            first_block
        )

        if (
            first_kind == "heading"
            and first_level in {
                1,
                2,
            }
            and re.match(
                r"^Step\s+\d+\s*:",
                first_text,
                re.IGNORECASE,
            )
        ):

            semantic_role = (
                "step_section"
            )

        elif (
            first_kind == "heading"
            and first_text.strip().lower()
            == "directions"
        ):

            semantic_role = (
                "question_context"
            )

    if semantic_role:

        item.metadata[
            "semantic_role"
        ] = semantic_role

    item.metadata[
        "classification"
    ] = "stimulus"

    item.metadata[
        "classification_score"
    ] = score

    item.metadata[
        "classification_reasons"
    ] = reasons

    item.metadata[
        "confidence"
    ] = confidence

    if confidence == "low":

        item.metadata[
            "requires_review"
        ] = True

        item.metadata[
            "review_reason"
        ] = (
            "Stimulus relationship has "
            "low classification confidence."
        )

    return item


def classify_rich_document(
    document,
):
    """
    Semantic classification pass.

    Does not parse Word and does not generate QTI.

    Responsibilities:

    - separate obvious quiz instructions
    - preserve ordinary text blocks
    - score stimulus confidence
    - flag ambiguous rich content
    - preserve original document order
    """

    classified_items = []

    for item in document.items:

        # ---------------------------------------------
        # QUESTION
        # ---------------------------------------------

        if item.type == "question":

            item.metadata[
                "classification"
            ] = "question"

            item.metadata[
                "confidence"
            ] = "high"

            classified_items.append(
                item
            )

            continue

        # ---------------------------------------------
        # TEXT BLOCK
        # ---------------------------------------------

        if item.type == "text_block":

            classified_items.append(
                _classify_text_block(
                    item
                )
            )

            continue

        # ---------------------------------------------
        # STIMULUS
        # ---------------------------------------------

        if item.type == "stimulus":

            (
                instruction_item,
                stimulus_item,
            ) = _split_leading_instructions(
                item
            )

            if instruction_item:

                classified_items.append(
                    instruction_item
                )

            classified_items.append(
                _classify_stimulus(
                    stimulus_item
                )
            )

            continue

        # Unknown item types are preserved rather than
        # silently discarded.

        item.metadata[
            "requires_review"
        ] = True

        item.metadata[
            "classification"
        ] = "unknown"

        classified_items.append(
            item
        )

    # =====================================================
    # CONTEXTUAL TEXT-BLOCK CLASSIFICATION
    # =====================================================
    #
    # Local classification above understands each item in
    # isolation. This second pass understands relationships
    # between Text Blocks in final canonical document order.
    #
    # Run only after stimulus splitting is complete so this
    # pass sees the exact sequence that will be exported.

    classified_items = (
        _classify_contextual_text_blocks(
            classified_items
        )
    )

    document.items = (
        classified_items
    )

    return document