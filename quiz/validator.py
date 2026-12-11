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
    SUPPORTED_QUESTION_TYPES,
    normalize_question_type,
    requires_answer_key,
)


def _problem(
    question,
    severity,
    message,
):
    """
    Build a consistent validation problem.
    """

    return {
        "severity": severity,
        "question_number": question.get(
            "number"
        ),
        "message": message,
    }

def _add_review(
    question,
    warnings,
    message,
):
    """
    Mark a structurally valid question as requiring
    instructor/designer review without invalidating the
    entire quiz.
    """

    warnings.append(
        _problem(
            question,
            "warning",
            message,
        )
    )

    question[
        "requires_review"
    ] = True

    existing = str(
        question.get(
            "review_reason",
            "",
        )
        or ""
    ).strip()

    if not existing:

        question[
            "review_reason"
        ] = message

    elif message not in existing:

        question[
            "review_reason"
        ] = (
            existing
            + "; "
            + message
        )


def _choice_list(
    question,
):
    choices = (
        question.get(
            "choices"
        )
        or []
    )

    return (
        choices
        if isinstance(
            choices,
            list,
        )
        else None
    )

def _correct_count(
    choices,
):
    return sum(
        bool(
            choice.get(
                "correct"
            )
        )
        for choice in (
            choices
            or []
        )
        if isinstance(
            choice,
            dict,
        )
    )

