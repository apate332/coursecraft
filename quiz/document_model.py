from dataclasses import dataclass, field
from typing import Any
from quiz.question_types import (
    normalize_question_type,
)

CONTENT_KINDS = {
    "paragraph",
    "heading",
    "image",
    "table",
    "math",
}

ITEM_TYPES = {
    "text_block",
    "stimulus",
    "question",
}


@dataclass
class ContentBlock:
    """
    One ordered piece of rich instructional content.
    """

    kind: str

    text: str = ""

    level: int | None = None

    asset_id: str | None = None
    filename: str | None = None
    alt_text: str = ""
    title: str = ""

    rows: list = field(
        default_factory=list
    )

    html: str = ""

    latex: str = ""

    metadata: dict = field(
        default_factory=dict
    )

    def __post_init__(self):

        if (
            self.kind
            not in CONTENT_KINDS
        ):

            raise ValueError(
                "Unsupported content block kind: "
                + str(
                    self.kind
                )
            )


    def to_dict(self):
        return {
            "kind": self.kind,
            "text": self.text,
            "level": self.level,
            "asset_id": self.asset_id,
            "filename": self.filename,
            "alt_text": self.alt_text,
            "title": self.title,
            "rows": self.rows,
            "html": self.html,
            "latex": self.latex,
            "metadata": self.metadata,
        }


@dataclass
class DocumentItem:
    """
    Ordered Canvas-facing item.

    type:
        text_block
        stimulus
        question
    """

    id: str

    type: str

    title: str = ""

    content: list = field(
        default_factory=list
    )

    question: dict | None = None

    child_question_ids: list = field(
        default_factory=list
    )

    metadata: dict = field(
        default_factory=dict
    )

    def __post_init__(self):
        if self.type not in ITEM_TYPES:
            raise ValueError(
                "Unsupported document item type: "
                + str(self.type)
            )

    def to_dict(self):
        return {
            "id": self.id,
            "type": self.type,
            "title": self.title,
            "content": [
                block.to_dict()
                if isinstance(
                    block,
                    ContentBlock,
                )
                else block
                for block in self.content
            ],
            "question": self.question,
            "child_question_ids": (
                self.child_question_ids
            ),
            "metadata": self.metadata,
        }


@dataclass
class RichQuizDocument:
    """
    Canonical CourseCraft document model.

    The DOCX extractor understands Word.

    The Canvas exporter understands this model.

    Neither side needs to understand the other's
    implementation details.
    """

    title: str

    instructions: list = field(
        default_factory=list
    )

    items: list = field(
        default_factory=list
    )

    assets: list = field(
        default_factory=list
    )

    warnings: list = field(
        default_factory=list
    )

    metadata: dict = field(
        default_factory=dict
    )

    def add_item(
        self,
        item,
    ):
        if not isinstance(
            item,
            DocumentItem,
        ):
            raise TypeError(
                "item must be DocumentItem"
            )

        self.items.append(
            item
        )

    def questions(self):
        result = []

        for item in self.items:
            if (
                item.type
                == "question"
                and item.question
            ):
                result.append(
                    item.question
                )

        return result

    def stimuli(self):
        return [
            item
            for item in self.items
            if item.type
            == "stimulus"
        ]

    def text_blocks(self):
        return [
            item
            for item in self.items
            if item.type
            == "text_block"
        ]

    def to_dict(self):
        return {
            "title": self.title,
            "instructions": [
                block.to_dict()
                if isinstance(
                    block,
                    ContentBlock,
                )
                else block
                for block
                in self.instructions
            ],
            "items": [
                item.to_dict()
                if isinstance(
                    item,
                    DocumentItem,
                )
                else item
                for item in self.items
            ],
            "assets": self.assets,
            "warnings": self.warnings,
            "metadata": self.metadata,
        }


