import json
import os
import tempfile

import streamlit as st

from ai.client import ask_asu_ai
from document.chunker import chunk_document
from document.extractor import (
    extract_docx_with_assets,
    extract_docx_structured,
)

from document.cloud_grouped_renderer import (
    resolve_grouped_drawings_cloud,
)
from quiz.parser import parse_structured_document
from quiz.validator import validate_quiz
from quiz.document_builder import (
    build_rich_document,
)
from quiz.document_classifier import (
    classify_rich_document,
)
from quiz.normalizer import normalize_quiz
from qti.package import create_qti_package
from qti.validator import validate_qti_package
from ui.math_renderer import render_question_preview


PROMPT_PATH = "prompts/quiz_converter.txt"

st.set_page_config(
    page_title="CourseCraft",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="collapsed",
)

# -----------------------------------------------------------------------------
# Session state
# -----------------------------------------------------------------------------
if "workspace" not in st.session_state:
    st.session_state.workspace = "Create"
if "selected_question" not in st.session_state:
    st.session_state.selected_question = 0

# -----------------------------------------------------------------------------
# Pastel design system
# -----------------------------------------------------------------------------
st.markdown(
    """
    <style>
    :root {
        --cc-ink: #2f2a35;
        --cc-muted: #746d7a;
        --cc-bg: #fffaf7;
        --cc-card: #ffffff;
        --cc-pink: #f7dce7;
        --cc-pink-strong: #d96f9d;
        --cc-blue: #dcecfb;
        --cc-blue-strong: #5d8fb8;
        --cc-yellow: #fff0bd;
        --cc-yellow-strong: #b88a24;
        --cc-lilac: #ebe3f7;
        --cc-green: #dff1e4;
        --cc-border: #e9e0e5;
    }

    .stApp { background: var(--cc-bg); color: var(--cc-ink); }
    header[data-testid="stHeader"] { background: rgba(255,250,247,.94); }
    section[data-testid="stSidebar"] { display: none; }

    .block-container {
        max-width: 1500px;
        padding-top: 3.5rem !important;
        padding-bottom: 4rem !important;
        padding-left: 3.5rem !important;
        padding-right: 3.5rem !important;
    }

    h1, h2, h3 { color: var(--cc-ink); letter-spacing: -0.025em; }
    h1 { font-size: 2.35rem !important; font-weight: 760 !important; }
    h2 { font-size: 1.45rem !important; font-weight: 720 !important; }
    h3 { font-size: 1.05rem !important; font-weight: 700 !important; }
    p, label, .stCaption { color: var(--cc-muted); }

    div.stButton > button, div.stDownloadButton > button {
        min-height: 3rem !important;
        height: auto !important;
        padding: 0.7rem 1rem !important;
        line-height: 1.2 !important;
        order-radius: 12px !important;
        font-weight: 650 !important;
    }
    div.stButton > button p,
    div.stDownloadButton > button p {
        margin: 0 !important;
        padding: 0 !important;
        line-height: 1.25 !important;
        overflow: visible !important;
    }
    div.stButton > button > div,
    div.stDownloadButton > button > div {
        overflow: visible !important;
    }
    div.stButton > button:hover, div.stDownloadButton > button:hover {
        border-color: #cdbfc7;
        color: var(--cc-ink);
    }
    /* =====================================================
       PRIMARY ACTION BUTTONS
       ===================================================== */

    div.stButton > button[kind="primary"],
    div.stDownloadButton > button[kind="primary"] {
        background-color: #d66b9a !important;
        border: 1px solid #d66b9a !important;
        color: #ffffff !important;
        font-weight: 700 !important;
    }

    /* Force Streamlit's inner text to white */
    div.stButton > button[kind="primary"] *,
    div.stDownloadButton > button[kind="primary"] * {
        color: #ffffff !important;
    }

    /* Hover */
    div.stButton > button[kind="primary"]:hover,
    div.stDownloadButton > button[kind="primary"]:hover {
        background-color: #c85b8c !important;
        border-color: #c85b8c !important;
        color: #ffffff !important;
    }

    div.stButton > button[kind="primary"]:hover *,
    div.stDownloadButton > button[kind="primary"]:hover * {
        color: #ffffff !important;
    }

    /* Active / clicked */
    div.stButton > button[kind="primary"]:active,
    div.stDownloadButton > button[kind="primary"]:active {
        background-color: #b94f7d !important;
        border-color: #b94f7d !important;
        color: #ffffff !important;
    }
    div[data-testid="stMetric"] {
        background: #fff;
        border: 1px solid var(--cc-border);
        border-radius: 16px;
        padding: 1rem 1.1rem;
    }
    div[data-testid="stMetricLabel"] { color: var(--cc-muted); }
    div[data-testid="stMetricValue"] { color: var(--cc-ink); }

    section[data-testid="stFileUploaderDropzone"] {
        background: #fff;
        border: 2px dashed #d9c7d0;
        border-radius: 20px;
        padding: 2.1rem 1.4rem;
    }
    section[data-testid="stFileUploaderDropzone"]:hover {
        border-color: var(--cc-pink-strong);
        background: #fffdfd;
    }

    div[data-baseweb="input"] > div,
    div[data-baseweb="textarea"] > div {
        border-radius: 12px;
        border-color: var(--cc-border);
        background: #fff;
    }

    div[data-testid="stAlert"] { border-radius: 14px; }
    div[data-testid="stStatusWidget"] { border-radius: 16px; }

    .cc-brand {
        font-size: 1.45rem;
        font-weight: 800;
        color: var(--cc-ink);
        letter-spacing: -0.03em;
        padding-top: .35rem;
    }
    .cc-kicker {
        font-size: .78rem;
        font-weight: 800;
        letter-spacing: .09em;
        text-transform: uppercase;
        color: var(--cc-pink-strong);
        margin-bottom: .35rem;
    }
    .cc-subtitle {
        font-size: 1.03rem;
        color: var(--cc-muted);
        max-width: 720px;
        margin-top: -.35rem;
        margin-bottom: 1.5rem;
        line-height: 1.6;
    }
    .cc-card {
        background: #fff;
        border: 1px solid var(--cc-border);
        border-radius: 18px;
        padding: 1.25rem 1.35rem;
        margin: .6rem 0 1rem;
    }
    .cc-pink { background: var(--cc-pink); }
    .cc-blue { background: var(--cc-blue); }
    .cc-yellow { background: var(--cc-yellow); }
    .cc-green { background: var(--cc-green); }
    .cc-lilac { background: var(--cc-lilac); }
    .cc-card-title { font-weight: 760; color: var(--cc-ink); margin-bottom: .25rem; }
    .cc-small { color: var(--cc-muted); font-size: .9rem; line-height: 1.5; }
    .cc-pill {
        display: inline-block;
        padding: .35rem .7rem;
        border-radius: 999px;
        background: var(--cc-blue);
        color: #416c8f;
        font-size: .78rem;
        font-weight: 760;
    }
    .cc-step {
        border-radius: 14px;
        padding: .75rem .85rem;
        text-align: center;
        font-weight: 700;
        font-size: .9rem;
        border: 1px solid var(--cc-border);
        background: #fff;
        color: var(--cc-muted);
    }
    .cc-step-active {
        background: var(--cc-blue);
        color: #416c8f;
        border-color: #c6dff4;
    }
    .cc-divider { height: 1px; background: var(--cc-border); margin: 1.4rem 0; }

    @media (max-width: 700px) {
        .block-container { padding-left: 1rem; padding-right: 1rem; }
        h1 { font-size: 1.9rem !important; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
def pretty_type(question_type):
    return {
        "multiple_choice": "Multiple Choice",
        "multiple_answer": "Multiple Answer",
        "numeric": "Numeric",
    }.get(question_type, (question_type or "Question").replace("_", " ").title())


def question_points(question):
    if question.get("zero_point"):
        return 0
    points = question.get("points")
    return 1 if points is None else points


def reset_quiz():
    for key in [
        "quiz_data",
        "qti_zip",
        "qti_filename",
        "qti_validation_results",
        "qti_validation_warnings",
    ]:
        st.session_state.pop(
            "quiz_data",
            None,
        )

        st.session_state.pop(
            "document_assets",
            None,
        )

        st.session_state.pop(
            "rich_document",
            None,
        )

        st.session_state.pop(
            "qti_zip",
            None,
        )

        st.session_state.pop(
            "qti_filename",
            None,
        )
    st.session_state.selected_question = 0
    st.session_state.workspace = "Create"


def reconcile_answer_flags(question):
    """Use explicit correct_answers text when AI choice flags conflict."""
    choices = question.get("choices") or []
    correct_answers = question.get("correct_answers") or []
    if not choices or not correct_answers:
        return question

    normalized_answers = {
        str(answer).strip().casefold() for answer in correct_answers if answer is not None
    }
    matched = 0
    for choice in choices:
        text = str(choice.get("text", "")).strip().casefold()
        is_correct = text in normalized_answers
        choice["correct"] = is_correct
        matched += int(is_correct)

    if matched:
        question["_answer_flags_reconciled"] = True
    return question


def prepare_quiz(quiz_data):
    for question in quiz_data.get("questions", []):
        reconcile_answer_flags(question)
    return normalize_quiz(quiz_data)

def assign_question_identity(
    questions,
):
    """
    Assign stable occurrence and export identities.

    number:
        Original source-document question number.

    source_index:
        Zero-based question occurrence in document order.

    export_number:
        One-based globally unique question number used by
        CourseCraft's canonical/export workflow.
    """

    for source_index, question in enumerate(
        questions
    ):

        question[
            "source_index"
        ] = source_index

        question[
            "export_number"
        ] = source_index + 1

    return questions

def refresh_question_review_state(
    question,
):
    """
    Recalculate answer-key review state after a user
    edits a question in the Review workspace.
    """

    qtype = question.get(
        "type"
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

    missing_answer = False
    reason = None

    # =====================================================
    # MULTIPLE CHOICE
    # =====================================================

    if qtype == "multiple_choice":

        if not choices:

            missing_answer = True

            reason = (
                "No answer choices were found."
            )

        elif len(
            correct_choices
        ) != 1:

            missing_answer = True

            reason = (
                "Select exactly one correct answer."
            )

    # =====================================================
    # MULTIPLE ANSWER
    # =====================================================

    elif qtype == "multiple_answer":

        if not choices:

            missing_answer = True

            reason = (
                "No answer choices were found."
            )

        elif not correct_choices:

            missing_answer = True

            reason = (
                "Select at least one correct answer."
            )

    # =====================================================
    # TRUE / FALSE
    # =====================================================

    elif qtype == "true_false":

        if not choices:

            missing_answer = True

            reason = (
                "True/False answer choices "
                "were not found."
            )

        elif len(
            correct_choices
        ) != 1:

            missing_answer = True

            reason = (
                "Select the correct "
                "True/False answer."
            )

    # =====================================================
    # FILL IN THE BLANK
    # =====================================================

    elif qtype == "fill_in_blank":

        accepted_answers = (
            question.get(
                "accepted_answers"
            )
            or []
        )

        accepted_answers = [
            str(answer).strip()
            for answer in accepted_answers
            if str(answer).strip()
        ]

        question[
            "accepted_answers"
        ] = accepted_answers

        if not accepted_answers:

            missing_answer = True

            reason = (
                "Enter at least one "
                "accepted answer."
            )

    # =====================================================
    # NUMERIC
    # =====================================================

    elif qtype == "numeric":

        # Numeric is handled separately because None must
        # not silently become the number zero.
        return question

    # =====================================================
    # ESSAY / FILE UPLOAD
    # =====================================================

    elif qtype in {
        "essay",
        "file_upload",
    }:

        missing_answer = False

    # =====================================================
    # UPDATE STATE
    # =====================================================

    if missing_answer:

        question[
            "requires_review"
        ] = True

        question[
            "review_reason"
        ] = reason

    elif qtype in {
        "multiple_choice",
        "multiple_answer",
        "true_false",
        "fill_in_blank",
        "essay",
        "file_upload",
    }:

        question[
            "requires_review"
        ] = False

        question[
            "review_reason"
        ] = None

    return question

def synchronize_reviewed_questions(
    rich_document,
    reviewed_questions,
):
    """
    Copy reviewed quiz questions into the canonical
    RichQuizDocument while preserving document order,
    stimuli, text blocks, and restarted source numbering.

    Prefer source_index as the unique occurrence identity.
    Fall back to export_number, then source number for
    older/default documents.
    """

    if rich_document is None:
        return None

    def question_identity(
        question,
    ):
        source_index = question.get(
            "source_index"
        )

        if source_index is not None:
            return (
                "source_index",
                source_index,
            )

        export_number = question.get(
            "export_number"
        )

        if export_number is not None:
            return (
                "export_number",
                export_number,
            )

        number = question.get(
            "number"
        )

        if number is not None:
            return (
                "number",
                number,
            )

        return None

    reviewed_by_identity = {}

    for question in reviewed_questions:

        identity = question_identity(
            question
        )

        if identity is None:
            continue

        reviewed_by_identity[
            identity
        ] = question

    for item in rich_document.items:

        if item.type != "question":
            continue

        if not item.question:
            continue

        identity = question_identity(
            item.question
        )

        if identity is None:
            continue

        reviewed = (
            reviewed_by_identity.get(
                identity
            )
        )

        if reviewed is None:
            continue

        item.question = reviewed

    return rich_document

def quiz_issues(questions):
    issues = []

    for question in questions:

        number = question.get(
            "number"
        )

        source_index = question.get(
            "source_index"
        )

        export_number = question.get(
            "export_number"
        )

        qtype = question.get(
            "type"
        )

        def add_issue(message):
            issues.append(
                {
                    "number": number,
                    "source_index": source_index,
                    "export_number": export_number,
                    "message": message,
                }
            )

        if not str(
            question.get(
                "prompt"
            )
            or ""
        ).strip():

            add_issue(
                "Question text is missing."
            )

            continue

        if qtype in {
            "multiple_choice",
            "multiple_answer",
        }:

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

            if not choices:

                add_issue(
                    "No answer choices were found."
                )

            elif (
                qtype
                == "multiple_choice"
                and correct_count != 1
            ):

                add_issue(
                    "Multiple Choice needs exactly "
                    "one correct answer."
                )

            elif (
                qtype
                == "multiple_answer"
                and correct_count < 1
            ):

                add_issue(
                    "Multiple Answer needs at least "
                    "one correct answer."
                )

        elif (
            qtype == "numeric"
            and question.get(
                "numeric_answer"
            )
            is None
        ):

            add_issue(
                "Numeric answer is missing."
            )

    return issues


def go_to(name):
    st.session_state.workspace = name
    st.rerun()


# -----------------------------------------------------------------------------
# Top navigation
# -----------------------------------------------------------------------------
brand_col, new_col, review_col, validate_col, export_col = st.columns([2.5, 1, 1, 1, 1])
with brand_col:
    st.markdown('<div class="cc-brand">CourseCraft</div>', unsafe_allow_html=True)
with new_col:
    if st.button("New Quiz", use_container_width=True):
        reset_quiz()
        st.rerun()
with review_col:
    if st.button("Review", use_container_width=True, disabled="quiz_data" not in st.session_state):
        go_to("Review")
with validate_col:
    if st.button("Validate", use_container_width=True, disabled="quiz_data" not in st.session_state):
        go_to("Validate")
with export_col:
    if st.button("Export", use_container_width=True, disabled="quiz_data" not in st.session_state):
        go_to("Export")

step_names = ["Create", "Review", "Validate", "Export"]
step_cols = st.columns(4)
for idx, name in enumerate(step_names, start=1):
    active = st.session_state.workspace == name
    cls = "cc-step cc-step-active" if active else "cc-step"
    step_cols[idx - 1].markdown(
        f'<div class="{cls}">{idx}&nbsp;&nbsp;{name}</div>',
        unsafe_allow_html=True,
    )

st.markdown('<div class="cc-divider"></div>', unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# Create
# -----------------------------------------------------------------------------
if st.session_state.workspace == "Create":
    st.markdown('<div class="cc-kicker">Start a new quiz</div>', unsafe_allow_html=True)
    st.title("Create a Canvas Quiz")
    st.markdown(
        '<div class="cc-subtitle">Upload a Word document and CourseCraft will identify the quiz questions, prepare them for review, and build a Canvas New Quiz package.</div>',
        unsafe_allow_html=True,
    )

    info1, info2, info3 = st.columns(3)
    info1.markdown('<div class="cc-card cc-blue"><div class="cc-card-title">1. Upload</div><div class="cc-small">Choose your curriculum or assignment document.</div></div>', unsafe_allow_html=True)
    info2.markdown('<div class="cc-card cc-pink"><div class="cc-card-title">2. Review</div><div class="cc-small">Check questions, answers, points, and feedback.</div></div>', unsafe_allow_html=True)
    info3.markdown('<div class="cc-card cc-yellow"><div class="cc-card-title">3. Export</div><div class="cc-small">Validate and download a Canvas-ready QTI package.</div></div>', unsafe_allow_html=True)

    st.subheader("Upload your curriculum")
    st.caption("Word documents (.docx) are supported in this version.")
    uploaded_file = st.file_uploader(
        "Upload Word document",
        type=["docx"],
        label_visibility="collapsed",
    )

    if uploaded_file:
        size_mb = uploaded_file.size / (1024 * 1024)
        file_col, action_col = st.columns([4, 1.4], vertical_alignment="center")
        with file_col:
            st.markdown(
                f'<div class="cc-card cc-lilac"><div class="cc-card-title">{uploaded_file.name}</div><div class="cc-small">{size_mb:.1f} MB · Ready to analyze</div></div>',
                unsafe_allow_html=True,
            )
        with action_col:
            analyze = st.button("Analyze Document", type="primary", use_container_width=True)

        if analyze:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as temp_file:
                temp_file.write(uploaded_file.getbuffer())
                temp_path = temp_file.name

            try:
                status = st.status("Preparing your quiz", expanded=True)
                status.write("Reading the Word document...")
                extracted = extract_docx_structured(
                    temp_path
                )

                # =========================================
                # ORIGINAL SOURCE DOCUMENT IDENTITY
                # =========================================
                #
                # Streamlit stores the uploaded DOCX in a
                # temporary local file so python-docx and
                # grouped-drawing processing can read it.
                #
                # That temporary filename is an
                # implementation detail and must never
                # become the Canvas quiz title or exported
                # package name.
                #
                # Preserve the actual filename selected by
                # the user for downstream quiz metadata.

                extracted[
                    "source_filename"
                ] = uploaded_file.name

                # =========================================
                # CLOUD-SAFE GROUPED WORD DRAWINGS
                # =========================================
                #
                # Resolve Word-native grouped DrawingML
                # visuals before parsing, validation, V3,
                # review, or QTI export.
                #
                # Ordinary documents with no grouped
                # drawings return immediately without
                # invoking LibreOffice.

                status.write(
                    "Resolving complex Word graphics..."
                )

                grouped_resolution = (
                    resolve_grouped_drawings_cloud(
                        temp_path,
                        extracted,
                    )
                )

                extracted = grouped_resolution[
                    "extracted"
                ]

                grouped_diagnostics = (
                    grouped_resolution[
                        "diagnostics"
                    ]
                )

                # =========================================
                # DOCUMENT-LEVEL REVIEW ISSUES
                # =========================================
                #
                # Recoverable source-document problems
                # should survive analysis and appear in
                # Review/Validate rather than terminating
                # the entire quiz conversion.

                st.session_state.document_review_issues = (
                    list(
                        grouped_diagnostics.get(
                            "review_issues",
                            [],
                        )
                        or []
                    )
                )

                grouped_count = (
                    grouped_diagnostics.get(
                        "grouped_drawings",
                        0,
                    )
                )

                if grouped_count:

                    status.write(
                        "Resolved "
                        f"{grouped_diagnostics.get('final_rendered', 0)} "
                        "complex Word graphic(s)."
                    )

                    grouped_review_issues = (
                        grouped_diagnostics.get(
                            "review_issues",
                            [],
                        )
                        or []
                    )

                    if grouped_review_issues:

                        status.write(
                            "Found "
                            f"{len(grouped_review_issues)} "
                            "graphic(s) that need review. "
                            "The rest of the document will "
                            "continue processing."
                        )

                    if grouped_diagnostics.get(
                        "second_pass_required"
                    ):

                        status.write(
                            "Recovered "
                            f"{len(grouped_diagnostics.get('recovery_ids', []))} "
                            "graphic(s) using layout-safe rendering."
                        )

                # =========================================
                # V2 — QUESTION / CANVAS PIPELINE
                # =========================================

                status.write(
                    "Structuring questions and shared content..."
                )

                parsed = parse_structured_document(
                    extracted
                )

                # =========================================
                # CANONICAL QUESTION IDENTITY
                # =========================================
                #
                # Establish unique occurrence/export
                # identity before validation so legitimate
                # restarted source numbering is accepted.
                # =========================================

                assign_question_identity(
                    parsed.get(
                        "questions",
                        [],
                    )
                )

                validation = validate_quiz(
                    parsed,
                    available_assets=extracted["assets"],
                )

                if validation["errors"]:
                    messages = "\n".join(
                        "- " + item["message"]
                        for item in validation["errors"]
                    )

                    raise ValueError(
                        "Document needs review before it can "
                        "be converted:\n"
                        + messages
                    )

                quiz_data = prepare_quiz(
                    {
                        "title": (
                            parsed.get("title")
                            or os.path.splitext(
                                uploaded_file.name
                            )[0]
                        ),
                        "questions": parsed[
                            "questions"
                        ],
                    }
                )



                # =========================================
                # V3 — RICH DOCUMENT PIPELINE
                # =========================================

                status.write(
                    "Understanding document layout..."
                )

                rich_document = (
                    build_rich_document(
                        extracted
                    )
                )

                rich_document = (
                    classify_rich_document(
                        rich_document
                    )
                )

                # =========================================
                # SESSION STATE
                # =========================================

                st.session_state.rich_document = (
                    rich_document
                )

                st.session_state.document_assets = (
                    extracted["assets"]
                )

                st.session_state.document_stimuli = (
                    parsed.get(
                        "stimuli",
                        [],
                    )
                )

                st.session_state.fast_validation = (
                    validation
                )

                st.session_state.quiz_data = quiz_data
                st.session_state.selected_question = 0
                st.session_state.pop("qti_zip", None)
                st.session_state.pop("qti_filename", None)
                status.update(label="Quiz ready for review", state="complete", expanded=False)
                go_to("Review")
            except Exception as error:
                st.error("CourseCraft could not finish analyzing this document.")
                st.caption("Your document was not exported. You can retry the analysis after checking the error below.")
                st.exception(error)
            finally:
                if os.path.exists(temp_path):
                    os.remove(temp_path)

# -----------------------------------------------------------------------------
# Review
# -----------------------------------------------------------------------------
elif st.session_state.workspace == "Review":
    quiz = st.session_state.quiz_data

    document_assets = st.session_state.get(
        "document_assets",
        [],
    )

    document_stimuli = st.session_state.get(
        "document_stimuli",
        [],
    )

    if "quiz_data" not in st.session_state:
        st.warning("Upload and analyze a document first.")
    else:
        quiz = st.session_state.quiz_data
        questions = quiz.get("questions", [])

        # =================================================
        # QUESTION TYPE DIAGNOSTICS
        # =================================================

        unsupported_questions = [
            question
            for question in questions
            if question.get("type") == "other"
        ]

        if unsupported_questions:

            st.warning(
                f"{len(unsupported_questions)} question(s) "
                "need type review before Canvas export."
            )

            with st.expander(
                "Review unrecognized question types",
                expanded=True,
            ):

                st.caption(
                    "CourseCraft preserved these items "
                    "instead of guessing their Canvas "
                    "question type."
                )

                for question in unsupported_questions:

                    number = question.get(
                        "number"
                    )

                    prompt = str(
                        question.get(
                            "prompt",
                            "",
                        )
                        or ""
                    )

                    st.markdown(
                        f"#### Question {number}"
                    )

                    st.write(
                        prompt
                        if prompt
                        else "(No prompt detected)"
                    )

                    st.caption(
                        "Detected type: other"
                    )

                    choices = (
                        question.get(
                            "choices"
                        )
                        or []
                    )

                    if choices:

                        st.write(
                            "Detected choices:"
                        )

                        for choice in choices:

                            marker = (
                                "✓"
                                if choice.get(
                                    "correct"
                                )
                                else "•"
                            )

                            st.write(
                                marker,
                                choice.get(
                                    "text",
                                    "",
                                ),
                            )

                    feedback = question.get(
                        "feedback"
                    )

                    if feedback:

                        st.write(
                            "Feedback:",
                            feedback,
                        )

                    st.divider()
                    
        with st.expander(
            "Question type diagnostics",
            expanded=False,
        ):
            for question in questions:

                st.write(
                    {
                        "number": question.get(
                            "number"
                        ),
                        "type": question.get(
                            "type"
                        ),
                        "prompt": str(
                            question.get(
                                "prompt",
                                "",
                            )
                        )[:250],
                        "requires_review": (
                            question.get(
                                "requires_review",
                                False,
                            )
                        ),
                        "review_reason": (
                            question.get(
                                "review_reason"
                            )
                        ),
                    }
                )
        total_points = sum(question_points(q) for q in questions)
        numeric_count = sum(q.get("type") == "numeric" for q in questions)
        auto_fixes = sum(bool(q.get("_normalization_changes")) or bool(q.get("_answer_flags_reconciled")) for q in questions)

        title_col, badge_col = st.columns([5, 1.4], vertical_alignment="center")
        with title_col:
            st.markdown('<div class="cc-kicker">Review</div>', unsafe_allow_html=True)
            st.title(quiz.get("title", "CourseCraft Quiz"))
            st.markdown('<div class="cc-subtitle">Review what students will see. Edit any question before validation and export.</div>', unsafe_allow_html=True)
        with badge_col:
            st.markdown('<span class="cc-pill">Ready for review</span>', unsafe_allow_html=True)

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Questions", len(questions))
        m2.metric("Points", f"{total_points:g}")
        m3.metric("Numeric", numeric_count)
        m4.metric("Auto-fixes", auto_fixes)

        if auto_fixes:
            st.info(f"CourseCraft corrected {auto_fixes} structural answer/type issue(s) before review.")

        # =============================================
        # DOCUMENT-LEVEL REVIEW
        # =============================================
        #
        # Questions are not the only source content that
        # may need instructor/designer review. Preserve
        # recoverable document issues here so the reviewer
        # sees them before attempting validation/export.

        document_review_issues = (
            st.session_state.get(
                "document_review_issues",
                [],
            )
            or []
        )

        if document_review_issues:

            st.markdown("### Document review")

            issue_count = len(
                document_review_issues
            )

            st.warning(
                f"{issue_count} document item"
                + (
                    " needs"
                    if issue_count == 1
                    else "s need"
                )
                + " review before export."
            )

            for issue in document_review_issues:

                asset_id = (
                    issue.get(
                        "asset_id"
                    )
                    or "Word graphic"
                )

                source_index = issue.get(
                    "source_index"
                )

                message = (
                    issue.get(
                        "message"
                    )
                    or (
                        "CourseCraft could not fully "
                        "process this source item."
                    )
                )

                with st.container(
                    border=True
                ):

                    st.markdown(
                        f"**{asset_id}**"
                    )

                    st.write(
                        message
                    )

                    if source_index is not None:

                        st.caption(
                            "Source location: "
                            f"{source_index}"
                        )

                    st.caption(
                        "This item must be reviewed "
                        "before the Canvas package "
                        "can be exported."
                    )

        left, right = st.columns([1, 2.35], gap="large")
        with left:
            st.subheader("Questions")
            st.caption("Choose a question to edit.")
            question_indexes = list(
                range(
                    len(questions)
                )
            )

            def question_label(index):
                q = questions[
                    index
                ]

                source_number = q.get(
                    "number"
                )

                export_number = q.get(
                    "export_number"
                )

                fixed = (
                    " · Fixed"
                    if (
                        q.get(
                            "_normalization_changes"
                        )
                        or q.get(
                            "_answer_flags_reconciled"
                        )
                    )
                    else ""
                )

                display_number = (
                    export_number
                    if export_number is not None
                    else source_number
                )

                label = (
                    f"{int(display_number or 0):02d}  "
                    f"{pretty_type(q.get('type'))}"
                    f"{fixed}"
                )

                # When source numbering restarted, preserve
                # that information for the reviewer without
                # using it as the UI identity.
                if (
                    export_number is not None
                    and source_number is not None
                    and export_number != source_number
                ):
                    label += (
                        f" · Source Q{source_number}"
                    )

                return label

            selected_index = st.radio(
                "Question list",
                options=question_indexes,
                index=min(
                    st.session_state.selected_question,
                    max(
                        len(question_indexes) - 1,
                        0,
                    ),
                ),
                format_func=question_label,
                label_visibility="collapsed",
            )

            st.session_state.selected_question = (
                selected_index
            )

        with right:
            question = questions[
                st.session_state.selected_question
            ]

            number = question.get(
                "number"
            )

            source_index = question.get(
                "source_index"
            )

            export_number = question.get(
                "export_number"
            )

            question_ui_id = (
                f"source_{source_index}"
                if source_index is not None
                else (
                    f"export_{export_number}"
                    if export_number is not None
                    else f"number_{number}"
                )
            )

            qtype = question.get(
                "type"
            )

            # =============================================
            # REVIEW STATUS
            # =============================================

            if question.get(
                "requires_review"
            ):

                st.warning(
                    question.get(
                        "review_reason"
                    )
                    or (
                        "This question needs review "
                        "before export."
                    )
                )

            else:

                st.success(
                    "This question is ready for export."
                )

            st.markdown(
                f'<div class="cc-card cc-blue">'
                f'<div class="cc-card-title">'
                f'Question {number}'
                f'</div>'
                f'<div class="cc-small">'
                f'{pretty_type(qtype)}'
                f'</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

            st.markdown(
                "#### Student preview"
            )

            with st.container(
                border=True
            ):
                parent_stimulus = None

                parent_id = question.get(
                    "parent_stimulus"
                )

                if parent_id:
                    parent_stimulus = next(
                        (
                            stimulus
                            for stimulus in document_stimuli
                            if stimulus.get("id") == parent_id
                        ),
                        None,
                    )

                if parent_stimulus:

                    for asset_ref in parent_stimulus.get(
                        "assets",
                        [],
                    ):
                        filename = asset_ref.get(
                            "filename"
                        )

                        asset = next(
                            (
                                item
                                for item in document_assets
                                if item.get("filename") == filename
                            ),
                            None,
                        )

                        if asset:
                            st.image(
                                asset["bytes"],
                                caption=(
                                    asset_ref.get("title")
                                    or asset_ref.get("alt_text")
                                    or filename
                                ),
                            )

                            if asset_ref.get("alt_text"):
                                st.caption(
                                    "Alt text: "
                                    + asset_ref["alt_text"]
                                )

                    for table in parent_stimulus.get(
                        "tables",
                        [],
                    ):
                        table_html = table.get(
                            "html",
                            "",
                        )

                        if table_html:
                            st.markdown(
                                table_html,
                                unsafe_allow_html=True,
                            )

                render_question_preview(
                    question
                )

            st.markdown(
                "#### Edit question"
            )

            question["prompt"] = st.text_area(
                "Question text",
                value=question.get("prompt", ""),
                height=120,
                key=f"prompt_{question_ui_id}",
            )

            if qtype == "multiple_choice":

                st.subheader(
                    "Answer choices"
                )

                choices = (
                    question.get(
                        "choices"
                    )
                    or []
                )

                if not choices:

                    st.error(
                        "No answer choices were "
                        "detected for this question."
                    )

                else:

                    for index, choice in enumerate(
                        choices
                    ):

                        choice[
                            "text"
                        ] = st.text_input(
                            f"Choice {index + 1}",
                            value=choice.get(
                                "text",
                                "",
                            ),
                            key=(
                                f"choice_"
                                f"{question_ui_id}_"
                                f"{index}"
                            ),
                        )

                    correct_index = next(
                        (
                            index
                            for index, choice
                            in enumerate(choices)
                            if choice.get(
                                "correct"
                            )
                        ),
                        None,
                    )

                    answer_options = [
                        None,
                        *range(
                            len(choices)
                        ),
                    ]

                    selected_index = st.radio(
                        "Correct answer",
                        options=answer_options,
                        index=(
                            answer_options.index(
                                correct_index
                            )
                            if correct_index
                            in answer_options
                            else 0
                        ),
                        format_func=lambda value: (
                            "Select the correct answer"
                            if value is None
                            else (
                                f"{value + 1}. "
                                + str(
                                    choices[
                                        value
                                    ].get(
                                        "text",
                                        "",
                                    )
                                )
                            )
                        ),
                        key=(
                            f"correct_answer_"
                            f"{question_ui_id}"
                        ),
                    )

                    for index, choice in enumerate(
                        choices
                    ):

                        choice[
                            "correct"
                        ] = (
                            selected_index
                            is not None
                            and index
                            == selected_index
                        )

                refresh_question_review_state(
                    question
                )

            elif qtype == "multiple_answer":

                st.subheader(
                    "Answer choices"
                )

                choices = (
                    question.get(
                        "choices"
                    )
                    or []
                )

                if not choices:

                    st.error(
                        "No answer choices were "
                        "detected for this question."
                    )

                for index, choice in enumerate(
                    choices
                ):

                    (
                        choice_col,
                        correct_col,
                    ) = st.columns(
                        [5, 1.25],
                        vertical_alignment="bottom",
                    )

                    with choice_col:

                        choice[
                            "text"
                        ] = st.text_input(
                            f"Choice {index + 1}",
                            value=choice.get(
                                "text",
                                "",
                            ),
                            key=(
                                f"choice_"
                                f"{question_ui_id}_"
                                f"{index}"
                            ),
                        )

                    with correct_col:

                        choice[
                            "correct"
                        ] = st.checkbox(
                            "Correct",
                            value=bool(
                                choice.get(
                                    "correct"
                                )
                            ),
                            key=(
                                f"correct_"
                                f"{question_ui_id}_"
                                f"{index}"
                            ),
                        )

                refresh_question_review_state(
                    question
                )

            elif qtype == "true_false":

                st.subheader(
                    "Correct answer"
                )

                choices = (
                    question.get(
                        "choices"
                    )
                    or []
                )

                if not choices:

                    choices = [
                        {
                            "text": "True",
                            "correct": False,
                        },
                        {
                            "text": "False",
                            "correct": False,
                        },
                    ]

                    question[
                        "choices"
                    ] = choices

                correct_index = None

                for index, choice in enumerate(
                    choices
                ):

                    if choice.get(
                        "correct"
                    ):

                        correct_index = index
                        break

                options = [
                    choice.get(
                        "text",
                        "",
                    )
                    for choice in choices
                ]

                selected_answer = st.radio(
                    "Select the correct answer",
                    options=options,
                    index=correct_index,
                    key=(
                       f"true_false_answer_"
                       f"{question_ui_id}"
                    ),
                )

                for choice in choices:

                    choice[
                        "correct"
                    ] = (
                        choice.get(
                            "text"
                        )
                        == selected_answer
                    )

                refresh_question_review_state(
                    question
                )

            elif qtype == "numeric":

                st.subheader(
                    "Numeric answer"
                )

                current_answer = (
                    question.get(
                        "numeric_answer"
                    )
                )

                current_tolerance = (
                    question.get(
                        "numeric_tolerance"
                    )
                )

                # =========================================
                # ANSWER INPUT
                # =========================================
                #
                # Use text input so an unanswered numeric
                # question can remain truly empty.
                #
                # This preserves the important difference:
                #
                #     ""   -> no answer supplied
                #     "0"  -> correct answer is zero
                # =========================================

                a_col, t_col = st.columns(
                    2
                )

                with a_col:

                    answer_text = st.text_input(
                        "Correct answer",
                        value=(
                            ""
                            if current_answer is None
                            else str(
                                current_answer
                            )
                        ),
                        placeholder=(
                            "Enter the correct "
                            "numeric answer"
                        ),
                        key=(
                            f"numeric_answer_"
                            f"{question_ui_id}"
                        ),
                    )

                # =========================================
                # TOLERANCE INPUT
                # =========================================

                with t_col:

                    tolerance_text = st.text_input(
                        "Tolerance",
                        value=(
                            ""
                            if current_tolerance is None
                            else str(
                                current_tolerance
                            )
                        ),
                        placeholder=(
                            "Optional, e.g. 0.01"
                        ),
                        key=(
                            f"numeric_tolerance_"
                            f"{question_ui_id}"
                        ),

                    )

                # =========================================
                # PARSE ANSWER
                # =========================================

                answer_text = (
                    answer_text.strip()
                )

                if not answer_text:

                    question[
                        "numeric_answer"
                    ] = None

                    question[
                        "requires_review"
                    ] = True

                    question[
                        "review_reason"
                    ] = (
                        "Enter the correct "
                        "numeric answer."
                    )

                else:

                    try:

                        answer_value = float(
                            answer_text
                        )

                        question[
                            "numeric_answer"
                        ] = (
                            int(
                                answer_value
                            )
                            if answer_value.is_integer()
                            else answer_value
                        )

                        question[
                            "requires_review"
                        ] = False

                        question[
                            "review_reason"
                        ] = None

                    except ValueError:

                        question[
                            "numeric_answer"
                        ] = None

                        question[
                            "requires_review"
                        ] = True

                        question[
                            "review_reason"
                        ] = (
                            "The numeric answer must "
                            "be a valid number."
                        )

                # =========================================
                # PARSE TOLERANCE
                # =========================================

                tolerance_text = (
                    tolerance_text.strip()
                )

                if not tolerance_text:

                    question[
                        "numeric_tolerance"
                    ] = None

                else:

                    try:

                        tolerance_value = float(
                            tolerance_text
                        )

                        if tolerance_value < 0:

                            st.error(
                                "Tolerance cannot "
                                "be negative."
                            )

                        else:

                            question[
                                "numeric_tolerance"
                            ] = (
                                int(
                                    tolerance_value
                                )
                                if (
                                    tolerance_value
                                    .is_integer()
                                )
                                else tolerance_value
                            )

                    except ValueError:

                        st.error(
                            "Tolerance must be "
                            "a valid number."
                        )

                # =========================================
                # TOLERANCE TYPE
                # =========================================

                tolerance_type = st.selectbox(
                    "Tolerance type",
                    options=[
                        "absolute",
                        "percent",
                    ],
                    index=(
                        1
                        if question.get(
                            "numeric_tolerance_type"
                        )
                        == "percent"
                        else 0
                    ),
                    key=(
                        f"numeric_tolerance_type_"
                        f"{question_ui_id}"
                    ),
                )

                question[
                    "numeric_tolerance_type"
                ] = tolerance_type

            elif qtype == "fill_in_blank":

                st.subheader(
                    "Accepted answers"
                )

                existing_answers = (
                    question.get(
                        "accepted_answers"
                    )
                    or []
                )

                answers_text = st.text_area(
                    "Accepted answers",
                    value="\n".join(
                        str(answer)
                        for answer in existing_answers
                    ),
                    placeholder=(
                        "Enter one accepted answer "
                        "per line"
                    ),
                    height=120,
                    key=(
                        f"accepted_answers_"
                        f"{question_ui_id}"
                    ),
                )

                question[
                    "accepted_answers"
                ] = [
                    answer.strip()
                    for answer in (
                        answers_text.splitlines()
                    )
                    if answer.strip()
                ]

                refresh_question_review_state(
                    question
                )

            st.subheader("Question settings")
            p_col, type_col = st.columns(2)
            with p_col:
                points = st.number_input(
                    "Points",
                    min_value=0.0,
                    value=float(question_points(question)),
                    step=1.0,
                    key=f"points_{question_ui_id}",
                )
                question["points"] = points
                question["zero_point"] = points == 0
            with type_col:
                st.text_input(
                    "Question type",
                    value=pretty_type(qtype),
                    disabled=True,
                    key=f"type_{question_ui_id}",
                )

            feedback_value = question.get("feedback")
            if isinstance(feedback_value, dict):
                feedback_value = feedback_value.get("general") or feedback_value.get("correct") or ""
            question["feedback"] = st.text_area(
                "Feedback",
                value=feedback_value or "",
                height=120,
                key=f"feedback_{question_ui_id}",
            )

        st.markdown('<div class="cc-divider"></div>', unsafe_allow_html=True)
        back_col, next_col = st.columns([1, 1])
        with back_col:
            if st.button("Start Over", use_container_width=True):
                reset_quiz()
                st.rerun()
        with next_col:
            if st.button("Validate Quiz", type="primary", use_container_width=True):
                go_to("Validate")

# -----------------------------------------------------------------------------
# Validate
# -----------------------------------------------------------------------------
elif st.session_state.workspace == "Validate":
    if "quiz_data" not in st.session_state:
        st.warning("Upload and analyze a document first.")
    else:
        quiz = st.session_state.quiz_data
        questions = quiz.get("questions", [])
        issues = quiz_issues(questions)

        st.markdown('<div class="cc-kicker">Quality check</div>', unsafe_allow_html=True)
        st.title("Quiz Validation")
        st.markdown('<div class="cc-subtitle">CourseCraft checks question structure and answer data before building the Canvas package.</div>', unsafe_allow_html=True)

        if issues:
            st.markdown(
                f'<div class="cc-card cc-yellow"><div class="cc-card-title">{len(issues)} item(s) need attention</div><div class="cc-small">Fix these before exporting to Canvas.</div></div>',
                unsafe_allow_html=True,
            )
            for issue in issues:

                number = issue.get(
                    "number"
                )

                source_index = issue.get(
                    "source_index"
                )

                export_number = issue.get(
                    "export_number"
                )

                message = issue.get(
                    "message"
                )

                display_number = (
                    export_number
                    if export_number is not None
                    else number
                )

                row1, row2 = st.columns(
                    [5, 1]
                )

                row1.warning(
                    f"Question {display_number}: "
                    f"{message}"
                )

                with row2:

                    if st.button(
                        "Review",
                        key=(
                            f"review_issue_"
                            f"{source_index}_"
                            f"{display_number}"
                        ),
                        use_container_width=True,
                    ):

                        matches = [
                            i
                            for i, q
                            in enumerate(
                                questions
                            )
                            if (
                                source_index is not None
                                and q.get(
                                    "source_index"
                                )
                                == source_index
                            )
                            or (
                                source_index is None
                                and export_number is not None
                                and q.get(
                                    "export_number"
                                )
                                == export_number
                            )
                            or (
                                source_index is None
                                and export_number is None
                                and q.get(
                                    "number"
                                )
                                == number
                            )
                        ]

                        if matches:

                            st.session_state[
                                "selected_question"
                            ] = matches[0]

                        go_to(
                            "Review"
                        )
        else:
            st.markdown('<div class="cc-card cc-green"><div class="cc-card-title">Ready for Canvas</div><div class="cc-small">All questions passed the pre-export checks.</div></div>', unsafe_allow_html=True)
            c1, c2, c3 = st.columns(3)
            c1.metric("Questions checked", len(questions))
            c2.metric("Blocking issues", 0)
            c3.metric("Numeric questions", sum(q.get("type") == "numeric" for q in questions))

        b1, b2 = st.columns(2)
        with b1:
            if st.button("Back to Review", use_container_width=True):
                go_to("Review")
        with b2:
            if st.button("Continue to Export", type="primary", use_container_width=True, disabled=bool(issues)):
                go_to("Export")

# -----------------------------------------------------------------------------
# Export
# -----------------------------------------------------------------------------
elif st.session_state.workspace == "Export":
    if "quiz_data" not in st.session_state:
        st.warning("Upload and analyze a document first.")
    else:
        quiz = st.session_state.quiz_data
        questions = quiz.get("questions", [])
        total_points = sum(question_points(q) for q in questions)

        st.markdown('<div class="cc-kicker">Final step</div>', unsafe_allow_html=True)
        st.title("Canvas Export")
        st.markdown('<div class="cc-subtitle">Build and download the Canvas New Quiz package after review and validation.</div>', unsafe_allow_html=True)

        m1, m2, m3 = st.columns(3)
        m1.metric("Questions", len(questions))
        m2.metric("Total points", f"{total_points:g}")
        m3.metric("Format", "New Quiz")

        st.markdown(
            f'<div class="cc-card cc-pink"><div class="cc-card-title">{quiz.get("title", "CourseCraft Quiz")}</div><div class="cc-small">Canvas New Quiz · {len(questions)} questions · {total_points:g} points</div></div>',
            unsafe_allow_html=True,
        )

        # =============================================
        # EXPORT READINESS
        # =============================================
        #
        # Expected Review issues are normal application
        # state, not exceptions. Show them before package
        # generation and prevent an incomplete Canvas
        # package from being created.

        document_review_issues = (
            st.session_state.get(
                "document_review_issues",
                [],
            )
            or []
        )

        blocking_document_issues = [
            issue
            for issue in document_review_issues
            if issue.get(
                "issue_type"
            )
            in {
                "grouped_drawing_unresolved",
                "grouped_drawing_suspicious",
            }
        ]

        export_blocked = False

        if blocking_document_issues:

            st.warning(
                f"{len(blocking_document_issues)} "
                "Word graphic"
                + (
                    " needs"
                    if len(
                        blocking_document_issues
                    ) == 1
                    else "s need"
                )
                + (
                    " manual review after import. "
                    "CourseCraft will preserve the "
                    "graphic location in the exported "
                    "quiz so the item can be corrected "
                    "in your DEV shell."
                )
            )

            for issue in blocking_document_issues:

                asset_id = (
                    issue.get(
                        "asset_id"
                    )
                    or "Word graphic"
                )

                source_index = issue.get(
                    "source_index"
                )

                message = (
                    issue.get(
                        "message"
                    )
                    or (
                        "CourseCraft could not fully "
                        "process this graphic."
                    )
                )

                with st.container(
                    border=True
                ):

                    st.markdown(
                        f"**{asset_id}**"
                    )

                    st.write(
                        message
                    )

                    if source_index is not None:

                        st.caption(
                            "Source location: "
                            f"{source_index}"
                        )

            st.caption(
                "You can continue exporting. Review "
                "the marked graphic after importing "
                "the package into your DEV shell."
            )

        if st.button(
            "Generate Canvas Quiz",
            type="primary",
            use_container_width=True,
            disabled=export_blocked,
        ):
            output_file = None
            try:
                with st.spinner("Building and validating the Canvas package..."):
                    safe_title = quiz.get("title", "CourseCraft_Quiz").replace(" ", "_").replace("/", "_")
                    output_file = f"{safe_title}_QTI.zip"
                    
                    rich_document = (
                        st.session_state.get(
                            "rich_document"
                        )
                    )

                    if rich_document is None:
                        raise ValueError(
                            "The rich document model is "
                            "missing. Analyze the document "
                            "again before exporting."
                        )

                    rich_document = (
                        synchronize_reviewed_questions(
                            rich_document,
                            questions,
                        )
                    )

                    create_qti_package(
                        quiz,
                        output_file,
                        assets=st.session_state.get(
                            "document_assets",
                            [],
                        ),
                        ordered_items=(
                            rich_document.items
                        ),
                    )
                    results, errors, warnings = validate_qti_package(
                        output_file,
                        expected_questions=len(questions),
                    )
                    if errors:
                        raise ValueError("Canvas package validation failed:\n" + "\n".join(errors))
                    with open(output_file, "rb") as file:
                        st.session_state.qti_zip = file.read()
                    st.session_state.qti_filename = output_file
                    st.session_state.qti_validation_results = results
                    st.session_state.qti_validation_warnings = warnings
                st.success("Canvas package created and validated successfully.")
            except Exception as error:
                st.error("CourseCraft could not create the Canvas package.")
                st.exception(error)
            finally:
                if output_file and os.path.exists(output_file):
                    os.remove(output_file)
                
        if "qti_zip" in st.session_state:
            st.markdown('<div class="cc-card cc-green"><div class="cc-card-title">Your Canvas quiz is ready</div><div class="cc-small">The package passed CourseCraft validation and is ready for your DEV shell.</div></div>', unsafe_allow_html=True)
            st.download_button(
                "Download Canvas Quiz",
                data=st.session_state.qti_zip,
                file_name=st.session_state.qti_filename,
                mime="application/zip",
                type="primary",
                use_container_width=True,
            )
            st.caption("Import into Canvas DEV: Settings → Import Course Content → QTI .zip file")

        if st.button("Back to Review", use_container_width=False):
            go_to("Review")

st.markdown('<div class="cc-divider"></div>', unsafe_allow_html=True)
st.caption("CourseCraft · Review and test generated Canvas resources in a DEV shell before instructional use.")