def validate_quiz(
    quiz,
    available_assets=None,
):
    """
    Validate CourseCraft's parsed quiz before QTI export.

    This validator checks the logical quiz model.

    It does NOT validate the final Canvas ZIP.
    Final package validation belongs in:

        qti/validator.py
    """

    errors = []
    warnings = []

    available_assets = (
        available_assets
        or []
    )

    # =====================================================
    # ASSET LOOKUP
    # =====================================================

    asset_ids = set()
    asset_filenames = set()

    for asset in available_assets:

        asset_id = asset.get(
            "id"
        )

        filename = asset.get(
            "filename"
        )

        if asset_id:
            asset_ids.add(
                str(asset_id)
            )

        if filename:
            asset_filenames.add(
                str(filename)
            )

    # =====================================================
    # BASIC QUIZ STRUCTURE
    # =====================================================

    if not isinstance(
        quiz,
        dict,
    ):
        return {
            "errors": [
                {
                    "severity": "error",
                    "question_number": None,
                    "message": (
                        "Quiz data must be a dictionary."
                    ),
                }
            ],
            "warnings": [],
            "valid": False,
        }

    questions = quiz.get(
        "questions",
        [],
    )

    if not isinstance(
        questions,
        list,
    ):
        return {
            "errors": [
                {
                    "severity": "error",
                    "question_number": None,
                    "message": (
                        "Quiz questions must be a list."
                    ),
                }
            ],
            "warnings": [],
            "valid": False,
        }

    if not questions:

        errors.append(
            {
                "severity": "error",
                "question_number": None,
                "message": (
                    "No questions were found."
                ),
            }
        )

    # =====================================================
    # DUPLICATE CANONICAL QUESTION NUMBERS
    # =====================================================
    #
    # Source question numbers may legitimately restart in
    # later document sections.
    #
    # Therefore:
    #
    #     number
    #         source presentation number; not globally unique
    #
    #     export_number
    #         canonical/export identity; globally unique
    #
    # Parser-stage models may not yet have export_number.
    # In that case repeated source numbers are valid and
    # must not be reported as duplicate canonical IDs.
    # =====================================================

    seen_export_numbers = set()

    for question in questions:

        export_number = question.get(
            "export_number"
        )

        if export_number is None:
            continue

        if (
            export_number
            in seen_export_numbers
        ):

            errors.append(
                _problem(
                    question,
                    "error",
                    (
                        "Duplicate canonical question "
                        f"number {export_number}."
                    ),
                )
            )

        seen_export_numbers.add(
            export_number
        )

    # =====================================================
    # QUESTION VALIDATION
    # =====================================================

    for question in questions:

        number = question.get(
            "number"
        )

        question_type = question.get(
            "type"
        )

        prompt = str(
            question.get(
                "prompt",
                "",
            )
            or ""
        ).strip()

        # -------------------------------------------------
        # NUMBER
        # -------------------------------------------------

        if number is None:

            errors.append(
                _problem(
                    question,
                    "error",
                    "Question number is missing.",
                )
            )

        # -------------------------------------------------
        # TYPE
        # -------------------------------------------------

        canonical_type = (
            normalize_question_type(
                question_type
            )
        )

        if (
            canonical_type
            not in SUPPORTED_QUESTION_TYPES
        ):

            _add_review(
                question,
                warnings,
                (
                    "CourseCraft could not determine "
                    "a supported question type."
                ),
            )

            continue

        question_type = (
            canonical_type
        )

        question[
            "type"
        ] = question_type

        # -------------------------------------------------
        # PROMPT
        # -------------------------------------------------

        if not prompt:

            errors.append(
                _problem(
                    question,
                    "error",
                    "Question text is missing.",
                )
            )

        # -------------------------------------------------
        # POINTS
        # -------------------------------------------------

        points = question.get(
            "points"
        )

        if points is not None:

            try:

                numeric_points = float(
                    points
                )

                if numeric_points < 0:

                    errors.append(
                        _problem(
                            question,
                            "error",
                            (
                                "Question points "
                                "cannot be negative."
                            ),
                        )
                    )

            except (
                TypeError,
                ValueError,
            ):

                errors.append(
                    _problem(
                        question,
                        "error",
                        "Question points are invalid.",
                    )
                )

        # =================================================
        # MULTIPLE CHOICE / MULTIPLE ANSWER
        # =================================================

        if question_type in {
            MULTIPLE_CHOICE,
            MULTIPLE_ANSWER,
        }:

            choices = (
                _choice_list(
                    question
                )
            )

            if choices is None:

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Answer choices have an "
                            "invalid structure."
                        ),
                    )
                )

                continue

            if not choices:

                errors.append(
                    _problem(
                        question,
                        "error",
                        "No answer choices were found.",
                    )
                )

                continue

            for index, choice in enumerate(
                choices,
                start=1,
            ):

                if not isinstance(
                    choice,
                    dict,
                ):

                    errors.append(
                        _problem(
                            question,
                            "error",
                            (
                                "Answer choice "
                                f"{index} has an "
                                "invalid structure."
                            ),
                        )
                    )

                    continue

                text = str(
                    choice.get(
                        "text",
                        "",
                    )
                    or ""
                ).strip()

                if not text:

                    errors.append(
                        _problem(
                            question,
                            "error",
                            (
                                "Answer choice "
                                f"{index} is empty."
                            ),
                        )
                    )

            correct_count = (
                _correct_count(
                    choices
                )
            )

            if (
                question_type
                == MULTIPLE_CHOICE
            ):

                if correct_count == 0:

                    _add_review(
                        question,
                        warnings,
                        (
                            "Multiple Choice answer "
                            "choices were recognized, "
                            "but the correct answer "
                            "was not found."
                        ),
                    )

                elif correct_count > 1:

                    errors.append(
                        _problem(
                            question,
                            "error",
                            (
                                "Multiple Choice has "
                                "more than one correct "
                                "answer."
                            ),
                        )
                    )

            else:

                if correct_count == 0:

                    _add_review(
                        question,
                        warnings,
                        (
                            "Multiple Answer choices "
                            "were recognized, but no "
                            "correct answers were found."
                        ),
                    )

                elif correct_count == 1:

                    _add_review(
                        question,
                        warnings,
                        (
                            "Multiple Answer currently "
                            "contains only one marked "
                            "correct choice."
                        ),
                    )

            # ---------------------------------------------
            # EMPTY CHOICES
            # ---------------------------------------------

            for index, choice in enumerate(
                choices,
                start=1,
            ):

                text = str(
                    choice.get(
                        "text",
                        "",
                    )
                    or ""
                ).strip()

                if not text:

                    errors.append(
                        _problem(
                            question,
                            "error",
                            (
                                "Answer choice "
                                f"{index} is empty."
                            ),
                        )
                    )

            # ---------------------------------------------
            # CORRECT ANSWERS
            # ---------------------------------------------

            correct_count = sum(
                bool(
                    choice.get(
                        "correct"
                    )
                )
                for choice in choices
            )

        # =================================================
        # NUMERIC
        # =================================================

        elif (
            question_type
            == "numeric"
        ):

            numeric_answer = (
                question.get(
                    "numeric_answer"
                )
            )

            numeric_min = (
                question.get(
                    "numeric_min"
                )
            )

            numeric_max = (
                question.get(
                    "numeric_max"
                )
            )

            has_exact = (
                numeric_answer
                is not None
            )

            has_range = (
                numeric_min
                is not None
                and numeric_max
                is not None
            )

            if (
                not has_exact
                and not has_range
            ):

                _add_review(
                    question,
                    warnings,
                    (
                        "Numeric response was "
                        "recognized, but the correct "
                        "numeric answer was not found."
                    ),
                )

            if has_exact:

                try:
                    float(
                        numeric_answer
                    )

                except (
                    TypeError,
                    ValueError,
                ):

                    errors.append(
                        _problem(
                            question,
                            "error",
                            (
                                "Numeric answer "
                                "is not a number."
                            ),
                        )
                    )

            tolerance = (
                question.get(
                    "numeric_tolerance"
                )
            )

            if tolerance is not None:

                try:

                    tolerance_value = float(
                        tolerance
                    )

                    if tolerance_value < 0:

                        errors.append(
                            _problem(
                                question,
                                "error",
                                (
                                    "Numeric tolerance "
                                    "cannot be negative."
                                ),
                            )
                        )

                except (
                    TypeError,
                    ValueError,
                ):

                    errors.append(
                        _problem(
                            question,
                            "error",
                            (
                                "Numeric tolerance "
                                "is invalid."
                            ),
                        )
                    )

            if has_range:

                try:

                    low = float(
                        numeric_min
                    )

                    high = float(
                        numeric_max
                    )

                    if low > high:

                        errors.append(
                            _problem(
                                question,
                                "error",
                                (
                                    "Numeric minimum "
                                    "is greater than "
                                    "numeric maximum."
                                ),
                            )
                        )

                except (
                    TypeError,
                    ValueError,
                ):

                    errors.append(
                        _problem(
                            question,
                            "error",
                            (
                                "Numeric range "
                                "contains invalid values."
                            ),
                        )
                    )

        # =================================================
        # TRUE / FALSE
        # =================================================

        elif (
            question_type
            == TRUE_FALSE
        ):

            choices = (
                _choice_list(
                    question
                )
            )

            if choices is None:

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "True/False choices have "
                            "an invalid structure."
                        ),
                    )
                )

            elif not choices:

                _add_review(
                    question,
                    warnings,
                    (
                        "True/False was recognized, "
                        "but True and False answer "
                        "choices were not found."
                    ),
                )

            else:

                values = {
                    str(
                        choice.get(
                            "text",
                            "",
                        )
                        or ""
                    ).strip().lower()
                    for choice in choices
                    if isinstance(
                        choice,
                        dict,
                    )
                }

                if values != {
                    "true",
                    "false",
                }:

                    errors.append(
                        _problem(
                            question,
                            "error",
                            (
                                "True/False must contain "
                                "True and False choices."
                            ),
                        )
                    )

                correct_count = (
                    _correct_count(
                        choices
                    )
                )

                if correct_count == 0:

                    _add_review(
                        question,
                        warnings,
                        (
                            "True/False was recognized, "
                            "but the correct truth value "
                            "was not found."
                        ),
                    )

                elif correct_count > 1:

                    errors.append(
                        _problem(
                            question,
                            "error",
                            (
                                "True/False has more "
                                "than one correct answer."
                            ),
                        )
                    )


        # =================================================
        # ESSAY
        # =================================================

        elif (
            question_type
            == ESSAY
        ):

            # Essay is manually graded.
            # A valid prompt is sufficient.
            pass

        # =================================================
        # FILL IN THE BLANK
        # =================================================

        elif (
            question_type
            == FILL_IN_BLANK
        ):

            accepted_answers = (
                question.get(
                    "accepted_answers"
                )
                or []
            )

            if not isinstance(
                accepted_answers,
                list,
            ):

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Accepted answers have "
                            "an invalid structure."
                        ),
                    )
                )

            elif not accepted_answers:

                _add_review(
                    question,
                    warnings,
                    (
                        "Fill in the Blank was "
                        "recognized, but no accepted "
                        "answer was found."
                    ),
                )

        # =================================================
        # FILE UPLOAD
        # =================================================

        elif (
            question_type
            == FILE_UPLOAD
        ):

            # File Upload is manually graded.
            #
            # The source may optionally provide file
            # restrictions, but they are not required for
            # the question to remain structurally valid.
            file_upload = (
                question.get(
                    "file_upload"
                )
                or {}
            )

            if not isinstance(
                file_upload,
                dict,
            ):

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "File Upload settings have "
                            "an invalid structure."
                        ),
                    )
                )

        # =================================================
        # MATCHING
        # =================================================

        elif (
            question_type
            == MATCHING
        ):

            pairs = (
                question.get(
                    "matching_pairs"
                )
                or []
            )

            if not isinstance(
                pairs,
                list,
            ):

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Matching pairs have an "
                            "invalid structure."
                        ),
                    )
                )

            elif not pairs:

                _add_review(
                    question,
                    warnings,
                    (
                        "Matching was recognized, but "
                        "no matching pairs were found."
                    ),
                )

            else:

                for pair_index, pair in enumerate(
                    pairs,
                    start=1,
                ):

                    if not isinstance(
                        pair,
                        dict,
                    ):

                        errors.append(
                            _problem(
                                question,
                                "error",
                                (
                                    "Matching pair "
                                    f"{pair_index} has an "
                                    "invalid structure."
                                ),
                            )
                        )

                        continue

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

                        errors.append(
                            _problem(
                                question,
                                "error",
                                (
                                    "Matching pair "
                                    f"{pair_index} is "
                                    "incomplete."
                                ),
                            )
                        )

        # =================================================
        # ORDERING
        # =================================================

        elif (
            question_type
            == ORDERING
        ):

            items = (
                question.get(
                    "ordering_items"
                )
                or []
            )

            if not isinstance(
                items,
                list,
            ):

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Ordering items have an "
                            "invalid structure."
                        ),
                    )
                )

            elif not items:

                _add_review(
                    question,
                    warnings,
                    (
                        "Ordering was recognized, but "
                        "no ordered items were found."
                    ),
                )

            else:

                positions = []

                for item_index, item in enumerate(
                    items,
                    start=1,
                ):

                    if not isinstance(
                        item,
                        dict,
                    ):

                        errors.append(
                            _problem(
                                question,
                                "error",
                                (
                                    "Ordering item "
                                    f"{item_index} has an "
                                    "invalid structure."
                                ),
                            )
                        )

                        continue

                    item_text = str(
                        item.get(
                            "text",
                            "",
                        )
                        or ""
                    ).strip()

                    position = (
                        item.get(
                            "position"
                        )
                    )

                    if not item_text:

                        errors.append(
                            _problem(
                                question,
                                "error",
                                (
                                    "Ordering item "
                                    f"{item_index} is empty."
                                ),
                            )
                        )

                    if position is None:

                        errors.append(
                            _problem(
                                question,
                                "error",
                                (
                                    "Ordering item "
                                    f"{item_index} has no "
                                    "position."
                                ),
                            )
                        )

                    else:

                        positions.append(
                            position
                        )

                if (
                    len(positions)
                    != len(
                        set(
                            positions
                        )
                    )
                ):

                    errors.append(
                        _problem(
                            question,
                            "error",
                            (
                                "Ordering contains "
                                "duplicate positions."
                            ),
                        )
                    )

        # =================================================
        # CATEGORIZATION
        # =================================================

        elif (
            question_type
            == CATEGORIZATION
        ):

            categories = (
                question.get(
                    "categories"
                )
                or []
            )

            items = (
                question.get(
                    "categorization_items"
                )
                or []
            )

            if not isinstance(
                categories,
                list,
            ):

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Categories have an "
                            "invalid structure."
                        ),
                    )
                )

            elif not categories:

                _add_review(
                    question,
                    warnings,
                    (
                        "Categorization was recognized, "
                        "but no categories were found."
                    ),
                )

            if not isinstance(
                items,
                list,
            ):

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Categorization items have "
                            "an invalid structure."
                        ),
                    )
                )

            elif not items:

                _add_review(
                    question,
                    warnings,
                    (
                        "Categorization was recognized, "
                        "but no categorized items "
                        "were found."
                    ),
                )

            elif isinstance(
                categories,
                list,
            ):

                category_set = {
                    str(
                        category
                    ).strip()
                    for category
                    in categories
                    if str(
                        category
                    ).strip()
                }

                for item_index, item in enumerate(
                    items,
                    start=1,
                ):

                    if not isinstance(
                        item,
                        dict,
                    ):

                        errors.append(
                            _problem(
                                question,
                                "error",
                                (
                                    "Categorization item "
                                    f"{item_index} has an "
                                    "invalid structure."
                                ),
                            )
                        )

                        continue

                    item_text = str(
                        item.get(
                            "text",
                            "",
                        )
                        or ""
                    ).strip()

                    category = str(
                        item.get(
                            "category",
                            "",
                        )
                        or ""
                    ).strip()

                    if not item_text:

                        errors.append(
                            _problem(
                                question,
                                "error",
                                (
                                    "Categorization item "
                                    f"{item_index} is empty."
                                ),
                            )
                        )

                    if not category:

                        errors.append(
                            _problem(
                                question,
                                "error",
                                (
                                    "Categorization item "
                                    f"{item_index} has no "
                                    "category."
                                ),
                            )
                        )

                    elif (
                        category_set
                        and category
                        not in category_set
                    ):

                        errors.append(
                            _problem(
                                question,
                                "error",
                                (
                                    "Categorization item "
                                    f"{item_index} references "
                                    "an undefined category: "
                                    f"{category}."
                                ),
                            )
                        )


        # =================================================
        # SEMANTIC CONSISTENCY
        # =================================================
        #
        # Structural parsing may preserve source content
        # that does not perfectly match the inferred Canvas
        # interaction.
        #
        # Do not discard that content or invalidate the
        # entire quiz. Flag ambiguous combinations for
        # instructor/designer review instead.
        # =================================================

        semantic_choices = (
            _choice_list(
                question
            )
        )

        if semantic_choices is None:
            semantic_choices = []

        # -------------------------------------------------
        # RESIDUAL SELECTED-RESPONSE CHOICES
        # -------------------------------------------------

        if (
            question_type
            in {
                NUMERIC,
                ESSAY,
                FILE_UPLOAD,
            }
            and semantic_choices
        ):

            readable_type = (
                str(question_type)
                .replace(
                    "_",
                    " ",
                )
                .title()
            )

            _add_review(
                question,
                warnings,
                (
                    f"{readable_type} contains "
                    f"{len(semantic_choices)} "
                    "selected-response choice(s). "
                    "The source content was preserved, "
                    "but the interaction should be "
                    "reviewed."
                ),
            )

        # -------------------------------------------------
        # STUDENT-PROMPT METADATA LEAKS
        # -------------------------------------------------

        if "[*]" in prompt:

            _add_review(
                question,
                warnings,
                (
                    "A correct-answer marker [*] "
                    "remains inside the student-facing "
                    "question prompt."
                ),
            )

        prompt_lines = [
            line.strip().lower()
            for line in prompt.splitlines()
            if line.strip()
        ]

        feedback_markers = {
            "feedback",
            "feedback:",
            "explanation",
            "explanation:",
            "rationale",
            "rationale:",
        }

        if any(
            line in feedback_markers
            for line in prompt_lines
        ):

            _add_review(
                question,
                warnings,
                (
                    "A feedback marker remains inside "
                    "the student-facing question prompt."
                ),
            )

        answer_prefixes = (
            "answer:",
            "answers:",
            "correct answer:",
            "correct answers:",
        )

        if any(
            line.startswith(
                answer_prefixes
            )
            for line in prompt_lines
        ):

            _add_review(
                question,
                warnings,
                (
                    "Answer-key metadata remains inside "
                    "the student-facing question prompt."
                ),
            )

        # =================================================
        # QUESTION-LEVEL ASSETS
        # =================================================

        for asset_ref in (
            question.get(
                "assets",
                []
            )
            or []
        ):

            asset_id = asset_ref.get(
                "id"
            )

            filename = asset_ref.get(
                "filename"
            )

            found = False

            if (
                asset_id is not None
                and str(asset_id)
                in asset_ids
            ):
                found = True

            if (
                filename
                and str(filename)
                in asset_filenames
            ):
                found = True

            if not found:

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Question references "
                            "missing media asset: "
                            f"{filename or asset_id}."
                        ),
                    )
                )

        # =================================================
        # MATH
        # =================================================

        for math_item in (
            question.get(
                "math",
                []
            )
            or []
        ):

            if not isinstance(
                math_item,
                dict,
            ):

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Math object has "
                            "an invalid structure."
                        ),
                    )
                )

                continue

            latex = str(
                math_item.get(
                    "latex",
                    "",
                )
                or ""
            ).strip()

            if not latex:

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Math object is "
                            "missing LaTeX."
                        ),
                    )
                )

    # =====================================================
    # STIMULUS VALIDATION
    # =====================================================

    stimuli = (
        quiz.get(
            "stimuli",
            []
        )
        or []
    )

    question_numbers = {
        question.get(
            "number"
        )
        for question in questions
        if question.get(
            "number"
        )
        is not None
    }

    stimulus_ids = set()

    for stimulus in stimuli:

        stimulus_id = (
            stimulus.get(
                "id"
            )
        )

        if not stimulus_id:

            errors.append(
                {
                    "severity": "error",
                    "question_number": None,
                    "message": (
                        "Stimulus is missing an ID."
                    ),
                }
            )

            continue

        if (
            stimulus_id
            in stimulus_ids
        ):

            errors.append(
                {
                    "severity": "error",
                    "question_number": None,
                    "message": (
                        "Duplicate stimulus ID: "
                        f"{stimulus_id}."
                    ),
                }
            )

        stimulus_ids.add(
            stimulus_id
        )

        content = str(
            stimulus.get(
                "content",
                "",
            )
            or ""
        ).strip()

        if not content:

            warnings.append(
                {
                    "severity": "warning",
                    "question_number": None,
                    "message": (
                        f"{stimulus_id} has "
                        "no rendered content."
                    ),
                }
            )

        for number in (
            stimulus.get(
                "question_numbers",
                []
            )
            or []
        ):

            if (
                number
                not in question_numbers
            ):

                warnings.append(
                    {
                        "severity": "warning",
                        "question_number": number,
                        "message": (
                            f"{stimulus_id} references "
                            f"Question {number}, but that "
                            "question was not successfully "
                            "recognized. The shared content "
                            "will be preserved for review."
                        ),
                    }
                )

                stimulus[
                    "requires_review"
                ] = True

                review_reasons = stimulus.setdefault(
                    "review_reasons",
                    [],
                )

                review_reasons.append(
                    (
                        f"Referenced Question {number} "
                        "was not recognized."
                    )
                )

        # ---------------------------------------------
        # STIMULUS ASSETS
        # ---------------------------------------------

        for asset_ref in (
            stimulus.get(
                "assets",
                []
            )
            or []
        ):

            asset_id = (
                asset_ref.get(
                    "id"
                )
            )

            filename = (
                asset_ref.get(
                    "filename"
                )
            )

            found = False

            if (
                asset_id is not None
                and str(asset_id)
                in asset_ids
            ):
                found = True

            if (
                filename
                and str(filename)
                in asset_filenames
            ):
                found = True

            if not found:

                errors.append(
                    {
                        "severity": "error",
                        "question_number": None,
                        "message": (
                            f"{stimulus_id} references "
                            "missing media asset: "
                            f"{filename or asset_id}."
                        ),
                    }
                )

    # =====================================================
    # QUESTION -> STIMULUS RELATIONSHIPS
    # =====================================================

    for question in questions:

        parent = question.get(
            "parent_stimulus"
        )

        if (
            parent
            and parent
            not in stimulus_ids
        ):

            errors.append(
                _problem(
                    question,
                    "error",
                    (
                        "Question references "
                        "missing parent stimulus: "
                        f"{parent}."
                    ),
                )
            )

    # =====================================================
    # RESULT
    # =====================================================

    return {
        "errors": errors,
        "warnings": warnings,
        "valid": (
            len(errors)
            == 0
        ),
    }