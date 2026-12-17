import re
import hashlib
import html
import uuid

from qti.rich_content import (
    render_content_blocks,
    render_feedback_content_blocks,
)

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
    CANVAS_QTI_TYPES,
    normalize_question_type,
)

from qti.math_renderer import (
    render_prompt,
    render_feedback,
    render_choice,
    validate_question_math,
)

from qti.media import (
    rewrite_local_images,
)


# =========================================================
# CANVAS / QTI CONSTANTS
# =========================================================

QTI_NAMESPACE = (
    'xmlns="http://www.imsglobal.org/xsd/ims_qtiasiv1p2" '
    'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
    'xsi:schemaLocation="'
    'http://www.imsglobal.org/xsd/ims_qtiasiv1p2 '
    'http://www.imsglobal.org/xsd/ims_qtiasiv1p2p1.xsd"'
)

# Backward-compatible local alias.
#
# The authoritative Canvas mapping now lives in
# quiz.question_types.

CANVAS_TYPES = CANVAS_QTI_TYPES

# =========================================================
# BASIC HELPERS
# =========================================================

def xml_escape(value):
    if value is None:
        return ""

    return html.escape(
        str(value),
        quote=True,
    )


def clean_number(value):
    """
    Avoid unnecessary floating-point noise.

    87.0 -> 87
    1.0  -> 1
    """

    if value is None:
        return "0"

    number = float(value)

    if number.is_integer():
        return str(
            int(number)
        )

    return format(
        number,
        ".12g",
    )


def random_ident():
    """
    Canvas-style unique identifier.
    """

    return (
        "g"
        + uuid.uuid4().hex
    )


def hash_ident(value):
    """
    Stable Canvas-style identifier.
    """

    digest = hashlib.md5(
        str(value).encode(
            "utf-8"
        )
    ).hexdigest()

    return (
        "g"
        + digest
    )


def get_points(question):
    if question.get(
        "zero_point"
    ):
        return 0

    points = question.get(
        "points"
    )

    if points is None:
        return 1

    return points


def get_feedback(question):
    """
    Normalize CourseCraft feedback.

    Supported:

        "feedback": "..."

    or:

        "feedback": {
            "general": "...",
            "correct": "...",
            "incorrect": "...",
        }
    """

    feedback = question.get(
        "feedback"
    )

    result = {
        "general": "",
        "correct": "",
        "incorrect": "",
    }

    if not feedback:
        return result

    if isinstance(
        feedback,
        str,
    ):
        result[
            "general"
        ] = feedback

        return result

    if isinstance(
        feedback,
        dict,
    ):
        result[
            "general"
        ] = (
            feedback.get(
                "general"
            )
            or ""
        )

        result[
            "correct"
        ] = (
            feedback.get(
                "correct"
            )
            or ""
        )

        result[
            "incorrect"
        ] = (
            feedback.get(
                "incorrect"
            )
            or ""
        )

    return result


# =========================================================
# XML HELPERS
# =========================================================

def meta_field(
    label,
    entry,
):
    label = xml_escape(
        label
    )

    if (
        entry is None
        or entry == ""
    ):
        return f"""<qtimetadatafield>
  <fieldlabel>{label}</fieldlabel>
  <fieldentry/>
</qtimetadatafield>"""

    return f"""<qtimetadatafield>
  <fieldlabel>{label}</fieldlabel>
  <fieldentry>{xml_escape(entry)}</fieldentry>
</qtimetadatafield>"""


def score_condition(
    condition_xml
):
    return f"""<respcondition continue="No">
  <conditionvar>
    {condition_xml}
  </conditionvar>
  <setvar action="Set" varname="SCORE">100</setvar>
</respcondition>"""


def resprocessing(
    conditions
):
    decvar = (
        "<outcomes>"
        '<decvar maxvalue="100" '
        'minvalue="0" '
        'varname="SCORE" '
        'vartype="Decimal"/>'
        "</outcomes>"
    )

    parts = [
        decvar,
        *conditions,
    ]

    return (
        "<resprocessing>\n"
        + "\n".join(
            parts
        )
        + "\n</resprocessing>"
    )


def feedback_xml(
    identifier,
    text,
    html_content=False,
):
    """
    Render Canvas-compatible item feedback.

    Plain feedback text is XML-escaped.

    CourseCraft-rendered HTML is preserved inside CDATA
    so line breaks, math, images, tables, headings, and
    other rich content remain intact.
    """

    if not text:
        return ""

    if html_content:

        return f"""<itemfeedback ident="{identifier}">
  <flow_mat>
    <material>
      <mattext texttype="text/html"><![CDATA[{text}]]></mattext>
    </material>
  </flow_mat>
</itemfeedback>"""

    return f"""<itemfeedback ident="{identifier}">
  <flow_mat>
    <material>
      <mattext texttype="text/html">{xml_escape(text)}</mattext>
    </material>
  </flow_mat>
</itemfeedback>"""

# =========================================================
# NUMERIC RULES
# =========================================================

def numeric_rule(question):
    """
    Convert CourseCraft numeric fields into
    Canvas-compatible numeric scoring rules.
    """

    answer = question.get(
        "numeric_answer"
    )

    tolerance = question.get(
        "numeric_tolerance"
    )

    numeric_min = question.get(
        "numeric_min"
    )

    numeric_max = question.get(
        "numeric_max"
    )

    # -----------------------------------------------------
    # EXACT ANSWER + TOLERANCE
    # -----------------------------------------------------

    if answer is not None:

        exact = float(
            answer
        )

        margin = abs(
            float(
                tolerance
                if tolerance
                is not None
                else 0
            )
        )

        return {
            "kind": "exact",
            "exact": exact,
            "margin": margin,
            "low": (
                exact
                - margin
            ),
            "high": (
                exact
                + margin
            ),
        }

    # -----------------------------------------------------
    # RANGE
    # -----------------------------------------------------

    if (
        numeric_min
        is not None
        and numeric_max
        is not None
    ):

        return {
            "kind": "range",
            "low": float(
                numeric_min
            ),
            "high": float(
                numeric_max
            ),
        }

    raise ValueError(
        "Numeric question "
        "is missing an answer."
    )