def validate_document_model(
    document,
):
    """
    Validate the canonical CourseCraft rich-document
    structure.

    This validator is intentionally concerned with
    document integrity:

        item identity
        ordering containers
        content blocks
        question identity/type
        stimulus relationships
        parent relationships
        media references

    Question scoring/completeness belongs in:

        quiz.validator

    Canvas/QTI package validation belongs in:

        qti.validator
    """

    errors = []
    warnings = []

    # =====================================================
    # DOCUMENT
    # =====================================================

    if not isinstance(
        document,
        RichQuizDocument,
    ):

        return {
            "valid": False,
            "errors": [
                (
                    "Document is not a "
                    "RichQuizDocument."
                )
            ],
            "warnings": [],
        }

    if not str(
        document.title
        or ""
    ).strip():

        warnings.append(
            "Document title is empty."
        )

    if not isinstance(
        document.items,
        list,
    ):

        return {
            "valid": False,
            "errors": [
                (
                    "Document items must "
                    "be a list."
                )
            ],
            "warnings": warnings,
        }

    if not isinstance(
        document.assets,
        list,
    ):

        errors.append(
            "Document assets must be a list."
        )

    # =====================================================
    # ASSET LOOKUP
    # =====================================================

    asset_ids = set()
    asset_filenames = set()

    if isinstance(
        document.assets,
        list,
    ):

        for asset_index, asset in enumerate(
            document.assets,
            start=1,
        ):

            if not isinstance(
                asset,
                dict,
            ):

                errors.append(
                    (
                        "Asset "
                        f"{asset_index} has an "
                        "invalid structure."
                    )
                )

                continue

            asset_id = (
                asset.get(
                    "id"
                )
            )

            filename = (
                asset.get(
                    "filename"
                )
            )

            if asset_id:

                asset_id = str(
                    asset_id
                )

                if (
                    asset_id
                    in asset_ids
                ):

                    warnings.append(
                        (
                            "Duplicate asset ID: "
                            f"{asset_id}."
                        )
                    )

                asset_ids.add(
                    asset_id
                )

            if filename:

                asset_filenames.add(
                    str(
                        filename
                    )
                )

    # =====================================================
    # ITEM LOOKUP
    # =====================================================

    item_ids = set()
    question_ids = set()
    stimulus_ids = set()

    # Source-visible question numbers are presentation metadata.
    # They are intentionally allowed to repeat across objectives,
    # steps, and sections. DocumentItem.id is the canonical
    # CourseCraft identity for a question.
    source_question_numbers = {}

    # =====================================================
    # CONTENT VALIDATION HELPER
    # =====================================================

    def validate_content(
        blocks,
        owner_id,
    ):

        if not isinstance(
            blocks,
            list,
        ):

            errors.append(
                (
                    f"{owner_id} content "
                    "must be a list."
                )
            )

            return

        for block_index, block in enumerate(
            blocks,
            start=1,
        ):

            if not isinstance(
                block,
                ContentBlock,
            ):

                errors.append(
                    (
                        f"{owner_id} content block "
                        f"{block_index} is not a "
                        "ContentBlock."
                    )
                )

                continue

            # ---------------------------------------------
            # PARAGRAPH / HEADING
            # ---------------------------------------------

            if block.kind in {
                "paragraph",
                "heading",
            }:

                if not str(
                    block.text
                    or ""
                ).strip():

                    warnings.append(
                        (
                            f"{owner_id} contains an "
                            f"empty {block.kind} block."
                        )
                    )

            # ---------------------------------------------
            # HEADING LEVEL
            # ---------------------------------------------

            if (
                block.kind
                == "heading"
                and block.level
                is not None
            ):

                try:

                    level = int(
                        block.level
                    )

                    if (
                        level < 1
                        or level > 9
                    ):

                        warnings.append(
                            (
                                f"{owner_id} contains "
                                "a heading with unusual "
                                f"level {level}."
                            )
                        )

                except (
                    TypeError,
                    ValueError,
                ):

                    errors.append(
                        (
                            f"{owner_id} contains "
                            "an invalid heading level."
                        )
                    )

            # ---------------------------------------------
            # IMAGE
            # ---------------------------------------------

            if (
                block.kind
                == "image"
            ):

                if (
                    not block.asset_id
                    and not block.filename
                ):

                    errors.append(
                        (
                            f"{owner_id} contains an "
                            "image with no asset ID "
                            "or filename."
                        )
                    )

                if (
                    block.asset_id
                    and asset_ids
                    and str(
                        block.asset_id
                    )
                    not in asset_ids
                ):

                    errors.append(
                        (
                            f"{owner_id} references "
                            "missing image asset "
                            f"{block.asset_id}."
                        )
                    )

                if (
                    block.filename
                    and asset_filenames
                    and str(
                        block.filename
                    )
                    not in asset_filenames
                ):

                    errors.append(
                        (
                            f"{owner_id} references "
                            "missing image file "
                            f"{block.filename}."
                        )
                    )

                metadata = (
                    block.metadata
                    or {}
                )

                if not isinstance(
                    metadata,
                    dict,
                ):

                    errors.append(
                        (
                            f"{owner_id} image metadata "
                            "must be a dictionary."
                        )
                    )

                else:

                    for dimension in {
                        "width_inches",
                        "height_inches",
                    }:

                        value = (
                            metadata.get(
                                dimension
                            )
                        )

                        if value is None:
                            continue

                        try:

                            if float(
                                value
                            ) <= 0:

                                errors.append(
                                    (
                                        f"{owner_id} image "
                                        f"{dimension} must "
                                        "be greater than zero."
                                    )
                                )

                        except (
                            TypeError,
                            ValueError,
                        ):

                            errors.append(
                                (
                                    f"{owner_id} image "
                                    f"{dimension} is invalid."
                                )
                            )

                    alignment = (
                        metadata.get(
                            "alignment"
                        )
                    )

                    if (
                        alignment
                        is not None
                        and str(
                            alignment
                        ).lower()
                        not in {
                            "left",
                            "center",
                            "right",
                            "justify",
                        }
                    ):

                        warnings.append(
                            (
                                f"{owner_id} image has "
                                "unrecognized alignment: "
                                f"{alignment}."
                            )
                        )

            # ---------------------------------------------
            # TABLE
            # ---------------------------------------------

            if (
                block.kind
                == "table"
            ):

                if (
                    not block.rows
                    and not str(
                        block.html
                        or ""
                    ).strip()
                ):

                    warnings.append(
                        (
                            f"{owner_id} contains "
                            "an empty table."
                        )
                    )

            # ---------------------------------------------
            # MATH
            # ---------------------------------------------

            if (
                block.kind
                == "math"
                and not str(
                    block.latex
                    or ""
                ).strip()
            ):

                warnings.append(
                    (
                        f"{owner_id} contains "
                        "an empty math block."
                    )
                )

    # =====================================================
    # FIRST ITEM PASS
    # =====================================================

    for item_index, item in enumerate(
        document.items,
        start=1,
    ):

        if not isinstance(
            item,
            DocumentItem,
        ):

            errors.append(
                (
                    "Document item "
                    f"{item_index} is not "
                    "a DocumentItem."
                )
            )

            continue

        # Preserve the item's position in the canonical
        # document sequence. This order is independent of
        # source-visible question, figure, objective, or
        # step numbering.
        item.metadata.setdefault(
            "source_order",
            item_index,
        )

        item_id = str(
            item.id
            or ""
        ).strip()

        if not item_id:

            errors.append(
                "Document item is missing an ID."
            )

            continue

        if (
            item_id
            in item_ids
        ):

            errors.append(
                (
                    "Duplicate document item ID: "
                    f"{item_id}."
                )
            )

        item_ids.add(
            item_id
        )

        validate_content(
            item.content,
            item_id,
        )

        # -------------------------------------------------
        # QUESTION
        # -------------------------------------------------

        if (
            item.type
            == "question"
        ):

            if not isinstance(
                item.question,
                dict,
            ):

                errors.append(
                    (
                        f"{item_id} has no valid "
                        "question data."
                    )
                )

                continue

            question_ids.add(
                item_id
            )

            # ---------------------------------------------
            # SOURCE QUESTION NUMBER
            # ---------------------------------------------
            #
            # Visible question numbers belong to the source
            # document and may restart in each objective,
            # step, or section.
            #
            # DocumentItem.id is the canonical CourseCraft
            # identity. The visible number is retained only
            # as source metadata for traceability.

            question_number = (
                item.question.get(
                    "number"
                )
            )

            if question_number is not None:

                source_number = str(
                    question_number
                ).strip()

                item.metadata.setdefault(
                    "source_question_number",
                    source_number,
                )

                source_question_numbers.setdefault(
                    source_number,
                    [],
                ).append(
                    item_id
                )

            question_type = (
                normalize_question_type(
                    item.question.get(
                        "type"
                    )
                )
            )

            if (
                question_type
                is None
            ):

                warnings.append(
                    (
                        f"{item_id} has an "
                        "unrecognized question type."
                    )
                )

            else:

                item.question[
                    "type"
                ] = question_type

        # -------------------------------------------------
        # STIMULUS
        # -------------------------------------------------

        elif (
            item.type
            == "stimulus"
        ):

            stimulus_ids.add(
                item_id
            )

            if not item.content:

                errors.append(
                    (
                        f"{item_id} has no content."
                    )
                )

            if not isinstance(
                item.child_question_ids,
                list,
            ):

                errors.append(
                    (
                        f"{item_id} child question "
                        "IDs must be a list."
                    )
                )

        # -------------------------------------------------
        # TEXT BLOCK
        # -------------------------------------------------

        elif (
            item.type
            == "text_block"
        ):

            if not item.content:

                warnings.append(
                    (
                        f"{item_id} is empty."
                    )
                )

    # =====================================================
    # STIMULUS -> QUESTION RELATIONSHIPS
    # =====================================================

    stimulus_children = {}

    for item in document.items:

        if (
            not isinstance(
                item,
                DocumentItem,
            )
            or item.type
            != "stimulus"
        ):

            continue

        children = (
            item.child_question_ids
            if isinstance(
                item.child_question_ids,
                list,
            )
            else []
        )

        seen_children = set()

        for child_id in children:

            child_id = str(
                child_id
                or ""
            ).strip()

            if not child_id:

                errors.append(
                    (
                        f"{item.id} contains an "
                        "empty child question ID."
                    )
                )

                continue

            if (
                child_id
                in seen_children
            ):

                errors.append(
                    (
                        f"{item.id} contains duplicate "
                        f"child question {child_id}."
                    )
                )

                continue

            seen_children.add(
                child_id
            )

            if (
                child_id
                not in question_ids
            ):

                errors.append(
                    (
                        f"{item.id} references "
                        "missing question "
                        f"{child_id}."
                    )
                )

                continue

            previous_parent = (
                stimulus_children.get(
                    child_id
                )
            )

            if (
                previous_parent
                and previous_parent
                != item.id
            ):

                errors.append(
                    (
                        f"{child_id} is attached to "
                        "multiple stimuli: "
                        f"{previous_parent} and "
                        f"{item.id}."
                    )
                )

            else:

                stimulus_children[
                    child_id
                ] = item.id

    # =====================================================
    # QUESTION -> STIMULUS RELATIONSHIPS
    # =====================================================

    for item in document.items:

        if (
            not isinstance(
                item,
                DocumentItem,
            )
            or item.type
            != "question"
            or not isinstance(
                item.question,
                dict,
            )
        ):

            continue

        parent = (
            item.question.get(
                "parent_stimulus"
            )
        )

        if not parent:
            continue

        parent = str(
            parent
        )

        if (
            parent
            not in stimulus_ids
        ):

            errors.append(
                (
                    f"{item.id} references missing "
                    f"stimulus {parent}."
                )
            )

            continue

        declared_parent = (
            stimulus_children.get(
                item.id
            )
        )

        if (
            declared_parent
            and declared_parent
            != parent
        ):

            errors.append(
                (
                    f"{item.id} parent stimulus "
                    f"is {parent}, but it is listed "
                    f"under {declared_parent}."
                )
            )

        elif (
            declared_parent
            is None
        ):

            warnings.append(
                (
                    f"{item.id} references stimulus "
                    f"{parent}, but the stimulus does "
                    "not list the question as a child."
                )
            )

    # =====================================================
    # RESULT
    # =====================================================

    return {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
    }