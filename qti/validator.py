import os
import re
import tempfile
import zipfile
import xml.etree.ElementTree as ET


# =========================================================
# NAMESPACES
# =========================================================

MANIFEST_NS = {
    "cc": (
        "http://www.imsglobal.org/"
        "xsd/imsccv1p1/imscp_v1p1"
    )
}

QTI_NS = {
    "qti": (
        "http://www.imsglobal.org/"
        "xsd/ims_qtiasiv1p2"
    )
}

CANVAS_NS = {
    "canvas": (
        "http://canvas.instructure.com/"
        "xsd/cccv1p0"
    )
}

GRADED_TYPES = {
    "multiple_choice_question",
    "multiple_answers_question",
    "numerical_question",
    "true_false_question",
    "essay_question",
    "short_answer_question",
    "file_upload_question",
    "matching_question",
}


RICH_CONTENT_TYPES = {
    "text_only_question",
}


SUPPORTED_TYPES = (
    GRADED_TYPES
    | RICH_CONTENT_TYPES
)

# =========================================================
# HELPERS
# =========================================================

def metadata_value(
    item,
    field_name,
):
    """
    Read a Canvas QTI metadata field from an item.
    """

    fields = item.findall(
        ".//qti:qtimetadatafield",
        QTI_NS,
    )

    for field in fields:

        label = field.find(
            "qti:fieldlabel",
            QTI_NS,
        )

        entry = field.find(
            "qti:fieldentry",
            QTI_NS,
        )

        if (
            label is not None
            and label.text == field_name
        ):

            if entry is None:
                return None

            return entry.text

    return None


def numeric_text(element):
    """
    Safely convert XML text to float.
    """

    if element is None:
        return None

    if element.text is None:
        return None

    try:
        return float(
            element.text.strip()
        )

    except ValueError:
        return None


def canvas_media_references(
    xml_text,
):
    """
    Find media referenced using Canvas package paths.

    Example:

        $IMS-CC-FILEBASE$/Uploaded Media/image.png

    Returns package-relative paths such as:

        Uploaded Media/image.png
    """

    if not xml_text:
        return set()

    pattern = re.compile(
        r"\$IMS-CC-FILEBASE\$/"
        r"(.+?)"
        r"(?="
        r"&quot;|"
        r"&#34;|"
        r"&#x22;|"
        r"\"|"
        r"'|"
        r"<|"
        r">"
        r")",
        re.IGNORECASE,
    )

    references = set()

    for match in pattern.finditer(
        xml_text
    ):

        reference = (
            match.group(1)
            .strip()
        )

        if reference:
            references.add(
                reference
            )

    return references


# =========================================================
# MAIN VALIDATOR
# =========================================================

