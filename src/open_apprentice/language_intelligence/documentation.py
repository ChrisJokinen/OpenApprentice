"""Official source registry, bounded retrieval, and metadata-only cache."""

from __future__ import annotations

import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import replace
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Protocol
from xml.etree import ElementTree

from open_apprentice.environment import atomic_write, safe_child
from open_apprentice.language_intelligence.models import (
    Authority,
    DocumentationSource,
    RetrievalStatus,
    RetrievedSource,
    SourceCategory,
)

MAX_DOCUMENT_BYTES = 1_048_576
MAX_EXCERPT_CHARACTERS = 4_000
ALLOWED_CONTENT_TYPES = {
    "application/json",
    "application/ld+json",
    "application/markdown",
    "application/xml",
    "text/html",
    "text/markdown",
    "text/plain",
    "text/xml",
}


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def go_documentation_sources() -> tuple[DocumentationSource, ...]:
    """Return registered official Go sources; no network request is made."""
    verified_at = utc_now()
    restriction = (
        "License terms for retrieved material are not asserted; retain "
        "references and brief excerpts only."
    )
    definitions = (
        (
            "go_language_specification",
            SourceCategory.SPECIFICATION,
            "The Go Programming Language Specification",
            "https://go.dev/ref/spec",
        ),
        (
            "go_documentation",
            SourceCategory.DOCUMENTATION,
            "The Go Programming Language Documentation",
            "https://go.dev/doc/",
        ),
        (
            "go_standard_library",
            SourceCategory.STANDARD_LIBRARY,
            "Go Standard Library",
            "https://pkg.go.dev/std",
        ),
        (
            "go_release_notes",
            SourceCategory.RELEASE_NOTES,
            "Go Release History",
            "https://go.dev/doc/devel/release",
        ),
        (
            "go_command_reference",
            SourceCategory.COMPILER,
            "go command documentation",
            "https://go.dev/cmd/go/",
        ),
    )
    return tuple(
        DocumentationSource(
            source_id=source_id,
            language_id="go",
            category=category,
            publisher="The Go Authors",
            title=title,
            canonical_url=url,
            applicable_versions=(),
            publication_revision=None,
            retrieval_method="https",
            license=None,
            attribution="The Go Authors",
            usage_restrictions=restriction,
            authority=Authority.OFFICIAL,
            last_verified_at=verified_at,
        )
        for source_id, category, title, url in definitions
    )


