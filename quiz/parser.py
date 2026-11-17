import re
from html import escape


QUESTION_RE = re.compile(
    r"^Question\s+(\d+)\s*$",
    re.IGNORECASE,
)

CHOICE_RE = re.compile(
    r"^([A-Z])[\.\)]\s*(.+)$",
    re.IGNORECASE,
)

TYPE_POINTS_RE = re.compile(
    r"^(Multiple Choice|Multiple Answer|Numeric|True False|True/False|Essay)"
    r"\s*[—\-–]\s*(\d+(?:\.\d+)?)\s*points?\s*$",
    re.IGNORECASE,
)

FEEDBACK_RE = re.compile(
    r"^Feedback\s*:\s*(.*)$",
    re.IGNORECASE,
)

NUMERIC_ANSWER_RE = re.compile(
    r"^Numeric Answer\s*:\s*(.+)$",
    re.IGNORECASE,
)

TOLERANCE_RE = re.compile(
    r"^Tolerance\s*:\s*([+-]?\d+(?:\.\d+)?)"
    r"(?:\s+(absolute|percent|percentage))?\s*$",
    re.IGNORECASE,
)

CORRECT_MARKER_RE = re.compile(
    r"\s*\[CORRECT\]\s*",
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

SINGLE_QUESTION_REF_RE = re.compile(
    r"\bQuestion\s+(\d+)\b",
    re.IGNORECASE,
)


def _normalize_type(value):
    value = str(value or "").strip().lower()

    mapping = {
        "multiple choice": "multiple_choice",
        "multiple answer": "multiple_answer",
        "numeric": "numeric",
        "true false": "true_false",
        "true/false": "true_false",
        "essay": "essay",
    }

    return mapping.get(value, "other")


def _table_to_html(rows):
    if not rows:
        return ""

    parts = [
        '<table border="1" cellpadding="6" cellspacing="0">'
    ]

    parts.append("<thead><tr>")

    for cell in rows[0]:
        parts.append(
            f"<th>{escape(str(cell))}</th>"
        )

    parts.append("</tr></thead>")

    if len(rows) > 1:
        parts.append("<tbody>")

        for row in rows[1:]:
            parts.append("<tr>")

            for cell in row:
                parts.append(
                    f"<td>{escape(str(cell))}</td>"
                )

            parts.append("</tr>")

        parts.append("</tbody>")

    parts.append("</table>")

    return "".join(parts)


def _content_block(block):
    block_type = block.get("type")

    if block_type in {
        "paragraph",
        "heading",
    }:
        return {
            "type": block_type,
            "text": block.get("text", ""),
            "level": block.get("level"),
        }

    if block_type == "image":
        return {
            "type": "image",
            "id": block.get("id"),
            "filename": block.get("filename"),
            "content_type": block.get(
                "content_type"
            ),
            "title": block.get("title"),
            "alt_text": block.get(
                "alt_text"
            ),
        }

    if block_type == "table":
        rows = block.get("rows", [])

        return {
            "type": "table",
            "id": block.get("id"),
            "rows": rows,
            "html": _table_to_html(rows),
        }

    if block_type == "math":
        return {
            "type": "math",
            "id": block.get("id"),
            "latex": block.get(
                "latex",
                "",
            ),
            "marker": (
                "{{"
                + str(block.get("id", ""))
                + "}}"
            ),
        }

    return {
        "type": block_type or "unknown",
        "text": block.get("text", ""),
    }


def _question_numbers(text):
    """
    Extract explicit question associations such as:

    Questions 1-2
    Questions 1 through 2
    Questions 1 to 2
    Questions 1 and 2
    Question 3
    """

    text = str(text or "")

    match = QUESTION_RANGE_RE.search(text)

    if match:
        start = int(match.group(1))
        end = int(match.group(2))

        if end >= start:
            return list(
                range(start, end + 1)
            )

    match = QUESTION_LIST_RE.search(text)

    if match:
        return [
            int(match.group(1)),
            int(match.group(2)),
        ]

    match = SINGLE_QUESTION_REF_RE.search(
        text
    )

    if match:
        return [
            int(match.group(1))
        ]

    return []


def _new_question(number):
    return {
        "number": number,
        "type": None,
        "prompt_parts": [],
        "points": None,
        "choices": [],
        "feedback": None,
        "numeric_answer": None,
        "numeric_tolerance": None,
        "numeric_tolerance_type": None,
        "zero_point": False,
        "requires_review": False,
        "review_reason": None,
        "math": [],
        "assets": [],
        "tables": [],
        "parent_stimulus": None,
    }


def _append_review_reason(
    question,
    reason,
):
    question["requires_review"] = True

    existing = question.get(
        "review_reason"
    )

    if existing:
        question["review_reason"] = (
            existing
            + "; "
            + reason
        )
    else:
        question["review_reason"] = reason


def _finalize_question(question):
    if question is None:
        return None

    prompt_parts = []

    for part in question.pop(
        "prompt_parts",
        [],
    ):
        if isinstance(part, str):
            prompt_parts.append(part)
            continue

        part_type = part.get("type")

        if part_type == "math":
            question["math"].append(
                {
                    "id": part.get("id"),
                    "latex": part.get(
                        "latex",
                        "",
                    ),
                    "location": "prompt",
                }
            )

            prompt_parts.append(
                part.get("marker", "")
            )

        elif part_type == "image":
            question["assets"].append(
                {
                    "id": part.get("id"),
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
            question["tables"].append(
                {
                    "id": part.get("id"),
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
            )

            prompt_parts.append(
                part.get("html", "")
            )

    question["prompt"] = "\n\n".join(
        value
        for value in prompt_parts
        if value
    )

    if not question.get("type"):
        question["type"] = "other"

        _append_review_reason(
            question,
            "Question type could not be determined.",
        )

    if not question["prompt"]:
        _append_review_reason(
            question,
            "Question prompt is empty.",
        )

    return question


def _stimulus_html(parts):
    """
    Render shared stimulus content while preserving
    real tables and image references.
    """

    html = []
    assets = []
    tables = []
    math = []

    for part in parts:
        part_type = part.get("type")

        if part_type in {
            "paragraph",
            "heading",
        }:
            text = part.get(
                "text",
                "",
            )

            if not text:
                continue

            if part_type == "heading":
                level = part.get("level") or 3
                level = min(
                    max(level, 2),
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
                    "id": part.get("id"),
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
            tables.append(
                {
                    "id": part.get("id"),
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
            )

            html.append(
                part.get(
                    "html",
                    "",
                )
            )

        elif part_type == "math":
            math.append(
                {
                    "id": part.get("id"),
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
        "html": "\n".join(html),
        "assets": assets,
        "tables": tables,
        "math": math,
    }


def _build_stimuli(blocks):
    """
    Find rich-content groups that explicitly identify
    the questions they support.

    Example:

        IMAGE
        Figure 1 ... Questions 1-2

    or:

        Data table for Questions 3-4
        TABLE
    """

    stimuli = []

    rich_types = {
        "image",
        "table",
        "math",
    }

    consumed = set()

    for index, block in enumerate(blocks):
        text = str(
            block.get("text", "")
        ).strip()

        numbers = _question_numbers(text)

        if not numbers:
            continue

        nearby = []

        # Look backward a short distance for the resource
        # the caption/instruction describes.
        for pos in range(
            max(0, index - 3),
            index,
        ):
            candidate = blocks[pos]

            if candidate.get("type") in rich_types:
                nearby.append(
                    (
                        pos,
                        _content_block(
                            candidate
                        ),
                    )
                )

        # Also look immediately after the instruction.
        for pos in range(
            index + 1,
            min(len(blocks), index + 4),
        ):
            candidate = blocks[pos]

            if candidate.get(
                "type"
            ) in rich_types:
                nearby.append(
                    (
                        pos,
                        _content_block(
                            candidate
                        ),
                    )
                )

                # One directly associated rich block is
                # normally enough for these fixtures.
                break

        if not nearby:
            continue

        # Avoid creating the same stimulus repeatedly.
        resource_positions = tuple(
            pos
            for pos, _ in nearby
        )

        if all(
            pos in consumed
            for pos in resource_positions
        ):
            continue

        stimulus_parts = []

        # Keep the descriptive/caption line.
        stimulus_parts.append(
            _content_block(block)
        )

        for pos, rich in nearby:
            stimulus_parts.append(rich)
            consumed.add(pos)

        rendered = _stimulus_html(
            stimulus_parts
        )

        stimuli.append(
            {
                "id": (
                    f"stimulus_{len(stimuli) + 1}"
                ),
                "type": "stimulus",
                "title": (
                    f"Shared content for "
                    f"Questions "
                    f"{', '.join(map(str, numbers))}"
                ),
                "question_numbers": numbers,
                "content": rendered["html"],
                "assets": rendered[
                    "assets"
                ],
                "tables": rendered[
                    "tables"
                ],
                "math": rendered[
                    "math"
                ],
            }
        )

    return stimuli, consumed


def parse_structured_document(extracted):
    """
    Fast deterministic DOCX -> quiz parser.

    No AI or network calls are made.

    Shared images/tables are represented as stimuli,
    with child questions linked through parent_stimulus.
    """

    blocks = extracted.get(
        "blocks",
        [],
    )

    assets = extracted.get(
        "assets",
        [],
    )

    title = None

    for block in blocks:
        if (
            block.get("type") == "heading"
            and str(
                block.get("text", "")
            ).strip()
        ):
            title = str(
                block.get("text")
            ).strip()
            break

    if title is None:
        title = "CourseCraft Quiz"

    stimuli, consumed_rich = (
        _build_stimuli(blocks)
    )

    stimulus_by_question = {}

    for stimulus in stimuli:
        for number in stimulus[
            "question_numbers"
        ]:
            stimulus_by_question[
                number
            ] = stimulus["id"]

    questions = []
    content_blocks = []

    current = None

    for index, block in enumerate(blocks):
        block_type = block.get("type")

        # Rich content already represented by a shared
        # stimulus must not accidentally attach itself to
        # the previous question.
        if (
            index in consumed_rich
            and block_type in {
                "image",
                "table",
                "math",
            }
        ):
            continue

        if block_type in {
            "image",
            "table",
            "math",
        }:
            rich = _content_block(block)

            if current is not None:
                current[
                    "prompt_parts"
                ].append(rich)
            else:
                content_blocks.append(rich)

            continue

        text = str(
            block.get("text", "")
        ).strip()

        if not text:
            continue

        # Don't duplicate the quiz title.
        if (
            title == text
            and not questions
            and current is None
        ):
            continue

        question_match = (
            QUESTION_RE.match(text)
        )

        if question_match:
            finished = _finalize_question(
                current
            )

            if finished:
                questions.append(finished)

            number = int(
                question_match.group(1)
            )

            current = _new_question(
                number
            )

            current[
                "parent_stimulus"
            ] = stimulus_by_question.get(
                number
            )

            continue

        if current is None:
            content_blocks.append(
                _content_block(block)
            )
            continue

        type_match = (
            TYPE_POINTS_RE.match(text)
        )

        if type_match:
            current["type"] = (
                _normalize_type(
                    type_match.group(1)
                )
            )

            points = float(
                type_match.group(2)
            )

            current["points"] = (
                int(points)
                if points.is_integer()
                else points
            )

            current["zero_point"] = (
                points == 0
            )

            continue

        feedback_match = (
            FEEDBACK_RE.match(text)
        )

        if feedback_match:
            current["feedback"] = (
                feedback_match.group(
                    1
                ).strip()
                or None
            )
            continue

        numeric_match = (
            NUMERIC_ANSWER_RE.match(
                text
            )
        )

        if numeric_match:
            raw = numeric_match.group(
                1
            ).strip()

            try:
                value = float(raw)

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

        tolerance_match = (
            TOLERANCE_RE.match(text)
        )

        if tolerance_match:
            value = float(
                tolerance_match.group(1)
            )

            current[
                "numeric_tolerance"
            ] = (
                int(value)
                if value.is_integer()
                else value
            )

            tolerance_type = (
                tolerance_match.group(2)
                or "absolute"
            ).lower()

            if tolerance_type == "percentage":
                tolerance_type = "percent"

            current[
                "numeric_tolerance_type"
            ] = tolerance_type

            continue

        choice_match = (
            CHOICE_RE.match(text)
        )

        if choice_match:
            choice_text = (
                choice_match.group(
                    2
                ).strip()
            )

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

            current[
                "choices"
            ].append(
                {
                    "text": choice_text,
                    "correct": correct,
                }
            )

            continue

        # Caption/instruction lines used to define a
        # stimulus should not leak into the previous
        # question's prompt.
        if (
            _question_numbers(text)
            and any(
                text in stimulus["content"]
                for stimulus in stimuli
            )
        ):
            continue

        current[
            "prompt_parts"
        ].append(text)

    finished = _finalize_question(
        current
    )

    if finished:
        questions.append(finished)

    return {
        "title": title,
        "questions": questions,
        "stimuli": stimuli,
        "content_blocks": content_blocks,
        "assets": assets,
    }