# =========================================================
# CHOICE QUESTIONS
# =========================================================

def choice_question_xml(
    question,
    item_ident,
    answer_base,
    media_registry=None,
):
    question_type = (
        question["type"]
    )

    multiple = (
        question_type
        == "multiple_answer"
    )

    choices = question.get(
        "choices",
        [],
    )

    if not choices:
        raise ValueError(
            f"Question "
            f"{question.get('number')} "
            "has no answer choices."
        )

    response_labels = []

    correct_answer_ids = []
    incorrect_answer_ids = []
    all_answer_ids = []

    for index, choice in enumerate(
        choices
    ):

        answer_id = str(
            answer_base
            + index
            + 1
        )

        all_answer_ids.append(
            answer_id
        )

        choice_html = (
            render_choice(
                choice,
                question,
                media_registry=(
                    media_registry
                ),
            )
        )

        response_labels.append(
            f"""<response_label ident="{answer_id}">
  <material>
    <mattext texttype="text/html"><![CDATA[{choice_html}]]></mattext>
  </material>
</response_label>"""
        )

        if choice.get(
            "correct"
        ):
            correct_answer_ids.append(
                answer_id
            )
        else:
            incorrect_answer_ids.append(
                answer_id
            )

    # -----------------------------------------------------
    # MULTIPLE CHOICE
    # -----------------------------------------------------

    if (
        question_type
        == "multiple_choice"
    ):

        if (
            len(
                correct_answer_ids
            )
            != 1
        ):
            raise ValueError(
                f"Question "
                f"{question.get('number')} "
                "must have exactly "
                "one correct answer."
            )

        condition = (
            '<varequal '
            'respident="response1">'
            f"{correct_answer_ids[0]}"
            "</varequal>"
        )

    # -----------------------------------------------------
    # MULTIPLE ANSWER
    # -----------------------------------------------------

    else:

        if not correct_answer_ids:
            raise ValueError(
                f"Question "
                f"{question.get('number')} "
                "must have at least "
                "one correct answer."
            )

        pieces = []

        for answer_id in (
            correct_answer_ids
        ):
            pieces.append(
                '<varequal '
                'respident="response1">'
                f"{answer_id}"
                "</varequal>"
            )

        for answer_id in (
            incorrect_answer_ids
        ):
            pieces.append(
                "<not>"
                '<varequal '
                'respident="response1">'
                f"{answer_id}"
                "</varequal>"
                "</not>"
            )

        condition = (
            "<and>\n"
            + "\n".join(
                pieces
            )
            + "\n</and>"
        )

    presentation_extra = (
        f"""<response_lid
    ident="response1"
    rcardinality="{'Multiple' if multiple else 'Single'}">
  <render_choice>
    {"".join(response_labels)}
  </render_choice>
</response_lid>"""
    )

    processing = (
        resprocessing(
            [
                score_condition(
                    condition
                )
            ]
        )
    )

    return (
        presentation_extra,
        processing,
        ",".join(
            all_answer_ids
        ),
    )


# =========================================================
# NUMERIC QUESTION
# =========================================================

def numeric_question_xml(
    question
):
    """
    Canvas-compatible numeric response.

    Exact answers include both:

        varequal + absolute margin

    and:

        low/high range

    for broader Canvas compatibility.
    """

    rule = numeric_rule(
        question
    )

    presentation_extra = """<response_str
    ident="response1"
    rcardinality="Single">
  <render_fib fibtype="Decimal">
    <response_label ident="answer1"/>
  </render_fib>
</response_str>"""

    if (
        rule["kind"]
        == "exact"
    ):

        condition = f"""<or>
  <varequal
      respident="response1">{clean_number(rule["exact"])}</varequal>
  <and>
    <vargte
        respident="response1">{clean_number(rule["low"])}</vargte>
    <varlte
        respident="response1">{clean_number(rule["high"])}</varlte>
  </and>
</or>"""

    else:

        condition = f"""<and>
  <vargte respident="response1">{clean_number(rule["low"])}</vargte>
  <varlte respident="response1">{clean_number(rule["high"])}</varlte>
</and>"""

    processing = (
        resprocessing(
            [
                score_condition(
                    condition
                )
            ]
        )
    )

    return (
        presentation_extra,
        processing,
        "1",
    )
# =========================================================
# TRUE / FALSE
# =========================================================

