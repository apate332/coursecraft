import hashlib
import html
import mimetypes
import os
import posixpath
import re
from pathlib import Path


CANVAS_MEDIA_DIR = "Uploaded Media"
CANVAS_FILEBASE = "$IMS-CC-FILEBASE$"


def _safe_filename(filename):
    """
    Convert a source filename into a safe package filename
    while preserving its extension.
    """

    filename = os.path.basename(
        str(filename or "image")
    )

    stem, extension = os.path.splitext(
        filename
    )

    stem = re.sub(
        r"[^A-Za-z0-9._-]+",
        "_",
        stem,
    ).strip("._")

    if not stem:
        stem = "image"

    extension = re.sub(
        r"[^A-Za-z0-9.]",
        "",
        extension,
    ).lower()

    return stem + extension


def _content_hash(data):
    return hashlib.sha256(
        bytes(data)
    ).hexdigest()


def _guess_content_type(
    filename,
    supplied=None,
):
    if supplied:
        return supplied

    guessed, _ = mimetypes.guess_type(
        filename
    )

    return (
        guessed
        or "application/octet-stream"
    )


class MediaRegistry:
    """
    Registry for every binary media asset used by a quiz.

    Important properties:

    - supports any number of images
    - deduplicates identical binary images
    - handles duplicate filenames safely
    - packages only referenced assets
    - generates Canvas IMS-CC paths
    - preserves alt text metadata
    """

    def __init__(self, assets=None):
        self._source_by_id = {}
        self._source_by_filename = {}

        self._packaged_by_hash = {}
        self._packaged_by_source = {}

        self._used_names = set()

        for asset in assets or []:
            self.add_source(asset)

    def add_source(self, asset):
        if not isinstance(asset, dict):
            return

        asset_id = asset.get("id")
        filename = asset.get("filename")

        if asset_id:
            self._source_by_id[
                str(asset_id)
            ] = asset

        if filename:
            self._source_by_filename[
                str(filename)
            ] = asset

    def _find_source(
        self,
        asset_id=None,
        filename=None,
    ):
        if asset_id:
            asset = self._source_by_id.get(
                str(asset_id)
            )

            if asset is not None:
                return asset

        if filename:
            asset = (
                self._source_by_filename.get(
                    str(filename)
                )
            )

            if asset is not None:
                return asset

        return None

    def _unique_name(
        self,
        filename,
        digest,
    ):
        safe = _safe_filename(
            filename
        )

        if safe not in self._used_names:
            self._used_names.add(safe)
            return safe

        stem, extension = os.path.splitext(
            safe
        )

        candidate = (
            f"{stem}_{digest[:10]}"
            f"{extension}"
        )

        counter = 2

        while candidate in self._used_names:
            candidate = (
                f"{stem}_{digest[:10]}"
                f"_{counter}{extension}"
            )
            counter += 1

        self._used_names.add(
            candidate
        )

        return candidate

    def use(
        self,
        *,
        asset_id=None,
        filename=None,
        alt_text=None,
        title=None,
    ):
        """
        Mark a source asset as used by the exported quiz.

        Returns packaged media metadata.
        """

        source = self._find_source(
            asset_id=asset_id,
            filename=filename,
        )

        if source is None:
            raise ValueError(
                "Referenced media asset was not "
                "extracted from the source document: "
                f"{asset_id or filename}"
            )

        data = source.get("bytes")

        if not data:
            raise ValueError(
                "Referenced media asset contains "
                "no binary data: "
                f"{source.get('filename')}"
            )

        data = bytes(data)
        digest = _content_hash(data)

        # Same actual image bytes should only be
        # packaged once even if referenced many times.
        existing = self._packaged_by_hash.get(
            digest
        )

        if existing is not None:
            source_key = (
                str(asset_id or ""),
                str(filename or ""),
            )

            self._packaged_by_source[
                source_key
            ] = existing

            return existing

        source_filename = (
            source.get("filename")
            or filename
            or "image"
        )

        package_filename = (
            self._unique_name(
                source_filename,
                digest,
            )
        )

        package_path = posixpath.join(
            CANVAS_MEDIA_DIR,
            package_filename,
        )

        canvas_url = (
            f"{CANVAS_FILEBASE}/"
            f"{package_path}"
        )

        packaged = {
            "id": source.get(
                "id",
                asset_id,
            ),
            "source_filename": (
                source_filename
            ),
            "filename": (
                package_filename
            ),
            "package_path": (
                package_path
            ),
            "canvas_url": (
                canvas_url
            ),
            "content_type": (
                _guess_content_type(
                    package_filename,
                    source.get(
                        "content_type"
                    ),
                )
            ),
            "alt_text": (
                alt_text
                if alt_text is not None
                else source.get(
                    "alt_text",
                    "",
                )
            ),
            "title": (
                title
                if title is not None
                else source.get(
                    "title",
                    "",
                )
            ),
            "bytes": data,
            "sha256": digest,
        }

        self._packaged_by_hash[
            digest
        ] = packaged

        source_key = (
            str(asset_id or ""),
            str(filename or ""),
        )

        self._packaged_by_source[
            source_key
        ] = packaged

        return packaged

    def use_reference(self, reference):
        if not isinstance(
            reference,
            dict,
        ):
            raise ValueError(
                "Media reference must be a dictionary."
            )

        return self.use(
            asset_id=reference.get("id"),
            filename=reference.get(
                "filename"
            ),
            alt_text=reference.get(
                "alt_text"
            ),
            title=reference.get(
                "title"
            ),
        )

    def files(self):
        return list(
            self._packaged_by_hash.values()
        )

    def package_paths(self):
        return {
            item["package_path"]
            for item in self.files()
        }


def image_html(
    packaged,
    *,
    alt_text=None,
    title=None,
):
    """
    Generate Canvas-compatible image HTML.
    """

    alt = (
        packaged.get("alt_text", "")
        if alt_text is None
        else alt_text
    )

    image_title = (
        packaged.get("title", "")
        if title is None
        else title
    )

    attributes = [
        (
            'src="'
            + html.escape(
                packaged["canvas_url"],
                quote=True,
            )
            + '"'
        ),
        (
            'alt="'
            + html.escape(
                str(alt or ""),
                quote=True,
            )
            + '"'
        ),
    ]

    if image_title:
        attributes.append(
            'title="'
            + html.escape(
                str(image_title),
                quote=True,
            )
            + '"'
        )

    return (
        "<img "
        + " ".join(attributes)
        + " />"
    )


def rewrite_local_images(
    html_text,
    registry,
):
    """
    Rewrite <img src="local-file.png"> references
    into Canvas package URLs.

    This supports text blocks/stimuli containing
    multiple images.
    """

    if not html_text:
        return ""

    pattern = re.compile(
        r'<img\b([^>]*?)\bsrc='
        r'(["\'])(.*?)\2([^>]*)>',
        re.IGNORECASE,
    )

    def replace(match):
        before = match.group(1)
        src = match.group(3)
        after = match.group(4)

        if (
            src.startswith("http://")
            or src.startswith("https://")
            or src.startswith("data:")
            or src.startswith(
                CANVAS_FILEBASE
            )
        ):
            return match.group(0)

        packaged = registry.use(
            filename=src
        )

        return (
            "<img"
            + before
            + 'src="'
            + html.escape(
                packaged["canvas_url"],
                quote=True,
            )
            + '"'
            + after
            + ">"
        )

    return pattern.sub(
        replace,
        html_text,
    )