class DocumentationSourceRegistry:
    """Validate and retain distinct, traceable source records."""

    def __init__(self, sources: tuple[DocumentationSource, ...] = ()) -> None:
        self._sources: dict[str, DocumentationSource] = {}
        for source in sources:
            self.register(source)

    def register(self, source: DocumentationSource) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9_]*", source.source_id):
            raise ValueError("Documentation source IDs must be stable identifiers.")
        parsed = urllib.parse.urlsplit(source.canonical_url)
        if (
            parsed.scheme not in {"https", "http"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise ValueError("Documentation source URL must be a public HTTP(S) URL.")
        if source.authority == Authority.OFFICIAL and not source.publisher.strip():
            raise ValueError(
                "Official documentation sources must identify a publisher."
            )
        if source.source_id in self._sources:
            raise ValueError(f"Duplicate documentation source ID {source.source_id!r}.")
        self._sources[source.source_id] = source

    def for_language(self, language_id: str) -> tuple[DocumentationSource, ...]:
        return tuple(
            self._sources[source_id]
            for source_id in sorted(self._sources)
            if self._sources[source_id].language_id == language_id
        )


class SourceMetadataCache(Protocol):
    def get(self, source_id: str) -> dict[str, object] | None: ...

    def put(self, source_id: str, document: dict[str, object]) -> None: ...


class LocalSourceMetadataCache:
    """Cache validators and provenance only; documentation bodies are not saved."""

    def __init__(self, cache_directory: Path) -> None:
        self.cache_directory = cache_directory

    def get(self, source_id: str) -> dict[str, object] | None:
        path = self._path(source_id)
        if not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            return None
        return (
            data if isinstance(data, dict) and data.get("schema_version") == 1 else None
        )

    def put(self, source_id: str, document: dict[str, object]) -> None:
        self._path(source_id).parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        atomic_write(
            self._path(source_id),
            json.dumps(document, indent=2, ensure_ascii=False) + "\n",
        )

    def invalidate(self, source_id: str) -> None:
        self._path(source_id).unlink(missing_ok=True)

    def _path(self, source_id: str) -> Path:
        if not re.fullmatch(r"[a-z][a-z0-9_]*", source_id):
            raise ValueError("Documentation source IDs must be stable identifiers.")
        return safe_child(self.cache_directory, f"{source_id}.json")


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "noscript"}:
            self.hidden_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"} and self.hidden_depth:
            self.hidden_depth -= 1

    def handle_data(self, data: str) -> None:
        if not self.hidden_depth:
            text = " ".join(data.split())
            if text:
                self.parts.append(text)


class DocumentationRetriever:
    """Fetch bounded public text with conditional requests and provenance."""

    def __init__(
        self,
        cache: SourceMetadataCache,
        *,
        timeout_seconds: float = 10,
        max_bytes: int = MAX_DOCUMENT_BYTES,
    ) -> None:
        if timeout_seconds <= 0 or max_bytes < 1:
            raise ValueError("Retrieval timeout and size limit must be positive.")
        self.cache = cache
        self.timeout_seconds = timeout_seconds
        self.max_bytes = min(max_bytes, MAX_DOCUMENT_BYTES)

    def retrieve(
        self,
        source: DocumentationSource,
        *,
        network: bool = False,
        refresh: bool = False,
    ) -> tuple[RetrievedSource, str | None]:
        previous = self.cache.get(source.source_id)
        if not network and not refresh:
            if previous is not None:
                cached = self._cached_result(source, previous)
                return cached, cached.excerpt
            return self._unavailable(
                source, "No cached source metadata is available in offline mode."
            )
        parsed = urllib.parse.urlsplit(source.canonical_url)
        if parsed.scheme not in {"https", "http"} or not parsed.hostname:
            return self._failure(source, "Only public HTTP(S) sources are supported.")
        if parsed.username is not None or parsed.password is not None:
            return self._failure(source, "Credentials in source URLs are not allowed.")
        headers = {"User-Agent": "OpenApprentice-LanguageDiscovery/1.0"}
        if previous:
            if isinstance(previous.get("etag"), str):
                headers["If-None-Match"] = str(previous["etag"])
            if isinstance(previous.get("last_modified"), str):
                headers["If-Modified-Since"] = str(previous["last_modified"])
        request = urllib.request.Request(source.canonical_url, headers=headers)
        try:
            with urllib.request.urlopen(
                request, timeout=self.timeout_seconds
            ) as response:
                final_url = response.geturl()
                final_parts = urllib.parse.urlsplit(final_url)
                if (
                    final_parts.scheme not in {"https", "http"}
                    or not final_parts.hostname
                    or final_parts.username is not None
                    or final_parts.password is not None
                    or (parsed.scheme == "https" and final_parts.scheme != "https")
                ):
                    return self._failure(
                        source, "Redirect target is not an HTTP(S) URL."
                    )
                content_type = response.headers.get_content_type().lower()
                if content_type not in ALLOWED_CONTENT_TYPES:
                    return self._failure(
                        source,
                        f"Unsupported documentation content type: {content_type}.",
                    )
                declared_length = response.headers.get("Content-Length")
                if declared_length and int(declared_length) > self.max_bytes:
                    return self._failure(
                        source, "Documentation response exceeds the size limit."
                    )
                body = response.read(self.max_bytes + 1)
                if len(body) > self.max_bytes:
                    return self._failure(
                        source, "Documentation response exceeds the size limit."
                    )
                try:
                    content = body.decode("utf-8")
                except UnicodeDecodeError:
                    return self._failure(
                        source, "Documentation response is not valid UTF-8 text."
                    )
                if content_type in {"application/json", "application/ld+json"}:
                    try:
                        json.loads(content)
                    except json.JSONDecodeError:
                        return self._failure(
                            source, "Documentation response contains malformed JSON."
                        )
                if content_type in {"application/xml", "text/xml"}:
                    try:
                        ElementTree.fromstring(content)
                    except ElementTree.ParseError:
                        return self._failure(
                            source, "Documentation response contains malformed XML."
                        )
                if content_type == "text/html":
                    parser = _TextExtractor()
                    parser.feed(content)
                    content = "\n".join(parser.parts)
                content = content[:MAX_EXCERPT_CHARACTERS]
                content_hash = hashlib.sha256(body).hexdigest()
                retrieved_at = utc_now()
                record: dict[str, object] = {
                    "schema_version": 1,
                    "source_id": source.source_id,
                    "canonical_url": final_url,
                    "content_hash": content_hash,
                    "etag": response.headers.get("ETag"),
                    "last_modified": response.headers.get("Last-Modified"),
                    "content_type": content_type,
                    "retrieved_at": retrieved_at,
                    "license": source.license,
                    "attribution": source.attribution,
                    "usage_restrictions": source.usage_restrictions,
                    "excerpt": content,
                }
                self.cache.put(source.source_id, record)
                return (
                    RetrievedSource(
                        source_id=source.source_id,
                        requested_url=source.canonical_url,
                        canonical_url=final_url,
                        title=source.title,
                        publisher=source.publisher,
                        retrieved_at=retrieved_at,
                        applicable_version=None,
                        publication_revision=response.headers.get("Last-Modified"),
                        content_hash=content_hash,
                        retrieval_status=RetrievalStatus.RETRIEVED,
                        license=source.license,
                        attribution=source.attribution,
                        usage_restrictions=source.usage_restrictions,
                        content_type=content_type,
                        excerpt=content,
                    ),
                    content,
                )
        except urllib.error.HTTPError as exc:
            if exc.code == 304 and previous is not None:
                refreshed = {**previous, "last_checked_at": utc_now()}
                self.cache.put(source.source_id, refreshed)
                return (
                    self._cached_result(
                        source, refreshed, status=RetrievalStatus.NOT_MODIFIED
                    ),
                    None,
                )
            return self._failure(
                source, f"Documentation server returned HTTP {exc.code}."
            )
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            return self._failure(source, f"Documentation retrieval failed: {exc}")

    @staticmethod
    def _cached_result(
        source: DocumentationSource,
        record: dict[str, object],
        *,
        status: RetrievalStatus = RetrievalStatus.CACHED,
    ) -> RetrievedSource:
        return RetrievedSource(
            source_id=source.source_id,
            requested_url=source.canonical_url,
            canonical_url=str(record.get("canonical_url") or source.canonical_url),
            title=source.title,
            publisher=source.publisher,
            retrieved_at=str(record.get("retrieved_at") or utc_now()),
            applicable_version=None,
            publication_revision=(
                str(record["last_modified"]) if record.get("last_modified") else None
            ),
            content_hash=str(record["content_hash"])
            if record.get("content_hash")
            else None,
            retrieval_status=status,
            license=source.license,
            attribution=source.attribution,
            usage_restrictions=source.usage_restrictions,
            content_type=str(record["content_type"])
            if record.get("content_type")
            else None,
            excerpt=str(record["excerpt"]) if record.get("excerpt") else None,
        )

    @staticmethod
    def _failure(
        source: DocumentationSource, message: str
    ) -> tuple[RetrievedSource, None]:
        return (
            RetrievedSource(
                source_id=source.source_id,
                requested_url=source.canonical_url,
                canonical_url=source.canonical_url,
                title=source.title,
                publisher=source.publisher,
                retrieved_at=utc_now(),
                applicable_version=None,
                publication_revision=None,
                content_hash=None,
                retrieval_status=RetrievalStatus.FAILED,
                license=source.license,
                attribution=source.attribution,
                usage_restrictions=source.usage_restrictions,
                content_type=None,
                excerpt=None,
                diagnostic=message,
            ),
            None,
        )

    @staticmethod
    def _unavailable(
        source: DocumentationSource, message: str
    ) -> tuple[RetrievedSource, None]:
        result, _ = DocumentationRetriever._failure(source, message)
        return (
            replace(result, retrieval_status=RetrievalStatus.UNAVAILABLE),
            None,
        )