def true_false_question_xml(
    question,
    item_ident,
    answer_base,
):
    choices = (
        question.get(
            "choices"
        )
        or []
    )

    # -----------------------------------------------------
    # NORMALIZE TRUE/FALSE CHOICES
    # -----------------------------------------------------

    if not choices:
        raise ValueError(
            f"Question "
            f"{question.get('number')} "
            "is True/False but has no "
            "answer choices."
        )

    true_choice = None
    false_choice = None

    for choice in choices:

        text = str(
            choice.get(
                "text",
                "",
            )
        ).strip().lower()

        if text == "true":
            true_choice = choice

        elif text == "false":
            false_choice = choice

    if (
        true_choice is None
        or false_choice is None
    ):
        raise ValueError(
            f"Question "
            f"{question.get('number')} "
            "must contain True and False "
            "answer choices."
        )

    correct_count = sum(
        bool(
            choice.get(
                "correct"
            )
        )
        for choice in [
            true_choice,
            false_choice,
        ]
    )

    if correct_count != 1:
        raise ValueError(
            f"Question "
            f"{question.get('number')} "
            "must have exactly one correct "
            "True/False answer."
        )

    # -----------------------------------------------------
    # ANSWER IDS
    # -----------------------------------------------------

    true_id = str(
        answer_base
        + 1
    )

    false_id = str(
        answer_base
        + 2
    )

    true_html = (
        render_choice(
            true_choice,
            question,
        )
    )

    false_html = (
        render_choice(
            false_choice,
            question,
        )
    )

    presentation = f"""<response_lid
    ident="response1"
    rcardinality="Single">
  <render_choice>
    <response_label ident="{true_id}">
      <material>
        <mattext texttype="text/html"><![CDATA[{true_html}]]></mattext>
      </material>
    </response_label>
    <response_label ident="{false_id}">
      <material>
        <mattext texttype="text/html"><![CDATA[{false_html}]]></mattext>
      </material>
    </response_label>
  </render_choice>
</response_lid>"""

    correct_id = (
        true_id
        if true_choice.get(
            "correct"
        )
        else false_id
    )

    processing = resprocessing(
        [
            score_condition(
                f"""<varequal
    respident="response1">{correct_id}</varequal>"""
            )
        ]
    )

    answer_ids = (
        f"{true_id},{false_id}"
    )

    return (
        presentation,
        processing,
        answer_ids,
    )


# =========================================================
# ESSAY
# =========================================================

def essay_question_xml(
    question,
):
    """
    Canvas Essay question.

    Essay questions are manually graded, so there is no
    correct-answer scoring condition.
    """

    presentation = """<response_str
    ident="response1"
    rcardinality="Single">
  <render_fib
      fibtype="String"
      rows="8"
      columns="80">
    <response_label ident="answer1"/>
  </render_fib>
</response_str>"""

    processing = resprocessing(
        []
    )

    return (
        presentation,
        processing,
        "",
    )


# =========================================================
# FILL IN THE BLANK / SHORT ANSWER
# =========================================================

def fill_in_blank_question_xml(
    question,
    answer_base,
):
    """
    Canvas short-answer question.

    CourseCraft's fill_in_blank model may contain:

        accepted_answers = [
            "answer one",
            "answer two",
        ]

    If accepted_answers is unavailable, a source answer
    value may also be used when present.
    """

    accepted_answers = list(
        question.get(
            "accepted_answers"
        )
        or []
    )

    if not accepted_answers:

        raw_answer = (
            question.get(
                "answer"
            )
            or question.get(
                "correct_answer"
            )
        )

        if raw_answer is not None:

            if isinstance(
                raw_answer,
                list,
            ):
                accepted_answers.extend(
                    str(value).strip()
                    for value in raw_answer
                    if str(value).strip()
                )

            else:
                value = str(
                    raw_answer
                ).strip()

                if value:
                    accepted_answers.append(
                        value
                    )

    if not accepted_answers:
        raise ValueError(
            f"Question "
            f"{question.get('number')} "
            "is Fill in the Blank but "
            "has no accepted answer."
        )

    response_ident = (
        "response1"
    )

    presentation = f"""<response_str
    ident="{response_ident}"
    rcardinality="Single">
  <render_fib
      fibtype="String"
      rows="1"
      columns="40">
    <response_label ident="answer1"/>
  </render_fib>
</response_str>"""

    conditions = []

    for answer in accepted_answers:

        conditions.append(
            score_condition(
                f"""<varequal
    respident="{response_ident}"
    case="No">{xml_escape(answer)}</varequal>"""
            )
        )

    processing = resprocessing(
        conditions
    )

    answer_ids = ",".join(
        str(
            answer_base
            + index
            + 1
        )
        for index, _
        in enumerate(
            accepted_answers
        )
    )

    return (
        presentation,
        processing,
        answer_ids,
    )


# =========================================================
# FILE UPLOAD
# =========================================================

def file_upload_question_xml(
    question,
):
    """
    Build the response body for a CourseCraft File Upload
    question.

    File Upload questions are manually graded and therefore
    do not contain automatic response-processing rules.

    Canvas-specific metadata is supplied by
    generate_item_xml().
    """

    # QTI 1.2 does not need a scored answer interaction for
    # a manually graded upload question. Canvas uses the
    # question_type metadata to determine the interaction.

    presentation = ""

    processing = resprocessing(
        []
    )

    return (
        presentation,
        processing,
        "",
    )

# =========================================================
# MATCHING
# =========================================================