def validate_qti_package(
    zip_path,
    expected_questions=None,
):
    """
    Validate CourseCraft's Canvas New Quiz package.

    Supports:

    - graded questions
    - shared stimulus/text items
    - images and Uploaded Media
    - stimulus/question relationships
    - numeric questions
    - multiple choice
    - multiple answer
    - manifest resources
    - Canvas assessment metadata

    Returns:

        results, errors, warnings
    """

    results = []
    errors = []
    warnings = []

    # =====================================================
    # ZIP EXISTS
    # =====================================================

    if not os.path.exists(
        zip_path
    ):

        errors.append(
            f"Package does not exist: "
            f"{zip_path}"
        )

        return (
            results,
            errors,
            warnings,
        )

    if not zipfile.is_zipfile(
        zip_path
    ):

        errors.append(
            "File is not a valid ZIP archive."
        )

        return (
            results,
            errors,
            warnings,
        )

    results.append(
        "Valid ZIP archive"
    )

    # =====================================================
    # OPEN ZIP
    # =====================================================

    with zipfile.ZipFile(
        zip_path,
        "r",
    ) as package:

        bad_file = (
            package.testzip()
        )

        if bad_file is not None:

            errors.append(
                f"Corrupt ZIP entry: "
                f"{bad_file}"
            )

            return (
                results,
                errors,
                warnings,
            )

        results.append(
            "ZIP integrity passed"
        )

        names = (
            package.namelist()
        )

        name_set = set(
            names
        )

        # =================================================
        # REQUIRED PACKAGE CONTENT
        # =================================================

        if (
            "imsmanifest.xml"
            not in name_set
        ):

            errors.append(
                "imsmanifest.xml is missing."
            )

            return (
                results,
                errors,
                warnings,
            )

        results.append(
            "imsmanifest.xml found"
        )

        if (
            "non_cc_assessments/"
            not in name_set
        ):

            warnings.append(
                "non_cc_assessments/ "
                "folder is not present."
            )

        else:

            results.append(
                "non_cc_assessments/ found"
            )

        # =================================================
        # FIND ASSESSMENT FILES
        # =================================================

        assessment_files = [
            name
            for name in names
            if (
                name.endswith(".xml")
                and name
                != "imsmanifest.xml"
                and not name.endswith(
                    "assessment_meta.xml"
                )
            )
        ]

        meta_files = [
            name
            for name in names
            if name.endswith(
                "assessment_meta.xml"
            )
        ]

        if (
            len(
                assessment_files
            )
            != 1
        ):

            errors.append(
                "Expected exactly one "
                "assessment XML but found "
                f"{len(assessment_files)}."
            )

            return (
                results,
                errors,
                warnings,
            )

        if (
            len(
                meta_files
            )
            != 1
        ):

            errors.append(
                "Expected exactly one "
                "assessment_meta.xml but found "
                f"{len(meta_files)}."
            )

            return (
                results,
                errors,
                warnings,
            )

        assessment_relative = (
            assessment_files[0]
        )

        meta_relative = (
            meta_files[0]
        )

        results.append(
            "One assessment XML found"
        )

        results.append(
            "assessment_meta.xml found"
        )

        # =================================================
        # TEMP EXTRACTION
        # =================================================

        with tempfile.TemporaryDirectory() as temp_dir:

            package.extractall(
                temp_dir
            )

            manifest_path = os.path.join(
                temp_dir,
                "imsmanifest.xml",
            )

            assessment_path = os.path.join(
                temp_dir,
                assessment_relative,
            )

            meta_path = os.path.join(
                temp_dir,
                meta_relative,
            )

            # =============================================
            # PARSE MANIFEST
            # =============================================

            try:

                manifest_tree = ET.parse(
                    manifest_path
                )

                manifest_root = (
                    manifest_tree.getroot()
                )

                results.append(
                    "Manifest XML is well formed"
                )

            except ET.ParseError as error:

                errors.append(
                    "Manifest XML error: "
                    f"{error}"
                )

                return (
                    results,
                    errors,
                    warnings,
                )

            # =============================================
            # PARSE ASSESSMENT
            # =============================================

            try:

                assessment_tree = ET.parse(
                    assessment_path
                )

                assessment_root = (
                    assessment_tree.getroot()
                )

                results.append(
                    "Assessment XML is well formed"
                )

            except ET.ParseError as error:

                errors.append(
                    "Assessment XML error: "
                    f"{error}"
                )

                return (
                    results,
                    errors,
                    warnings,
                )

            # =============================================
            # PARSE ASSESSMENT META
            # =============================================

            try:

                meta_tree = ET.parse(
                    meta_path
                )

                meta_root = (
                    meta_tree.getroot()
                )

                results.append(
                    "assessment_meta.xml "
                    "is well formed"
                )

            except ET.ParseError as error:

                errors.append(
                    "assessment_meta.xml error: "
                    f"{error}"
                )

                return (
                    results,
                    errors,
                    warnings,
                )

            # =============================================
            # MANIFEST NAMESPACE
            # =============================================

            expected_manifest_tag = (
                "{"
                + MANIFEST_NS["cc"]
                + "}manifest"
            )

            if (
                manifest_root.tag
                != expected_manifest_tag
            ):

                errors.append(
                    "Manifest is not using the "
                    "IMS Common Cartridge 1.1 "
                    "namespace."
                )

            else:

                results.append(
                    "IMS Common Cartridge "
                    "namespace passed"
                )

            # =============================================
            # MANIFEST METADATA
            # =============================================

            schema = (
                manifest_root.find(
                    ".//cc:schema",
                    MANIFEST_NS,
                )
            )

            schema_version = (
                manifest_root.find(
                    ".//cc:schemaversion",
                    MANIFEST_NS,
                )
            )

            if (
                schema is None
                or schema.text
                != "IMS Content"
            ):

                errors.append(
                    "Manifest schema "
                    "is not IMS Content."
                )

            else:

                results.append(
                    "Manifest schema = IMS Content"
                )

            if (
                schema_version is None
                or schema_version.text
                != "1.1.3"
            ):

                errors.append(
                    "Manifest schemaversion "
                    "is not 1.1.3."
                )

            else:

                results.append(
                    "Manifest version = 1.1.3"
                )

            # =============================================
            # MANIFEST RESOURCES
            # =============================================

            resources = (
                manifest_root.findall(
                    ".//cc:resource",
                    MANIFEST_NS,
                )
            )

            qti_resources = [
                resource
                for resource
                in resources
                if (
                    resource.attrib.get(
                        "type"
                    )
                    == "imsqti_xmlv1p2"
                )
            ]

            meta_resources = [
                resource
                for resource
                in resources
                if (
                    resource.attrib.get(
                        "type"
                    )
                    == (
                        "associatedcontent/"
                        "imscc_xmlv1p1/"
                        "learning-application-resource"
                    )
                )
            ]

            if (
                len(
                    qti_resources
                )
                != 1
            ):

                errors.append(
                    "Expected one QTI resource "
                    f"but found "
                    f"{len(qti_resources)}."
                )

            else:

                results.append(
                    "One QTI manifest "
                    "resource found"
                )

            if (
                len(
                    meta_resources
                )
                != 1
            ):

                errors.append(
                    "Expected one Canvas "
                    "metadata resource but found "
                    f"{len(meta_resources)}."
                )

            else:

                results.append(
                    "One metadata manifest "
                    "resource found"
                )

            # =============================================
            # MANIFEST DEPENDENCY
            # =============================================

            if (
                len(
                    qti_resources
                )
                == 1
                and len(
                    meta_resources
                )
                == 1
            ):

                qti_resource = (
                    qti_resources[0]
                )

                meta_resource = (
                    meta_resources[0]
                )

                meta_ident = (
                    meta_resource.attrib.get(
                        "identifier"
                    )
                )

                dependency = (
                    qti_resource.find(
                        "cc:dependency",
                        MANIFEST_NS,
                    )
                )

                if (
                    dependency is None
                    or dependency.attrib.get(
                        "identifierref"
                    )
                    != meta_ident
                ):

                    errors.append(
                        "QTI resource dependency "
                        "does not reference "
                        "assessment metadata."
                    )

                else:

                    results.append(
                        "Assessment metadata "
                        "dependency passed"
                    )

            # =============================================
            # MANIFEST FILE PATHS
            # =============================================

            manifest_files = []

            for element in (
                manifest_root.findall(
                    ".//cc:file",
                    MANIFEST_NS,
                )
            ):

                href = (
                    element.attrib.get(
                        "href"
                    )
                )

                if href:

                    manifest_files.append(
                        href
                    )

            if (
                assessment_relative
                not in manifest_files
            ):

                errors.append(
                    "Manifest does not reference "
                    "the assessment XML path."
                )

            else:

                results.append(
                    "Manifest references "
                    "assessment XML"
                )

            if (
                meta_relative
                not in manifest_files
            ):

                errors.append(
                    "Manifest does not reference "
                    "assessment_meta.xml."
                )

            else:

                results.append(
                    "Manifest references "
                    "assessment metadata"
                )

            for path in (
                manifest_files
            ):

                if path not in name_set:

                    errors.append(
                        "Manifest references "
                        "missing file: "
                        f"{path}"
                    )

            # =============================================
            # CANVAS META NAMESPACE
            # =============================================

            expected_meta_tag = (
                "{"
                + CANVAS_NS["canvas"]
                + "}quiz"
            )

            if (
                meta_root.tag
                != expected_meta_tag
            ):

                errors.append(
                    "assessment_meta.xml "
                    "is not using Canvas "
                    "cccv1p0 namespace."
                )

            else:

                results.append(
                    "Canvas assessment metadata "
                    "namespace passed"
                )

            # =============================================
            # META POINTS
            # =============================================

            points_element = (
                meta_root.find(
                    "canvas:points_possible",
                    CANVAS_NS,
                )
            )

            meta_points = (
                numeric_text(
                    points_element
                )
            )

            if (
                meta_points
                is None
            ):

                errors.append(
                    "Canvas metadata is missing "
                    "points_possible."
                )

            else:

                results.append(
                    "Canvas points_possible "
                    f"found: {meta_points:g}"
                )

            # =============================================
            # ASSESSMENT
            # =============================================

            assessment = (
                assessment_root.find(
                    "qti:assessment",
                    QTI_NS,
                )
            )

            if (
                assessment
                is None
            ):

                errors.append(
                    "Assessment element "
                    "is missing."
                )

                return (
                    results,
                    errors,
                    warnings,
                )

            results.append(
                "QTI assessment element found"
            )

            section = (
                assessment.find(
                    "qti:section",
                    QTI_NS,
                )
            )

            if section is None:

                errors.append(
                    "root_section is missing."
                )

                return (
                    results,
                    errors,
                    warnings,
                )

            results.append(
                "QTI section found"
            )

            # =============================================
            # ALL ITEMS
            # =============================================

            items = (
                section.findall(
                    "qti:item",
                    QTI_NS,
                )
            )

            # =============================================
            # CLASSIFY ITEMS
            # =============================================

            graded_items = []
            rich_items = []
            unknown_items = []

            for item in items:

                question_type = (
                    metadata_value(
                        item,
                        "question_type",
                    )
                )

                if (
                    question_type
                    in GRADED_TYPES
                ):

                    graded_items.append(
                        item
                    )

                elif (
                    question_type
                    in RICH_CONTENT_TYPES
                ):

                    rich_items.append(
                        item
                    )

                else:

                    unknown_items.append(
                        item
                    )

            results.append(
                "Assessment contains "
                f"{len(graded_items)} "
                "graded question(s)"
            )

            results.append(
                "Assessment contains "
                f"{len(rich_items)} "
                "rich-content/stimulus item(s)"
            )

            # =============================================
            # UNKNOWN TYPES
            # =============================================

            for item in (
                unknown_items
            ):

                title = (
                    item.attrib.get(
                        "title"
                    )
                    or "Untitled item"
                )

                question_type = (
                    metadata_value(
                        item,
                        "question_type",
                    )
                )

                errors.append(
                    f"{title}: unsupported "
                    "question_type "
                    f"{question_type!r}."
                )

            # =============================================
            # EXPECTED GRADED QUESTION COUNT
            # =============================================

            if (
                expected_questions
                is not None
                and len(
                    graded_items
                )
                != expected_questions
            ):

                errors.append(
                    f"Expected "
                    f"{expected_questions} "
                    "graded questions but found "
                    f"{len(graded_items)}."
                )

            # =============================================
            # ITEM IDENTIFIERS
            # =============================================

            item_idents = set()

            for item in items:

                ident = (
                    item.attrib.get(
                        "ident"
                    )
                )

                if not ident:

                    errors.append(
                        "QTI item is missing ident."
                    )

                    continue

                if (
                    ident
                    in item_idents
                ):

                    errors.append(
                        "Duplicate QTI item ident: "
                        f"{ident}"
                    )

                item_idents.add(
                    ident
                )

            # =============================================
            # STIMULUS VALIDATION
            # =============================================

            stimulus_idents = set()

            for item in (
                rich_items
            ):

                title = (
                    item.attrib.get(
                        "title"
                    )
                    or "Rich content"
                )

                ident = (
                    item.attrib.get(
                        "ident"
                    )
                )

                if ident:

                    stimulus_idents.add(
                        ident
                    )

                points_value = (
                    metadata_value(
                        item,
                        "points_possible",
                    )
                )

                try:

                    points = float(
                        points_value
                        or 0
                    )

                    if (
                        abs(points)
                        > 0.0001
                    ):

                        errors.append(
                            f"{title}: "
                            "rich-content item "
                            "must have 0 points."
                        )

                except ValueError:

                    errors.append(
                        f"{title}: invalid "
                        "points_possible."
                    )

                presentation = (
                    item.find(
                        "qti:presentation",
                        QTI_NS,
                    )
                )

                if (
                    presentation
                    is None
                ):

                    errors.append(
                        f"{title}: stimulus "
                        "presentation is missing."
                    )

            # =============================================
            # GRADED QUESTIONS
            # =============================================

            total_points = 0.0

            numeric_count = 0

            attached_count = 0

            for item_index, item in enumerate(
                graded_items,
                start=1,
            ):

                title = (
                    item.attrib.get(
                        "title"
                    )
                    or (
                        f"Question "
                        f"{item_index}"
                    )
                )

                question_type = (
                    metadata_value(
                        item,
                        "question_type",
                    )
                )

                # -----------------------------------------
                # REQUIRED METADATA
                # -----------------------------------------

                required_metadata = [
                    "question_type",
                    "points_possible",
                    (
                        "assessment_question_"
                        "identifierref"
                    ),
                    "calculator_type",
                ]

                if question_type in {
                        "multiple_choice_question",
                        "multiple_answers_question",
                        "true_false_question",
                        "short_answer_question",
                    }:
                        required_metadata.append(
                           "original_answer_ids"
                        )

                for field_name in (
                    required_metadata
                ):

                    value = (
                        metadata_value(
                            item,
                            field_name,
                        )
                    )

                    if value is None:

                        errors.append(
                            f"{title}: missing "
                            f"{field_name}."
                        )

                # -----------------------------------------
                # POINTS
                # -----------------------------------------

                points_value = (
                    metadata_value(
                        item,
                        "points_possible",
                    )
                )

                try:

                    total_points += float(
                        points_value
                        or 0
                    )

                except ValueError:

                    errors.append(
                        f"{title}: invalid "
                        "points_possible."
                    )

                # -----------------------------------------
                # PARENT STIMULUS
                # -----------------------------------------

                parent_ident = (
                    metadata_value(
                        item,
                        (
                            "parent_stimulus_"
                            "item_ident"
                        ),
                    )
                )

                if parent_ident:

                    attached_count += 1

                    if (
                        parent_ident
                        not in stimulus_idents
                    ):

                        errors.append(
                            f"{title}: references "
                            "missing stimulus "
                            f"{parent_ident}."
                        )

                # -----------------------------------------
                # MULTIPLE CHOICE
                # -----------------------------------------

                if (
                    question_type
                    == "multiple_choice_question"
                ):

                    response = (
                        item.find(
                            ".//qti:response_lid",
                            QTI_NS,
                        )
                    )

                    if (
                        response
                        is None
                    ):

                        errors.append(
                            f"{title}: missing "
                            "response_lid."
                        )

                    elif (
                        response.attrib.get(
                            "rcardinality"
                        )
                        != "Single"
                    ):

                        errors.append(
                            f"{title}: Multiple "
                            "Choice must use "
                            "Single cardinality."
                        )

                # -----------------------------------------
                # MULTIPLE ANSWER
                # -----------------------------------------

                elif (
                    question_type
                    == "multiple_answers_question"
                ):

                    response = (
                        item.find(
                            ".//qti:response_lid",
                            QTI_NS,
                        )
                    )

                    if (
                        response
                        is None
                    ):

                        errors.append(
                            f"{title}: missing "
                            "response_lid."
                        )

                    elif (
                        response.attrib.get(
                            "rcardinality"
                        )
                        != "Multiple"
                    ):

                        errors.append(
                            f"{title}: Multiple "
                            "Answer must use "
                            "Multiple cardinality."
                        )

                # -----------------------------------------
                # TRUE / FALSE
                # -----------------------------------------

                elif (
                    question_type
                    == "true_false_question"
                ):

                    response = item.find(
                        ".//qti:response_lid",
                        QTI_NS,
                    )

                    if response is None:

                        errors.append(
                            f"{title}: True/False "
                            "is missing response_lid."
                        )

                    elif (
                        response.attrib.get(
                            "rcardinality"
                        )
                        != "Single"
                    ):

                        errors.append(
                            f"{title}: True/False "
                            "must use Single cardinality."
                        )

                    labels = item.findall(
                        ".//qti:response_label",
                        QTI_NS,
                    )

                    if len(labels) != 2:

                        errors.append(
                            f"{title}: True/False "
                            "must contain exactly "
                            "two answer choices."
                        )

                # -----------------------------------------
                # ESSAY
                # -----------------------------------------

                elif (
                    question_type
                    == "essay_question"
                ):

                    response = item.find(
                        ".//qti:response_str",
                        QTI_NS,
                    )

                    if response is None:

                        errors.append(
                            f"{title}: Essay question "
                            "is missing response_str."
                        )

                    elif (
                        response.attrib.get(
                            "rcardinality"
                        )
                        != "Single"
                    ):

                        errors.append(
                            f"{title}: Essay response "
                            "must use Single cardinality."
                        )

                    render_fib = item.find(
                        ".//qti:render_fib",
                        QTI_NS,
                    )

                    if render_fib is None:

                        errors.append(
                            f"{title}: Essay question "
                            "is missing its text-entry "
                            "response field."
                        )

                # -----------------------------------------
                # FILL IN THE BLANK / SHORT ANSWER
                # -----------------------------------------

                elif (
                    question_type
                    == "short_answer_question"
                ):

                    response = item.find(
                        ".//qti:response_str",
                        QTI_NS,
                    )

                    if response is None:

                        errors.append(
                            f"{title}: Fill in the Blank "
                            "is missing response_str."
                        )

                    elif (
                        response.attrib.get(
                            "rcardinality"
                        )
                        != "Single"
                    ):

                        errors.append(
                            f"{title}: Fill in the Blank "
                            "must use Single cardinality."
                        )

                    render_fib = item.find(
                        ".//qti:render_fib",
                        QTI_NS,
                    )

                    if render_fib is None:

                        errors.append(
                            f"{title}: Fill in the Blank "
                            "is missing render_fib."
                        )

                    accepted = item.findall(
                        ".//qti:varequal",
                        QTI_NS,
                    )

                    if not accepted:

                        errors.append(
                            f"{title}: Fill in the Blank "
                            "has no accepted answers."
                        )

                # -----------------------------------------
                # NUMERIC
                # -----------------------------------------

                elif (
                    question_type
                    == "numerical_question"
                ):

                    numeric_count += 1

                    response = (
                        item.find(
                            ".//qti:response_str",
                            QTI_NS,
                        )
                    )

                    if (
                        response
                        is None
                    ):

                        errors.append(
                            f"{title}: missing "
                            "response_str."
                        )

                        continue

                    if (
                        response.attrib.get(
                            "rcardinality"
                        )
                        != "Single"
                    ):

                        errors.append(
                            f"{title}: numeric "
                            "response must use "
                            "Single cardinality."
                        )

                    render_fib = (
                        response.find(
                            "qti:render_fib",
                            QTI_NS,
                        )
                    )

                    if (
                        render_fib
                        is None
                    ):

                        errors.append(
                            f"{title}: missing "
                            "render_fib."
                        )

                        continue

                    if (
                        render_fib.attrib.get(
                            "fibtype"
                        )
                        != "Decimal"
                    ):

                        errors.append(
                            f"{title}: numeric "
                            "render_fib must "
                            "use Decimal."
                        )

                    response_label = (
                        render_fib.find(
                            "qti:response_label",
                            QTI_NS,
                        )
                    )

                    if (
                        response_label
                        is None
                    ):

                        errors.append(
                            f"{title}: numeric "
                            "response label "
                            "is missing."
                        )
            # =============================================
            # MEDIA REFERENCES
            # =============================================

            assessment_text = (
                package.read(
                    assessment_relative
                ).decode(
                    "utf-8",
                    errors="replace",
                )
            )

            media_references = (
                canvas_media_references(
                    assessment_text
                )
            )

            for reference in sorted(
                media_references
            ):

                if (
                    reference
                    not in name_set
                ):

                    errors.append(
                        "Assessment references "
                        "missing media: "
                        f"{reference}"
                    )

                if (
                    reference
                    not in manifest_files
                ):

                    errors.append(
                        "Assessment media is "
                        "not declared in manifest: "
                        f"{reference}"
                    )

            if media_references:

                results.append(
                    f"Checked "
                    f"{len(media_references)} "
                    "media reference(s)"
                )

            # =============================================
            # UNUSED MEDIA
            # =============================================

            packaged_media = {
                name
                for name in names
                if (
                    name.startswith(
                        "Uploaded Media/"
                    )
                    and not name.endswith(
                        "/"
                    )
                )
            }

            unused_media = (
                packaged_media
                - media_references
            )

            if unused_media:

                warnings.append(
                    "Package contains unused "
                    "media: "
                    + ", ".join(
                        sorted(
                            unused_media
                        )
                    )
                )

            # =============================================
            # POINT TOTAL
            # =============================================

            if (
                meta_points
                is not None
                and abs(
                    total_points
                    - meta_points
                )
                > 0.0001
            ):

                errors.append(
                    "Graded question points "
                    f"total ({total_points:g}) "
                    "does not match "
                    "assessment_meta.xml "
                    f"({meta_points:g})."
                )

            else:

                results.append(
                    "Graded question points "
                    "match assessment metadata"
                )

            # =============================================
            # SUMMARY
            # =============================================

            results.append(
                f"Checked "
                f"{numeric_count} "
                "numeric question(s)"
            )

            results.append(
                f"Checked "
                f"{attached_count} "
                "stimulus relationship(s)"
            )

    return (
        results,
        errors,
        warnings,
    )