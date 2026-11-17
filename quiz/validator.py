SUPPORTED_TYPES = {
    "multiple_choice",
    "multiple_answer",
    "numeric",
    "true_false",
    "essay",
}


def _problem(
    question,
    severity,
    message,
):
    return {
        "question": question.get(
            "number"
        ),
        "severity": severity,
        "message": message,
    }


def validate_quiz(
    quiz,
    available_assets=None,
):
    """
    Validate the deterministic CourseCraft quiz model.

    Returns:

    {
        "errors": [...],
        "warnings": [...],
        "valid": bool
    }

    Errors should block QTI export.
    Warnings should be shown for instructor review.
    """

    errors = []
    warnings = []

    questions = quiz.get(
        "questions",
        [],
    )

    if not questions:

        errors.append(
            {
                "question": None,
                "severity": "error",
                "message": (
                    "No quiz questions were found."
                ),
            }
        )

    asset_lookup = {}

    for asset in (
        available_assets
        if available_assets is not None
        else quiz.get(
            "assets",
            [],
        )
    ):

        asset_id = asset.get(
            "id"
        )

        filename = asset.get(
            "filename"
        )

        if asset_id:
            asset_lookup[
                asset_id
            ] = asset

        if filename:
            asset_lookup[
                filename
            ] = asset

    seen_numbers = set()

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
                ""
            )
        ).strip()

        # ---------------------------------------------
        # NUMBER
        # ---------------------------------------------

        if number in seen_numbers:

            errors.append(
                _problem(
                    question,
                    "error",
                    (
                        "Duplicate question "
                        f"number: {number}."
                    ),
                )
            )

        seen_numbers.add(
            number
        )

        # ---------------------------------------------
        # TYPE
        # ---------------------------------------------

        if question_type not in (
            SUPPORTED_TYPES
        ):

            errors.append(
                _problem(
                    question,
                    "error",
                    (
                        "Unsupported question "
                        f"type: {question_type}."
                    ),
                )
            )

        # ---------------------------------------------
        # PROMPT
        # ---------------------------------------------

        if not prompt:

            errors.append(
                _problem(
                    question,
                    "error",
                    "Question prompt is empty.",
                )
            )

        # ---------------------------------------------
        # REVIEW FLAGS
        # ---------------------------------------------

        if question.get(
            "requires_review"
        ):

            warnings.append(
                _problem(
                    question,
                    "warning",
                    question.get(
                        "review_reason"
                    )
                    or (
                        "Question requires "
                        "instructor review."
                    ),
                )
            )

        # ---------------------------------------------
        # POINTS
        # ---------------------------------------------

        points = question.get(
            "points"
        )

        if points is None:

            warnings.append(
                _problem(
                    question,
                    "warning",
                    (
                        "No point value was "
                        "provided."
                    ),
                )
            )

        elif (
            not isinstance(
                points,
                (int, float),
            )
            or points < 0
        ):

            errors.append(
                _problem(
                    question,
                    "error",
                    "Point value is invalid.",
                )
            )

        # ---------------------------------------------
        # CHOICE QUESTIONS
        # ---------------------------------------------

        if question_type in {
            "multiple_choice",
            "multiple_answer",
        }:

            choices = question.get(
                "choices",
                [],
            )

            if len(choices) < 2:

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Choice question has "
                            "fewer than two choices."
                        ),
                    )
                )

            correct = [
                choice
                for choice in choices
                if choice.get(
                    "correct"
                )
            ]

            if (
                question_type
                == "multiple_choice"
                and len(correct) != 1
            ):

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Multiple Choice "
                            "questions must have "
                            "exactly one correct "
                            "answer."
                        ),
                    )
                )

            if (
                question_type
                == "multiple_answer"
                and len(correct) < 1
            ):

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Multiple Answer "
                            "question has no "
                            "correct answers."
                        ),
                    )
                )

            texts = [
                str(
                    choice.get(
                        "text",
                        ""
                    )
                ).strip()
                for choice in choices
            ]

            if any(
                not text
                for text in texts
            ):

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "One or more answer "
                            "choices are empty."
                        ),
                    )
                )

            normalized = [
                text.lower()
                for text in texts
            ]

            if (
                len(normalized)
                != len(
                    set(normalized)
                )
            ):

                warnings.append(
                    _problem(
                        question,
                        "warning",
                        (
                            "Question contains "
                            "duplicate answer "
                            "choice text."
                        ),
                    )
                )

        # ---------------------------------------------
        # NUMERIC
        # ---------------------------------------------

        if question_type == "numeric":

            answer = question.get(
                "numeric_answer"
            )

            if not isinstance(
                answer,
                (int, float),
            ):

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Numeric question is "
                            "missing a valid "
                            "numeric answer."
                        ),
                    )
                )

            tolerance = question.get(
                "numeric_tolerance"
            )

            if (
                tolerance is not None
                and (
                    not isinstance(
                        tolerance,
                        (int, float),
                    )
                    or tolerance < 0
                )
            ):

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Numeric tolerance "
                            "must be zero or "
                            "greater."
                        ),
                    )
                )

        # ---------------------------------------------
        # IMAGES
        # ---------------------------------------------

        for image in question.get(
            "assets",
            [],
        ):

            if image.get(
                "type"
            ) != "image":
                continue

            image_id = image.get(
                "id"
            )

            filename = image.get(
                "filename"
            )

            asset = (
                asset_lookup.get(
                    image_id
                )
                or asset_lookup.get(
                    filename
                )
            )

            if asset is None:

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Question references "
                            "an image that was not "
                            f"extracted: "
                            f"{image_id or filename}."
                        ),
                    )
                )

                continue

            if not asset.get(
                "bytes"
            ):

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Image asset has no "
                            f"binary data: "
                            f"{filename}."
                        ),
                    )
                )

            if not (
                image.get(
                    "alt_text"
                )
                or asset.get(
                    "alt_text"
                )
            ):

                warnings.append(
                    _problem(
                        question,
                        "warning",
                        (
                            "Image is missing "
                            "alternative text."
                        ),
                    )
                )

        # ---------------------------------------------
        # TABLES
        # ---------------------------------------------

        for table in question.get(
            "tables",
            [],
        ):

            rows = table.get(
                "rows",
                [],
            )

            if not rows:

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Question contains an "
                            "empty table."
                        ),
                    )
                )

                continue

            width = len(
                rows[0]
            )

            if width == 0:

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Table has no columns."
                        ),
                    )
                )

                continue

            for row_index, row in enumerate(
                rows,
                start=1,
            ):

                if len(row) != width:

                    errors.append(
                        _problem(
                            question,
                            "error",
                            (
                                "Table row "
                                f"{row_index} has "
                                "a different number "
                                "of cells than the "
                                "header row."
                            ),
                        )
                    )

        # ---------------------------------------------
        # MATH
        # ---------------------------------------------

        for math in question.get(
            "math",
            [],
        ):

            if not math.get(
                "id"
            ):

                errors.append(
                    _problem(
                        question,
                        "error",
                        (
                            "Math object is "
                            "missing an ID."
                        ),
                    )
                )

            if not math.get(
                "latex"
            ):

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

    return {
        "errors": errors,
        "warnings": warnings,
        "valid": len(errors) == 0,
    }