def matching_question_xml(
    question,
    answer_base,
):
    pairs = (
        question.get(
            "matching_pairs"
        )
        or []
    )

    if not pairs:
        raise ValueError(
            f"Question "
            f"{question.get('number')} "
            "is Matching but has no "
            "matching pairs."
        )

    left_parts = []
    conditions = []
    answer_ids = []

    right_values = []

    for pair in pairs:

        right = str(
            pair.get(
                "right",
                "",
            )
            or ""
        ).strip()

        if (
            right
            and right
            not in right_values
        ):
            right_values.append(
                right
            )

    right_ids = {
        value: str(
            answer_base
            + index
            + 1
        )
        for index, value
        in enumerate(
            right_values
        )
    }

    for pair_index, pair in enumerate(
        pairs,
        start=1,
    ):

        left = str(
            pair.get(
                "left",
                "",
            )
            or ""
        ).strip()

        right = str(
            pair.get(
                "right",
                "",
            )
            or ""
        ).strip()

        if (
            not left
            or not right
        ):
            raise ValueError(
                f"Question "
                f"{question.get('number')} "
                f"contains incomplete matching "
                f"pair {pair_index}."
            )

        response_ident = (
            f"response_{pair_index}"
        )

        labels = []

        for value in right_values:

            answer_id = (
                right_ids[
                    value
                ]
            )

            labels.append(
                f"""<response_label ident="{answer_id}">
  <material>
    <mattext texttype="text/html"><![CDATA[{xml_escape(value)}]]></mattext>
  </material>
</response_label>"""
            )

        left_parts.append(
            f"""<response_lid
    ident="{response_ident}"
    rcardinality="Single">
  <material>
    <mattext texttype="text/html"><![CDATA[{xml_escape(left)}]]></mattext>
  </material>
  <render_choice>
    {"".join(labels)}
  </render_choice>
</response_lid>"""
        )

        correct_id = (
            right_ids[
                right
            ]
        )

        conditions.append(
            (
                '<varequal '
                f'respident="{response_ident}">'
                f"{correct_id}"
                "</varequal>"
            )
        )

        answer_ids.append(
            correct_id
        )

    if len(
        conditions
    ) == 1:

        condition = (
            conditions[0]
        )

    else:

        condition = (
            "<and>\n"
            + "\n".join(
                conditions
            )
            + "\n</and>"
        )

    processing = resprocessing(
        [
            score_condition(
                condition
            )
        ]
    )

    return (
        "\n".join(
            left_parts
        ),
        processing,
        ",".join(
            answer_ids
        ),
    )

# =========================================================
# STIMULUS HELPERS
# =========================================================

def stimulus_ident(
    quiz_ident,
    stimulus_id,
):
    """
    Stable identifier for a shared rich-content item.
    """

    return hash_ident(
        f"{quiz_ident}:"
        f"stimulus:"
        f"{stimulus_id}"
    )


def stimulus_lookup(
    stimuli,
    quiz_ident,
):
    """
    Build:

        stimulus_1 -> Canvas item ident
        stimulus_2 -> Canvas item ident
        ...
    """

    result = {}

    for stimulus in (
        stimuli
        or []
    ):

        stimulus_id = (
            stimulus.get(
                "id"
            )
        )

        if not stimulus_id:
            continue

        result[
            stimulus_id
        ] = stimulus_ident(
            quiz_ident,
            stimulus_id,
        )

    return result


# =========================================================
# STIMULUS / RICH CONTENT ITEM
# =========================================================

def _question_context_title(
    child_question_ids,
):
    """
    Return a DSL-style Canvas title for shared question
    context using canonical child-question identities.

    Examples:

        question_5
            -> Question 5

        question_5, question_6
            -> Questions 5 and 6

        question_5, question_6, question_7
            -> Questions 5 through 7

    Only consecutive canonical question identities are
    summarized as a range. Otherwise preserve the explicit
    question list rather than inventing continuity.
    """

    numbers = []

    for question_id in (
        child_question_ids
        or []
    ):

        match = re.fullmatch(
            r"question_(\d+)",
            str(
                question_id
                or ""
            ).strip(),
            re.IGNORECASE,
        )

        if not match:
            return None

        numbers.append(
            int(
                match.group(1)
            )
        )

    if not numbers:
        return None

    if len(numbers) == 1:

        return (
            "Question "
            + str(numbers[0])
        )

    if len(numbers) == 2:

        return (
            "Questions "
            + str(numbers[0])
            + " and "
            + str(numbers[1])
        )

    consecutive = all(
        current
        == previous + 1
        for previous, current in zip(
            numbers,
            numbers[1:],
        )
    )

    if consecutive:

        return (
            "Questions "
            + str(numbers[0])
            + " through "
            + str(numbers[-1])
        )

    return (
        "Questions "
        + ", ".join(
            str(number)
            for number in numbers[:-1]
        )
        + ", and "
        + str(numbers[-1])
    )


