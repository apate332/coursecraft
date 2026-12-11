from pathlib import Path
from zipfile import (
    ZIP_DEFLATED,
    ZipFile,
)
import tempfile

from lxml import etree


WORD_NS = (
    "http://schemas.openxmlformats.org/"
    "wordprocessingml/2006/main"
)

NS = {
    "w": WORD_NS,
}

W = "{" + WORD_NS + "}"


def prepare_docx_for_libreoffice(
    source_path,
    output_path,
):
    """
    Create a temporary LibreOffice rendering copy of a
    DOCX.

    Paragraphs containing grouped Word drawings are
    protected from page splitting.

    The original DOCX is never modified.

    Returns diagnostic information describing the
    paragraphs that were protected.
    """

    source = Path(
        source_path
    ).resolve()

    output = Path(
        output_path
    ).resolve()

    if not source.exists():

        raise FileNotFoundError(
            f"DOCX does not exist: {source}"
        )

    output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    protected = []

    with tempfile.TemporaryDirectory() as temp_dir:

        temp_dir = Path(
            temp_dir
        )

        with ZipFile(source) as archive:

            archive.extractall(
                temp_dir
            )

        document_path = (
            temp_dir
            / "word"
            / "document.xml"
        )

        tree = etree.parse(
            str(document_path)
        )

        root = tree.getroot()

        paragraphs = root.xpath(
            ".//w:body//w:p",
            namespaces=NS,
        )

        for index, paragraph in enumerate(
            paragraphs
        ):

            # -----------------------------------------
            # GROUPED DRAWING DETECTION
            # -----------------------------------------
            #
            # Ordinary pictures also use w:drawing.
            # Only protect drawings containing Word
            # Processing Group DrawingML.

            grouped = paragraph.xpath(
                ".//*[local-name()='wgp']"
            )

            if not grouped:
                continue

            ppr = paragraph.find(
                "w:pPr",
                namespaces=NS,
            )

            if ppr is None:

                ppr = etree.Element(
                    W + "pPr"
                )

                paragraph.insert(
                    0,
                    ppr,
                )

            added = []

            for name in (
                "keepLines",
                "pageBreakBefore",
            ):

                existing = ppr.find(
                    "w:" + name,
                    namespaces=NS,
                )

                if existing is not None:
                    continue

                ppr.append(
                    etree.Element(
                        W + name
                    )
                )

                added.append(
                    name
                )

            text = "".join(
                paragraph.xpath(
                    ".//w:t/text()",
                    namespaces=NS,
                )
            ).strip()

            protected.append(
                {
                    "paragraph_index": index,
                    "text": text[:120],
                    "properties_added": added,
                }
            )

        tree.write(
            str(document_path),
            xml_declaration=True,
            encoding="UTF-8",
            standalone=True,
        )

        with ZipFile(
            output,
            "w",
            ZIP_DEFLATED,
        ) as archive:

            for path in temp_dir.rglob(
                "*"
            ):

                if not path.is_file():
                    continue

                archive.write(
                    path,
                    path.relative_to(
                        temp_dir
                    ),
                )

    return {
        "output_path": output,
        "protected_count": len(
            protected
        ),
        "protected": protected,
    }


# =========================================================
# SELECTIVE GROUPED-DRAWING PROTECTION
# =========================================================

def prepare_selected_grouped_drawings(
    source_path,
    output_path,
    grouped_assets,
    protect_asset_ids,
):
    """
    Create a LibreOffice rendering copy with page-break
    protection applied only to selected grouped drawings.

    Mapping rule:

        canonical grouped assets in source order
                    ↕
        grouped-drawing XML paragraphs in source order

    The mapping is accepted only when both counts match.

    The original DOCX is never modified.
    """

    source = Path(
        source_path
    ).resolve()

    output = Path(
        output_path
    ).resolve()

    protect_asset_ids = {
        str(asset_id)
        for asset_id in (
            protect_asset_ids
            or set()
        )
    }

    canonical_grouped = [
        asset
        for asset in grouped_assets
        if asset.get(
            "visual_type"
        )
        == "grouped_drawing"
    ]

    canonical_grouped.sort(
        key=lambda asset: (
            asset.get(
                "source_index"
            )
            if asset.get(
                "source_index"
            )
            is not None
            else float("inf")
        )
    )

    output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    protected = []

    with tempfile.TemporaryDirectory() as temp_dir:

        temp_dir = Path(
            temp_dir
        )

        with ZipFile(source) as archive:

            archive.extractall(
                temp_dir
            )

        document_path = (
            temp_dir
            / "word"
            / "document.xml"
        )

        tree = etree.parse(
            str(document_path)
        )

        root = tree.getroot()

        paragraphs = root.xpath(
            ".//w:body//w:p",
            namespaces=NS,
        )

        grouped_paragraphs = []

        for paragraph_index, paragraph in enumerate(
            paragraphs
        ):

            grouped = paragraph.xpath(
                ".//*[local-name()='wgp']"
            )

            if not grouped:
                continue

            grouped_paragraphs.append(
                (
                    paragraph_index,
                    paragraph,
                )
            )

        if (
            len(grouped_paragraphs)
            != len(canonical_grouped)
        ):

            raise ValueError(
                "Grouped-drawing source mapping is "
                "ambiguous: canonical assets="
                f"{len(canonical_grouped)}, "
                "XML paragraphs="
                f"{len(grouped_paragraphs)}."
            )

        mapping = {}

        for asset, (
            paragraph_index,
            paragraph,
        ) in zip(
            canonical_grouped,
            grouped_paragraphs,
        ):

            asset_id = str(
                asset.get("id")
                or ""
            )

            mapping[
                asset_id
            ] = paragraph_index

            if (
                asset_id
                not in protect_asset_ids
            ):
                continue

            ppr = paragraph.find(
                "w:pPr",
                namespaces=NS,
            )

            if ppr is None:

                ppr = etree.Element(
                    W + "pPr"
                )

                paragraph.insert(
                    0,
                    ppr,
                )

            # keepLines is harmless and documents intent.
            if (
                ppr.find(
                    "w:keepLines",
                    namespaces=NS,
                )
                is None
            ):

                ppr.append(
                    etree.Element(
                        W + "keepLines"
                    )
                )

            # This is the property that prevented the
            # grouped visual from being split by
            # LibreOffice.
            if (
                ppr.find(
                    "w:pageBreakBefore",
                    namespaces=NS,
                )
                is None
            ):

                ppr.append(
                    etree.Element(
                        W + "pageBreakBefore"
                    )
                )

            protected.append(
                {
                    "asset_id": asset_id,
                    "source_index": asset.get(
                        "source_index"
                    ),
                    "paragraph_index": (
                        paragraph_index
                    ),
                }
            )

        missing = (
            protect_asset_ids
            - set(mapping)
        )

        if missing:

            raise ValueError(
                "Requested grouped assets were not "
                "found in the DOCX mapping: "
                + ", ".join(
                    sorted(missing)
                )
            )

        tree.write(
            str(document_path),
            xml_declaration=True,
            encoding="UTF-8",
            standalone=True,
        )

        with ZipFile(
            output,
            "w",
            ZIP_DEFLATED,
        ) as archive:

            for path in temp_dir.rglob(
                "*"
            ):

                if not path.is_file():
                    continue

                archive.write(
                    path,
                    path.relative_to(
                        temp_dir
                    ),
                )

    return {
        "output_path": output,
        "protected_count": len(
            protected
        ),
        "protected": protected,
        "mapping": mapping,
    }
