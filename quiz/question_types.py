"""
CourseCraft canonical question-type contract.

Every CourseCraft layer should use these canonical names.

Recognition support and Canvas/QTI export support are
intentionally separate. A question may be recognized
before its exporter is available.
"""


# =========================================================
# CANONICAL QUESTION TYPES
# =========================================================

MULTIPLE_CHOICE = "multiple_choice"
MULTIPLE_ANSWER = "multiple_answer"
NUMERIC = "numeric"
TRUE_FALSE = "true_false"
ESSAY = "essay"
FILL_IN_BLANK = "fill_in_blank"
FILE_UPLOAD = "file_upload"
MATCHING = "matching"
ORDERING = "ordering"
CATEGORIZATION = "categorization"


SUPPORTED_QUESTION_TYPES = frozenset(
    {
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
    }
)


# =========================================================
# HUMAN-READABLE LABELS
# =========================================================

QUESTION_TYPE_LABELS = {
    MULTIPLE_CHOICE: "Multiple Choice",
    MULTIPLE_ANSWER: "Multiple Answer",
    NUMERIC: "Numeric",
    TRUE_FALSE: "True/False",
    ESSAY: "Essay",
    FILL_IN_BLANK: "Fill in the Blank",
    FILE_UPLOAD: "File Upload",
    MATCHING: "Matching",
    ORDERING: "Ordering",
    CATEGORIZATION: "Categorization",
}


# =========================================================
# CANVAS QTI TYPES
# =========================================================
#
# These mappings describe types for which CourseCraft
# currently has, or is implementing, a Canvas/QTI
# representation.
#
# Do not invent a Canvas type for interactions until the
# exporter actually supports that representation.
# =========================================================

CANVAS_QTI_TYPES = {
    MULTIPLE_CHOICE: (
        "multiple_choice_question"
    ),

    MULTIPLE_ANSWER: (
        "multiple_answers_question"
    ),

    NUMERIC: (
        "numerical_question"
    ),

    TRUE_FALSE: (
        "true_false_question"
    ),

    ESSAY: (
        "essay_question"
    ),

    FILL_IN_BLANK: (
        "short_answer_question"
    ),

    FILE_UPLOAD: (
        "file_upload_question"
    ),

    MATCHING: (
        "matching_question"
    ),
}


QTI_EXPORTABLE_TYPES = frozenset(
    CANVAS_QTI_TYPES
)


# =========================================================
# TYPE FAMILIES
# =========================================================

CHOICE_TYPES = frozenset(
    {
        MULTIPLE_CHOICE,
        MULTIPLE_ANSWER,
        TRUE_FALSE,
    }
)


OPEN_RESPONSE_TYPES = frozenset(
    {
        ESSAY,
        FILE_UPLOAD,
    }
)


STRUCTURED_RESPONSE_TYPES = frozenset(
    {
        MATCHING,
        ORDERING,
        CATEGORIZATION,
    }
)


ANSWER_REQUIRED_TYPES = frozenset(
    {
        MULTIPLE_CHOICE,
        MULTIPLE_ANSWER,
        NUMERIC,
        TRUE_FALSE,
        FILL_IN_BLANK,
        MATCHING,
        ORDERING,
        CATEGORIZATION,
    }
)


MANUALLY_GRADED_TYPES = frozenset(
    {
        ESSAY,
        FILE_UPLOAD,
    }
)


# =========================================================
# CONFIDENCE
# =========================================================

CONFIDENCE_HIGH = "high"
CONFIDENCE_MEDIUM = "medium"
CONFIDENCE_LOW = "low"


VALID_CONFIDENCE_LEVELS = frozenset(
    {
        CONFIDENCE_HIGH,
        CONFIDENCE_MEDIUM,
        CONFIDENCE_LOW,
    }
)


# =========================================================
# HELPERS
# =========================================================

def normalize_question_type(
    value,
):
    """
    Normalize common CourseCraft/internal aliases into a
    canonical question type.

    Returns None when no supported type can be determined.
    """

    if value is None:
        return None

    normalized = (
        str(value)
        .strip()
        .lower()
        .replace("-", "_")
        .replace("/", "_")
        .replace(" ", "_")
    )

    aliases = {
        "multiple_choice": MULTIPLE_CHOICE,
        "multiple_choice_question": MULTIPLE_CHOICE,
        "mc": MULTIPLE_CHOICE,

        "multiple_answer": MULTIPLE_ANSWER,
        "multiple_answers": MULTIPLE_ANSWER,
        "multiple_answers_question": MULTIPLE_ANSWER,
        "multi_select": MULTIPLE_ANSWER,

        "numeric": NUMERIC,
        "numerical": NUMERIC,
        "numerical_question": NUMERIC,

        "true_false": TRUE_FALSE,
        "true_or_false": TRUE_FALSE,
        "true_false_question": TRUE_FALSE,

        "essay": ESSAY,
        "essay_question": ESSAY,
        "open_response": ESSAY,

        "fill_in_blank": FILL_IN_BLANK,
        "fill_in_the_blank": FILL_IN_BLANK,
        "short_answer": FILL_IN_BLANK,
        "short_answer_question": FILL_IN_BLANK,

        "file_upload": FILE_UPLOAD,
        "file_upload_question": FILE_UPLOAD,

        "matching": MATCHING,
        "matching_question": MATCHING,

        "ordering": ORDERING,
        "order": ORDERING,

        "categorization": CATEGORIZATION,
        "categorisation": CATEGORIZATION,
        "category": CATEGORIZATION,
    }

    canonical = aliases.get(
        normalized
    )

    if (
        canonical
        in SUPPORTED_QUESTION_TYPES
    ):
        return canonical

    return None


def is_supported_question_type(
    question_type,
):
    return (
        normalize_question_type(
            question_type
        )
        in SUPPORTED_QUESTION_TYPES
    )


def is_qti_exportable(
    question_type,
):
    canonical = (
        normalize_question_type(
            question_type
        )
    )

    return (
        canonical
        in QTI_EXPORTABLE_TYPES
    )


def canvas_qti_type(
    question_type,
):
    canonical = (
        normalize_question_type(
            question_type
        )
    )

    return CANVAS_QTI_TYPES.get(
        canonical
    )


def question_type_label(
    question_type,
):
    canonical = (
        normalize_question_type(
            question_type
        )
    )

    if canonical is None:
        return "Unknown"

    return QUESTION_TYPE_LABELS.get(
        canonical,
        "Unknown",
    )


def requires_answer_key(
    question_type,
):
    canonical = (
        normalize_question_type(
            question_type
        )
    )

    return (
        canonical
        in ANSWER_REQUIRED_TYPES
    )


def is_manually_graded(
    question_type,
):
    canonical = (
        normalize_question_type(
            question_type
        )
    )

    return (
        canonical
        in MANUALLY_GRADED_TYPES
    )


def validate_confidence(
    value,
):
    return (
        value
        in VALID_CONFIDENCE_LEVELS
    )