def generate_stimulus_xml(
    stimulus,
    quiz_ident,
    media_registry=None,
):
    """
    Generate a zero-point Canvas shared-content item.

    Supports both:

        V3 canonical DocumentItem stimuli
        legacy stimulus dictionaries
    """

    # =====================================================
    # CANONICAL DOCUMENT ITEM
    # =====================================================

    if hasattr(
        stimulus,
        "id",
    ):

        stimulus_id = (
            stimulus.id
        )

        metadata = (
            getattr(
                stimulus,
                "metadata",
                {},
            )
            or {}
        )

        semantic_role = (
            metadata.get(
                "semantic_role"
            )
        )

        question_context_title = None

        if (
            semantic_role
            == "question_context"
        ):

            question_context_title = (
                _question_context_title(
                    getattr(
                        stimulus,
                        "child_question_ids",
                        [],
                    )
                )
            )

        title = (
            question_context_title
            or stimulus.title
            or (
                "Shared Content "
                + str(
                    stimulus_id
                )
            )
        )

        # ---------------------------------------------
        # CANVAS STIMULUS TITLE DEDUPLICATION
        # ---------------------------------------------
        #
        # Canvas displays the Stimulus title separately
        # above the rich-content body.
        #
        # Canonical source content may legitimately begin
        # with the same Word heading used as the Stimulus
        # title:
        #
        #     title:
        #         Step 1: Calculate...
        #
        #     content[0]:
        #         Heading: Step 1: Calculate...
        #
        # Rendering both produces a duplicate heading in
        # Canvas. Suppress only the first body heading when
        # it exactly matches the Canvas Stimulus title.
        #
        # Do not remove different headings such as
        # "Directions".

        stimulus_content = list(
            stimulus.content
            or []
        )

        if stimulus_content:

            first_block = (
                stimulus_content[0]
            )

            first_kind = str(
                getattr(
                    first_block,
                    "kind",
                    "",
                )
                or ""
            ).strip().lower()

            first_text = str(
                getattr(
                    first_block,
                    "text",
                    "",
                )
                or ""
            ).strip()

            if (
                first_kind == "heading"
                and first_text
                and first_text
                == str(
                    title
                    or ""
                ).strip()
            ):

                stimulus_content = (
                    stimulus_content[1:]
                )

        content = (
            render_content_blocks(
                stimulus_content,
                media_registry=(
                    media_registry
                ),
            )
        )

    # =====================================================
    # LEGACY DICTIONARY
    # =====================================================

    else:

        stimulus_id = (
            stimulus.get(
                "id"
            )
        )

        title = (
            stimulus.get(
                "title"
            )
            or (
                "Shared Content "
                + str(
                    stimulus_id
                )
            )
        )

        content = str(
            stimulus.get(
                "content",
                "",
            )
            or ""
        )

        if (
            media_registry
            is not None
        ):

            for image_ref in (
                stimulus.get(
                    "assets",
                    [],
                )
                or []
            ):

                media_registry.use_reference(
                    image_ref
                )

            content = (
                rewrite_local_images(
                    content,
                    media_registry,
                )
            )

    # =====================================================
    # VALIDATION
    # =====================================================

    if not stimulus_id:

        raise ValueError(
            "Stimulus is missing an ID."
        )

    if not content.strip():

        raise ValueError(
            f"Stimulus "
            f"{stimulus_id} "
            "has no content."
        )

    # =====================================================
    # IDENTIFIERS
    # =====================================================

    item_ident = (
        stimulus_ident(
            quiz_ident,
            stimulus_id,
        )
    )

    assessment_question_identifier = (
        hash_ident(
            f"{item_ident}:"
            "content"
        )
    )

    # =====================================================
    # METADATA
    # =====================================================

    fields = [
        meta_field(
            "question_type",
            "text_only_question",
        ),

        meta_field(
            "points_possible",
            "0",
        ),

        meta_field(
            "assessment_question_identifierref",
            assessment_question_identifier,
        ),

        meta_field(
            "passage",
            "false",
     ),
    ]

    metadata = (
        "<itemmetadata>\n"
        "<qtimetadata>\n"
        + "\n".join(
            fields
        )
        + "\n</qtimetadata>\n"
        "</itemmetadata>"
    )

    # =====================================================
    # PRESENTATION
    # =====================================================

    presentation = (
        f"""<presentation>
  <material>
    <mattext texttype="text/html"><![CDATA[{content}]]></mattext>
  </material>
</presentation>"""
    )

    return f"""<item
    ident="{item_ident}"
    title="{xml_escape(title)}">
{metadata}
{presentation}
</item>"""

def _text_block_display_title(
    text_block,
):
    """
    Return the learner-facing Canvas title for a canonical
    Text Block.

    Explicit source/canonical titles always win.

    Otherwise contextual semantic roles receive neutral
    presentation labels instead of the generic
    "Instructional Content" fallback.
    """

    explicit_title = str(
        getattr(
            text_block,
            "title",
            "",
        )
        or ""
    ).strip()

    if explicit_title:
        return explicit_title

    metadata = (
        getattr(
            text_block,
            "metadata",
            {},
        )
        or {}
    )

    semantic_role = (
        metadata.get(
            "semantic_role"
        )
    )

    # ---------------------------------------------
    # OBJECTIVE
    # ---------------------------------------------

    if semantic_role == "objective":

        objective_number = (
            metadata.get(
                "objective_number"
            )
        )

        objective_label = (
            metadata.get(
                "objective_label"
            )
            or "Objective"
        )

        if objective_number is not None:

            return (
                str(
                    objective_label
                )
                + " "
                + str(
                    objective_number
                )
            )

    # ---------------------------------------------
    # OBJECTIVE STEP
    # ---------------------------------------------

    if semantic_role == "objective_step":

        objective_number = (
            metadata.get(
                "objective_number"
            )
        )

        objective_label = (
            metadata.get(
                "objective_label"
            )
        )

        step_number = (
            metadata.get(
                "step_number"
            )
        )

        if (
            objective_number is not None
            and step_number is not None
        ):

            if (
                objective_label
                == "Mission Objective"
            ):

                objective_prefix = "MO"

            else:

                objective_prefix = (
                    str(
                        objective_label
                        or "Objective"
                    )
                )

            return (
                objective_prefix
                + " "
                + str(
                    objective_number
                )
                + ", Step "
                + str(
                    step_number
                )
            )

    # ---------------------------------------------
    # SECTION TRANSITION
    # ---------------------------------------------

    if semantic_role == "section_transition":
        return "Transition"

    # ---------------------------------------------
    # DOCUMENT CLOSING
    # ---------------------------------------------

    if semantic_role == "document_closing":
        return "Closing"

    return "Instructional Content"


