import hashlib
import html
import os
import tempfile
import uuid
import zipfile
from datetime import date

from quiz.normalizer import normalize_quiz
from qti.generator import generate_assessment_xml
from qti.rich_content import render_content_blocks

from qti.assessment_meta import (
    generate_assessment_meta_xml,
)
from qti.media import MediaRegistry


# =========================================================
# HELPERS
# =========================================================

def xml_escape(value):
    if value is None:
        return ""

    return html.escape(
        str(value),
        quote=True,
    )


def random_ident():
    """
    Generate a Canvas-style identifier.
    """

    return "g" + uuid.uuid4().hex


def hash_ident(value):
    """
    Generate a stable identifier from another identifier.
    """

    digest = hashlib.md5(
        str(value).encode("utf-8")
    ).hexdigest()

    return "g" + digest


# =========================================================
# IMS COMMON CARTRIDGE MANIFEST
# =========================================================

def generate_manifest_xml(
    quiz_ident,
    meta_ident,
    package_title,
    media_files=None,
):
    """
    Build the IMS Common Cartridge manifest.

    Supports any number of packaged media files.
    """

    today = date.today().isoformat()

    media_files = media_files or []

    media_resources = []

    for media in media_files:

        package_path = media.get(
            "package_path"
        )

        if not package_path:
            continue

        resource_ident = hash_ident(
            "media:"
            + package_path
        )

        href = xml_escape(
            package_path
        )

        media_resources.append(
            f"""    <resource
        identifier="{resource_ident}"
        type="webcontent"
        href="{href}">
      <file href="{href}"/>
    </resource>"""
        )

    media_resources_xml = (
        "\n\n".join(
            media_resources
        )
    )

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<manifest
    identifier="{random_ident()}"
    xmlns="http://www.imsglobal.org/xsd/imsccv1p1/imscp_v1p1"
    xmlns:lom="http://ltsc.ieee.org/xsd/imsccv1p1/LOM/resource"
    xmlns:imsmd="http://www.imsglobal.org/xsd/imsmd_v1p2"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        http://www.imsglobal.org/xsd/imsccv1p1/imscp_v1p1
        http://www.imsglobal.org/xsd/imscp_v1p1.xsd
        http://ltsc.ieee.org/xsd/imsccv1p1/LOM/resource
        http://www.imsglobal.org/profile/cc/ccv1p1/LOM/ccv1p1_lomresource_v1p0.xsd
        http://www.imsglobal.org/xsd/imsmd_v1p2
        http://www.imsglobal.org/xsd/imsmd_v1p2p2.xsd">

  <metadata>

    <schema>IMS Content</schema>

    <schemaversion>1.1.3</schemaversion>

    <imsmd:lom>

      <imsmd:general>

        <imsmd:title>

          <imsmd:string>{xml_escape(package_title)}</imsmd:string>

        </imsmd:title>

      </imsmd:general>

      <imsmd:lifeCycle>

        <imsmd:contribute>

          <imsmd:date>

            <imsmd:dateTime>{today}</imsmd:dateTime>

          </imsmd:date>

        </imsmd:contribute>

      </imsmd:lifeCycle>

    </imsmd:lom>

  </metadata>

  <organizations/>

  <resources>

    <resource
        identifier="{quiz_ident}"
        type="imsqti_xmlv1p2">

      <file
          href="{quiz_ident}/{quiz_ident}.xml"/>

      <dependency
          identifierref="{meta_ident}"/>

    </resource>

    <resource
        identifier="{meta_ident}"
        type="associatedcontent/imscc_xmlv1p1/learning-application-resource"
        href="{quiz_ident}/assessment_meta.xml">

      <file
          href="{quiz_ident}/assessment_meta.xml"/>

    </resource>

{media_resources_xml}

  </resources>

