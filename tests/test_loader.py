"""Tests for loader module."""

import os
import tempfile
from pathlib import Path

import pytest

from python_bash_tool.loader import iter_files, list_paths
from python_bash_tool.types import UploadDirectorySpec


class TestListPaths:
    """Tests for list_paths function."""

    def test_inline_files_only(self) -> None:
        files = {"a.txt": "content", "b/c.txt": "nested"}
        paths = list_paths(files=files)
        assert sorted(paths) == ["a.txt", "b/c.txt"]

    def test_empty_inputs(self) -> None:
        paths = list_paths()
        assert paths == []

    def test_upload_directory_basic(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create test files
            Path(tmpdir, "file1.txt").write_text("test")
            Path(tmpdir, "subdir").mkdir()
            Path(tmpdir, "subdir", "file2.txt").write_text("test")

            spec = UploadDirectorySpec(source=tmpdir, include="**/*")
            paths = list_paths(upload_directory=spec)

            assert sorted(paths) == ["file1.txt", "subdir/file2.txt"]

    def test_inline_files_override_upload(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            Path(tmpdir, "override.txt").write_text("from disk")

            spec = UploadDirectorySpec(source=tmpdir, include="**/*")
            # Inline files should override but still appear
            paths = list_paths(
                files={"override.txt": "inline"},
                upload_directory=spec,
            )

            # Should only have one entry (inline takes precedence in the set)
            assert paths == ["override.txt"]

    def test_ignore_patterns(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            Path(tmpdir, "valid.txt").write_text("test")
            Path(tmpdir, "__pycache__").mkdir()
            Path(tmpdir, "__pycache__", "cache.pyc").write_text("test")
            Path(tmpdir, ".git").mkdir()
            Path(tmpdir, ".git", "config").write_text("test")

            spec = UploadDirectorySpec(source=tmpdir, include="**/*")
            paths = list_paths(upload_directory=spec)

            assert paths == ["valid.txt"]


class TestIterFiles:
    """Tests for iter_files function."""

    @pytest.mark.asyncio
    async def test_inline_files(self) -> None:
        files = {"a.txt": "content a", "b.txt": "content b"}

        entries = []
        async for entry in iter_files(files=files):
            entries.append(entry)

        assert len(entries) == 2
        assert all(isinstance(e.content, bytes) for e in entries)

    @pytest.mark.asyncio
    async def test_inline_overrides_upload(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            Path(tmpdir, "override.txt").write_text("from disk")

            files = {"override.txt": "from inline"}
            spec = UploadDirectorySpec(source=tmpdir, include="**/*")

            entries = []
            async for entry in iter_files(files=files, upload_directory=spec):
                entries.append(entry)

            # Should only get inline version
            assert len(entries) == 1
            assert entries[0].content == b"from inline"

    @pytest.mark.asyncio
    async def test_combined_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            Path(tmpdir, "uploaded.txt").write_text("uploaded content")

            files = {"inline.txt": "inline content"}
            spec = UploadDirectorySpec(source=tmpdir, include="**/*")

            entries = []
            async for entry in iter_files(files=files, upload_directory=spec):
                entries.append((entry.path, entry.content.decode()))

            assert sorted(entries) == [
                ("inline.txt", "inline content"),
                ("uploaded.txt", "uploaded content"),
            ]