def generate_text_block_xml(
    text_block,
    quiz_ident,
    media_registry=None,
):
    """
    Generate a zero-point Canvas rich-content item.

    Supports canonical V3 DocumentItem objects while
    retaining dictionary compatibility for older callers.
    """

    # =====================================================
    # CANONICAL DOCUMENT ITEM
    # =====================================================

    if hasattr(
        text_block,
        "id",
    ):

        block_id = (
            text_block.id
        )

        title = (
            _text_block_display_title(
                text_block
            )
        )

        content = (
            render_content_blocks(
                text_block.content,
                media_registry=(
                    media_registry
                ),
            )
        )

    # =====================================================
    # LEGACY DICTIONARY
    # =====================================================

    else:

        block_id = (
            text_block.get(
                "id"
            )
        )

        title = (
            text_block.get(
                "title"
            )
            or "Instructional Content"
        )

        content = str(
            text_block.get(
                "content",
                "",
            )
            or ""
        )

        if media_registry is not None:

            for image_ref in (
                text_block.get(
                    "assets",
                    [],
                )
                or []
            ):

                media_registry.use_reference(
                    image_ref
                )

            content = (
                rewrite_local_images(
                    content,
                    media_registry,
                )
            )

    # =====================================================
    # VALIDATION
    # =====================================================

    if not block_id:

        raise ValueError(
            "Text block is missing an ID."
        )

    if not content.strip():

        raise ValueError(
            f"Text block "
            f"{block_id} "
            "has no content."
        )

    # =====================================================
    # IDENTIFIERS
    # =====================================================

    item_ident = (
        hash_ident(
            f"{quiz_ident}:"
            f"text_block:"
            f"{block_id}"
        )
    )

    assessment_question_identifier = (
        hash_ident(
            f"{item_ident}:content"
        )
    )

    # =====================================================
    # METADATA
    # =====================================================

    fields = [
        meta_field(
            "question_type",
            "text_only_question",
        ),

        meta_field(
            "points_possible",
            "0",
        ),

        meta_field(
            "assessment_question_identifierref",
            assessment_question_identifier,
        ),

        meta_field(
            "passage",
            "true",
        ),
    ]

    metadata = (
        "<itemmetadata>\n"
        "<qtimetadata>\n"
        + "\n".join(
            fields
        )
        + "\n</qtimetadata>\n"
        "</itemmetadata>"
    )

    # =====================================================
    # PRESENTATION
    # =====================================================

    presentation = (
        f"""<presentation>
  <material>
    <mattext texttype="text/html"><![CDATA[{content}]]></mattext>
  </material>
</presentation>"""
    )

    return f"""<item
    ident="{item_ident}"
    title="{xml_escape(title)}">
{metadata}
{presentation}
</item>"""

# =========================================================
# CANVAS GRADED ITEM
# =========================================================