</manifest>
"""


# =========================================================
# PACKAGE BUILDER
# =========================================================

def create_qti_package(
    quiz_data,
    output_path,
    settings=None,
    stimuli=None,
    assets=None,
    ordered_items=None,

):
    """
    Build a Canvas-style QTI package.

    Rich package structure:

        imsmanifest.xml

        <quiz_ident>/
            <quiz_ident>.xml
            assessment_meta.xml

        Uploaded Media/
            image-1.png
            image-2.jpg
            ...
            image-N.*

        non_cc_assessments/

    MediaRegistry determines which extracted assets are
    actually referenced by exported content.

    There is no hard-coded image-count limit.
    """

    # -----------------------------------------------------
    # NORMALIZE QUIZ
    # -----------------------------------------------------

    quiz_data = normalize_quiz(
        quiz_data
    )

    stimuli = stimuli or []
    assets = assets or []

    # -----------------------------------------------------
    # IDENTIFIERS
    # -----------------------------------------------------

    quiz_ident = random_ident()

    meta_ident = hash_ident(
        f"{quiz_ident}:meta"
    )

    # -----------------------------------------------------
    # SETTINGS
    # -----------------------------------------------------

    final_settings = {
        "description": "",
        "shuffle_questions": False,
        "shuffle_answers": False,
        "show_correct_answers": False,
        "allowed_attempts": 1,
        "one_question_at_a_time": False,
        "cant_go_back": False,
        "calculator": "none",
    }

    if settings:
        final_settings.update(
            settings
        )

    # -----------------------------------------------------
    # MEDIA REGISTRY
    # -----------------------------------------------------

    media_registry = MediaRegistry(
        assets
    )

    # -----------------------------------------------------
    # CANVAS QUIZ INSTRUCTIONS
    # -----------------------------------------------------
    #
    # The canonical rich-document builder identifies the
    # opening instructional material with:
    #
    #     semantic_role = "introduction_candidate"
    #
    # Canvas New Quizzes stores this content in the quiz
    # Instructions field, represented by the assessment
    # metadata <description> value.
    #
    # Render the introduction through the same rich-content
    # pipeline as Text Blocks so formatting, links, figures,
    # captions, math, and packaged media remain consistent.

    introduction_items = []

    if ordered_items is not None:

        introduction_items = [
            item
            for item in ordered_items
            if (
                getattr(
                    item,
                    "type",
                    None,
                )
                == "text_block"
                and (
                    getattr(
                        item,
                        "metadata",
                        {},
                    )
                    or {}
                ).get(
                    "semantic_role"
                )
                == "introduction_candidate"
            )
        ]

    if len(
        introduction_items
    ) > 1:

        raise ValueError(
            "Canonical document contains multiple "
            "introduction candidates."
        )

    if introduction_items:

        introduction_html = (
            render_content_blocks(
                introduction_items[
                    0
                ].content,
                media_registry=(
                    media_registry
                ),
            )
        )

        if introduction_html.strip():

            final_settings[
                "description"
            ] = introduction_html

    # -----------------------------------------------------
    # ASSESSMENT XML
    # -----------------------------------------------------
    #
    # IMPORTANT:
    #
    # Generate assessment XML BEFORE the manifest.
    #
    # The generator registers images as it encounters
    # stimulus/text content. After this function returns,
    # media_registry.files() represents the media that is
    # actually used by the exported assessment.
    # -----------------------------------------------------

    assessment_xml = (
        generate_assessment_xml(
            quiz_data,
            quiz_ident=quiz_ident,
            settings=final_settings,
            stimuli=stimuli,
            media_registry=media_registry,
            ordered_items=ordered_items,
        )
    )
    # -----------------------------------------------------
    # ASSESSMENT META
    # -----------------------------------------------------

    assessment_meta_xml = (
        generate_assessment_meta_xml(
            quiz_data,
            quiz_ident,
            settings=final_settings,
        )
    )

    # -----------------------------------------------------
    # USED MEDIA
    # -----------------------------------------------------

    media_files = (
        media_registry.files()
    )

    # -----------------------------------------------------
    # MANIFEST
    # -----------------------------------------------------

    manifest_xml = (
        generate_manifest_xml(
            quiz_ident,
            meta_ident,
            quiz_data.get(
                "title",
                "CourseCraft Quiz",
            ),
            media_files=media_files,
        )
    )

    # -----------------------------------------------------
    # BUILD TEMPORARY PACKAGE
    # -----------------------------------------------------

    with tempfile.TemporaryDirectory() as temp_dir:

        # -------------------------------------------------
        # QUIZ DIRECTORY
        # -------------------------------------------------

        quiz_dir = os.path.join(
            temp_dir,
            quiz_ident,
        )

        os.makedirs(
            quiz_dir,
            exist_ok=True,
        )

        # -------------------------------------------------
        # NON-CC DIRECTORY
        # -------------------------------------------------

        non_cc_dir = os.path.join(
            temp_dir,
            "non_cc_assessments",
        )

        os.makedirs(
            non_cc_dir,
            exist_ok=True,
        )

        # -------------------------------------------------
        # ASSESSMENT XML FILE
        # -------------------------------------------------

        assessment_path = os.path.join(
            quiz_dir,
            f"{quiz_ident}.xml",
        )

        with open(
            assessment_path,
            "w",
            encoding="utf-8",
        ) as file:

            file.write(
                assessment_xml
            )

        # -------------------------------------------------
        # ASSESSMENT META FILE
        # -------------------------------------------------

        meta_path = os.path.join(
            quiz_dir,
            "assessment_meta.xml",
        )

        with open(
            meta_path,
            "w",
            encoding="utf-8",
        ) as file:

            file.write(
                assessment_meta_xml
            )

        # -------------------------------------------------
        # MANIFEST FILE
        # -------------------------------------------------

        manifest_path = os.path.join(
            temp_dir,
            "imsmanifest.xml",
        )

        with open(
            manifest_path,
            "w",
            encoding="utf-8",
        ) as file:

            file.write(
                manifest_xml
            )

        # -------------------------------------------------
        # ZIP PACKAGE
        # -------------------------------------------------

        with zipfile.ZipFile(
            output_path,
            "w",
            zipfile.ZIP_DEFLATED,
        ) as package:

            # ---------------------------------------------
            # MANIFEST
            # ---------------------------------------------

            package.write(
                manifest_path,
                "imsmanifest.xml",
            )

            # ---------------------------------------------
            # ASSESSMENT
            # ---------------------------------------------

            package.write(
                assessment_path,
                (
                    f"{quiz_ident}/"
                    f"{quiz_ident}.xml"
                ),
            )

            # ---------------------------------------------
            # ASSESSMENT META
            # ---------------------------------------------

            package.write(
                meta_path,
                (
                    f"{quiz_ident}/"
                    "assessment_meta.xml"
                ),
            )

            # ---------------------------------------------
            # UPLOADED MEDIA
            # ---------------------------------------------

            if media_files:

                package.writestr(
                    "Uploaded Media/",
                    "",
                )

            for media in media_files:

                package_path = media.get(
                    "package_path"
                )

                data = media.get(
                    "bytes"
                )

                if not package_path:
                    raise ValueError(
                        "Registered media is missing "
                        "its package path."
                    )

                if not data:
                    raise ValueError(
                        "Registered media is missing "
                        "binary data: "
                        + str(
                            media.get(
                                "filename",
                                package_path,
                            )
                        )
                    )

                package.writestr(
                    package_path,
                    data,
                )

            # ---------------------------------------------
            # NON-CC DIRECTORY
            # ---------------------------------------------

            package.writestr(
                "non_cc_assessments/",
                "",
            )

    # -----------------------------------------------------
    # RESULT
    # -----------------------------------------------------

    return {
        "output_path": output_path,
        "quiz_ident": quiz_ident,
        "meta_ident": meta_ident,
        "media": len(
            media_files
        ),
        "media_paths": [
            media["package_path"]
            for media in media_files
        ],
        "stimuli": len(
            stimuli
        ),
        "questions": len(
            quiz_data.get(
                "questions",
                [],
            )
        ),
    }