def generate_item_xml(
    question,
    quiz_ident,
    item_index,
    stimulus_idents=None,
    media_registry=None,
):
    # -----------------------------------------------------
    # MATH VALIDATION
    # -----------------------------------------------------

    math_problems = (
        validate_question_math(
            question
        )
    )

    if math_problems:
        raise ValueError(
            f"Question "
            f"{question.get('number')} "
            "contains invalid "
            "mathematical content: "
            + "; ".join(
                math_problems
            )
        )

    question_type = (
        normalize_question_type(
            question.get(
                "type"
            )
        )
    )

    if question_type is None:

        raise ValueError(
            f"Question "
            f"{question.get('number')} "
            "has an unrecognized "
            "question type: "
            f"{question.get('type')}"
        )

    question[
        "type"
    ] = question_type

    source_number = (
        question.get(
            "number"
        )
    )

    export_number = (
        question.get(
            "export_number"
        )
    )

    question_number = (
        export_number
        if export_number is not None
        else (
            source_number
            if source_number is not None
            else item_index + 1
        )
    )

    item_ident = (
        hash_ident(
            f"{quiz_ident}:"
            f"question:"
            f"{question_number}"
        )
    )

    assessment_question_identifier = (
        hash_ident(
            f"{item_ident}:"
            "question"
        )
    )

    answer_base = (
        (
            item_index
            + 1
        )
        * 1000
    )

    # -----------------------------------------------------
    # PRESENTATION + SCORING
    # -----------------------------------------------------

    if question_type in {
        MULTIPLE_CHOICE,
        MULTIPLE_ANSWER,
    }:

        (
            presentation_extra,
            processing,
            answer_ids,
        ) = choice_question_xml(
            question,
            item_ident,
            answer_base,
            media_registry=(
                media_registry
            ),
        )

    elif (
        question_type
        == NUMERIC
    ):

        (
            presentation_extra,
            processing,
            answer_ids,
        ) = numeric_question_xml(
            question
        )

    elif (
        question_type
        == TRUE_FALSE
    ):

        (
            presentation_extra,
            processing,
            answer_ids,
        ) = true_false_question_xml(
            question,
            item_ident,
            answer_base,
        )

    elif (
        question_type
        == ESSAY
    ):

        (
            presentation_extra,
            processing,
            answer_ids,
        ) = essay_question_xml(
            question
        )

    elif (
        question_type
        == FILL_IN_BLANK
    ):

        (
            presentation_extra,
            processing,
            answer_ids,
        ) = fill_in_blank_question_xml(
            question,
            answer_base,
        )

    elif (
        question_type
        == FILE_UPLOAD
    ):

        (
            presentation_extra,
            processing,
            answer_ids,
        ) = file_upload_question_xml(
            question
        )

    elif (
        question_type
        == MATCHING
    ):

        (
            presentation_extra,
            processing,
            answer_ids,
        ) = matching_question_xml(
            question,
            answer_base,
        )

    elif question_type in {
        ORDERING,
        CATEGORIZATION,
    }:

        raise ValueError(
            f"Question "
            f"{question.get('number')} "
            f"is recognized as "
            f"{question_type}, but its "
            "Canvas QTI serializer has "
            "not been implemented yet."
        )

    else:

        raise ValueError(
            f"Question "
            f"{question.get('number')} "
            "cannot be exported because "
            f"its type is {question_type}."
        )

    # -----------------------------------------------------
    # METADATA
    # -----------------------------------------------------
    canvas_question_type = (
        CANVAS_TYPES.get(
            question_type
        )
    )

    if not canvas_question_type:

        raise ValueError(
            f"Question "
            f"{question_number} "
            f"is recognized as "
            f"{question_type}, but no "
            "verified Canvas QTI mapping "
            "is configured for that type."
        )
    
    fields = [

        meta_field(
            "question_type",
            CANVAS_TYPES.get(
                question_type
            ),
        ),
        meta_field(
            "points_possible",
            clean_number(
                get_points(
                    question
                )
            ),
        ),
        meta_field(
            "assessment_question_identifierref",
            assessment_question_identifier,
        ),
        meta_field(
            "calculator_type",
            "none",
        ),
    ]

    if answer_ids:

        fields.append(
            meta_field(
                "original_answer_ids",
                answer_ids,
            )
        )
    # -----------------------------------------------------
    # PARENT STIMULUS
    # -----------------------------------------------------

    parent_stimulus = (
        question.get(
            "parent_stimulus"
        )
    )

    if parent_stimulus:

        if not stimulus_idents:
            raise ValueError(
                f"Question "
                f"{question_number} "
                "references a stimulus "
                "but no stimulus lookup "
                "was provided."
            )

        parent_ident = (
            stimulus_idents.get(
                parent_stimulus
            )
        )

        if not parent_ident:
            raise ValueError(
                f"Question "
                f"{question_number} "
                "references missing "
                f"stimulus "
                f"{parent_stimulus}."
            )

        fields.append(
            meta_field(
                "parent_stimulus_item_ident",
                parent_ident,
            )
        )

    metadata = (
        "<itemmetadata>\n"
        "<qtimetadata>\n"
        + "\n".join(
            fields
        )
        + "\n</qtimetadata>\n"
        "</itemmetadata>"
    )

    # -----------------------------------------------------
    # QUESTION TEXT
    # -----------------------------------------------------

    question_html = (
        render_prompt(
            question
        )
    )

    question_material = (
        f"""<material>
  <mattext texttype="text/html"><![CDATA[{question_html}]]></mattext>
</material>"""
    )

    presentation = (
        "<presentation>\n"
        + question_material
        + "\n"
        + presentation_extra
        + "\n</presentation>"
    )

    # -----------------------------------------------------
    # FEEDBACK
    # -----------------------------------------------------

    feedback = (
        get_feedback(
            question
        )
    )

        # -------------------------------------------------
    # RENDER PLAIN GENERAL FEEDBACK
    # -------------------------------------------------
    #
    # Convert ordinary feedback text into Canvas-ready
    # HTML before QTI serialization. This preserves line
    # breaks and resolves CourseCraft math markers.
    # -------------------------------------------------

    general_feedback_is_html = False

    if feedback[
        "general"
    ]:

        feedback[
            "general"
        ] = (
            render_feedback(
                question
            )
        )

        general_feedback_is_html = True

    # -------------------------------------------------
    # RICH GENERAL FEEDBACK
    # -------------------------------------------------
    #
    # Source Feedback: regions are exported only to
    # Canvas General Feedback (regardless of answer).
    #
    # When structured feedback_parts are available,
    # render them as Canvas-safe HTML so images, tables,
    # math, headings, and text remain in source order.
    # -------------------------------------------------

    source_feedback_parts = (
        question.get(
            "feedback_parts"
        )
        or []
    )

    if source_feedback_parts:

        rendered_general_feedback = (
            render_feedback_content_blocks(
                source_feedback_parts,
                media_registry=(
                    media_registry
                ),
            )
        )

        if rendered_general_feedback:

            feedback[
                "general"
            ] = (
                rendered_general_feedback
            )

            general_feedback_is_html = True

            feedback[
                "correct"
            ] = ""

            feedback[
                "incorrect"
            ] = ""

    feedback_parts = []

    if feedback[
        "correct"
    ]:
        feedback_parts.append(
            feedback_xml(
                "correct_fb",
                feedback[
                    "correct"
                ],
            )
        )

    if feedback[
        "general"
    ]:
        feedback_parts.append(
            feedback_xml(
                "general_fb",
                feedback[
                    "general"
                ],
                html_content=(
                    general_feedback_is_html
                ),
            )
        )

    if feedback[
        "incorrect"
    ]:
        feedback_parts.append(
            feedback_xml(
                "general_incorrect_fb",
                feedback[
                    "incorrect"
                ],
            )
        )

    # -----------------------------------------------------
    # ITEM
    # -----------------------------------------------------

    title = (
        question.get(
            "title"
        )
    )

    if not title:
        title = (
            f"Question "
            f"{question_number}"
        )

    parts = [
        metadata,
        presentation,
        processing,
        *feedback_parts,
    ]

    return f"""<item
    ident="{item_ident}"
    title="{xml_escape(title)}">
{"".join(parts)}
</item>"""


# =========================================================
# FULL ASSESSMENT
# =========================================================

def generate_assessment_xml(
    quiz_data,
    quiz_ident=None,
    settings=None,
    stimuli=None,
    media_registry=None,
    ordered_items=None,
):
    """
    Build complete Canvas QTI.

    When ordered_items is supplied, preserve the canonical
    RichQuizDocument source order exactly:

        text block
        stimulus
        question
        question
        text block
        ...

    When ordered_items is not supplied, retain the legacy
    question + stimulus export behavior.
    """

    if quiz_ident is None:
        quiz_ident = (
            random_ident()
        )

    if settings is None:
        settings = {}

    stimuli = (
        stimuli
        or []
    )

    questions = (
        quiz_data.get(
            "questions",
            [],
        )
    )

    title = (
        quiz_data.get(
            "title",
            "CourseCraft Quiz",
        )
    )

    allowed_attempts = (
        settings.get(
            "allowed_attempts",
            1,
        )
    )

    if (
        allowed_attempts
        < 0
    ):
        attempts_value = (
            "unlimited"
        )
    else:
        attempts_value = (
            str(
                allowed_attempts
            )
        )

    # -----------------------------------------------------
    # STIMULUS LOOKUPS
    # -----------------------------------------------------

    if ordered_items is not None:

        canonical_stimuli = [
            item
            for item in ordered_items
            if getattr(
                item,
                "type",
                None,
            )
            == "stimulus"
        ]

        stimulus_idents = {
            item.id: stimulus_ident(
                quiz_ident,
                item.id,
            )
            for item in canonical_stimuli
            if item.id
        }

        stimuli_by_id = {
            item.id: item
            for item in canonical_stimuli
            if item.id
        }

    else:

        stimulus_idents = (
            stimulus_lookup(
                stimuli,
                quiz_ident,
            )
        )

        stimuli_by_id = {
            stimulus["id"]:
            stimulus

            for stimulus
            in stimuli

            if stimulus.get(
                "id"
            )
        }

    # -----------------------------------------------------
    # ORDERED ITEMS
    # -----------------------------------------------------

    items = []

    # =====================================================
    # CANONICAL V3 ORDERED DOCUMENT
    # =====================================================

    if ordered_items is not None:

        question_index = 0

        for document_item in ordered_items:

            # ---------------------------------------------
            # LEARNER EXPORT POLICY
            # ---------------------------------------------
            #
            # Instructor implementation appendices remain
            # part of the canonical rich document for
            # preservation and future instructor-facing
            # workflows, but they are not learner New Quiz
            # content.

            document_metadata = (
                getattr(
                    document_item,
                    "metadata",
                    {},
                )
                or {}
            )

            if (
                document_metadata.get(
                    "semantic_role"
                )
                == "instructor_appendix"
            ):

                continue

            item_type = getattr(
                document_item,
                "type",
                None,
            )

            # ---------------------------------------------
            # ORDINARY INSTRUCTIONAL CONTENT
            # ---------------------------------------------

            if item_type == "text_block":

                metadata = (
                    getattr(
                        document_item,
                        "metadata",
                        {},
                    )
                    or {}
                )

                # The opening introduction is exported
                # through assessment_meta.xml as Canvas
                # New Quiz Instructions. Do not duplicate
                # it as a gray text-only question item.
                if (
                    metadata.get(
                        "semantic_role"
                    )
                    == "introduction_candidate"
                ):

                    continue

                items.append(
                    generate_text_block_xml(
                        document_item,
                        quiz_ident,
                        media_registry=(
                            media_registry
                        ),
                    )
                )

                continue

            # ---------------------------------------------
            # SHARED QUESTION CONTENT
            # ---------------------------------------------

            if item_type == "stimulus":

                items.append(
                    generate_stimulus_xml(
                        document_item,
                        quiz_ident,
                        media_registry=(
                            media_registry
                        ),
                    )
                )

                continue

            # ---------------------------------------------
            # GRADED QUESTION
            # ---------------------------------------------

            if item_type == "question":

                question = (
                    document_item.question
                )

                if not question:

                    raise ValueError(
                        f"Document item "
                        f"{document_item.id} "
                        "has no question data."
                    )

                items.append(

                    generate_item_xml(
                        question,
                        quiz_ident,
                        question_index,
                        stimulus_idents=(
                            stimulus_idents
                        ),
                        media_registry=(
                            media_registry
                        ),
                    )
                )

                question_index += 1

                continue

            # ---------------------------------------------
            # UNKNOWN DOCUMENT ITEM
            # ---------------------------------------------

            raise ValueError(
                "Unsupported canonical document "
                "item type: "
                + str(
                    item_type
                )
            )

    # =====================================================
    # LEGACY QUESTION + STIMULUS PATH
    # =====================================================

    else:

        emitted_stimuli = set()

        for index, question in enumerate(
            questions
        ):

            parent_id = (
                question.get(
                    "parent_stimulus"
                )
            )

            # ---------------------------------------------
            # EMIT PARENT BEFORE FIRST CHILD
            # ---------------------------------------------

            if (
                parent_id
                and parent_id
                not in emitted_stimuli
            ):

                stimulus = (
                    stimuli_by_id.get(
                        parent_id
                    )
                )

                if stimulus is None:

                    raise ValueError(
                        f"Question "
                        f"{question.get('number')} "
                        "references missing "
                        f"stimulus "
                        f"{parent_id}."
                    )

                items.append(
                    generate_stimulus_xml(
                        stimulus,
                        quiz_ident,
                        media_registry=(
                            media_registry
                        ),
                    )
                )

                emitted_stimuli.add(
                    parent_id
                )

            # ---------------------------------------------
            # GRADED QUESTION
            # ---------------------------------------------

            items.append(
                generate_item_xml(
                    question,
                    quiz_ident,
                    index,
                    stimulus_idents=(
                        stimulus_idents
                    ),
                    media_registry=(
                        media_registry
                    ),
                )
            )

        # ---------------------------------------------
        # ORPHAN / STANDALONE STIMULI
        # ---------------------------------------------

        for stimulus in stimuli:

            stimulus_id = (
                stimulus.get(
                    "id"
                )
            )

            if not stimulus_id:
                continue

            if (
                stimulus_id
                in emitted_stimuli
            ):
                continue

            items.append(
                generate_stimulus_xml(
                    stimulus,
                    quiz_ident,
                    media_registry=(
                        media_registry
                    ),
                )
            )

            emitted_stimuli.add(
                stimulus_id
            )

    items_xml = (
        "\n".join(
            items
        )
    )

    # -----------------------------------------------------
    # ASSESSMENT
    # -----------------------------------------------------

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<questestinterop {QTI_NAMESPACE}>
  <assessment
      ident="{quiz_ident}"
      title="{xml_escape(title)}">

    <qtimetadata>
      <qtimetadatafield>
        <fieldlabel>cc_maxattempts</fieldlabel>
        <fieldentry>{xml_escape(attempts_value)}</fieldentry>
      </qtimetadatafield>
    </qtimetadata>

    <section ident="root_section">
{items_xml}
    </section>

  </assessment>
</questestinterop>
"""