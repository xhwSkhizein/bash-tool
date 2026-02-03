"""File loader for uploading files to sandbox."""

from __future__ import annotations

import fnmatch
import os
from dataclasses import dataclass
from pathlib import Path
from typing import AsyncIterator

from python_bash_tool.types import UploadDirectorySpec


@dataclass
class FileEntry:
    """A file entry with path and content."""

    path: str
    content: bytes


def _should_ignore(path: Path) -> bool:
    """Check if a path should be ignored (gitignore-like).

    Checks both the path itself and any parent directories.
    """
    ignore_patterns = {
        ".git",
        ".gitignore",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".venv",
        "venv",
        ".env",
        ".idea",
        ".vscode",
        "*.pyc",
        "*.pyo",
        ".DS_Store",
        "*.swp",
        "*.swo",
        "*~",
    }

    # Check the path itself
    name = path.name
    for pattern in ignore_patterns:
        if fnmatch.fnmatch(name, pattern):
            return True

    # Check parent directories
    for parent in path.parents:
        parent_name = parent.name
        for pattern in ignore_patterns:
            if fnmatch.fnmatch(parent_name, pattern):
                return True

    return False


def list_paths(
    files: dict[str, str] | None = None,
    upload_directory: UploadDirectorySpec | None = None,
) -> list[str]:
    """List all file paths from files dict and upload_directory.

    Inline files take precedence over upload_directory for the same path.

    Args:
        files: Inline files as {relative_path: content}.
        upload_directory: Directory to upload from disk.

    Returns:
        List of relative file paths.
    """
    paths: set[str] = set()

    # Add inline files first
    if files:
        paths.update(files.keys())

    # Add files from upload_directory
    if upload_directory:
        source_path = Path(upload_directory.source).resolve()
        if source_path.exists() and source_path.is_dir():
            pattern = upload_directory.include

            # Handle glob pattern
            if pattern == "**/*":
                # Recursive all files
                for p in source_path.rglob("*"):
                    if p.is_file() and not _should_ignore(p):
                        rel_path = p.relative_to(source_path).as_posix()
                        paths.add(rel_path)
            elif "*" in pattern or "?" in pattern:
                # Use glob pattern
                for p in source_path.glob(pattern):
                    if p.is_file() and not _should_ignore(p):
                        rel_path = p.relative_to(source_path).as_posix()
                        paths.add(rel_path)
            else:
                # Single file or directory
                target = source_path / pattern
                if target.is_file():
                    paths.add(target.name)
                elif target.is_dir():
                    for p in target.rglob("*"):
                        if p.is_file() and not _should_ignore(p):
                            rel_path = p.relative_to(source_path).as_posix()
                            paths.add(rel_path)

    return sorted(paths)


async def iter_files(
    files: dict[str, str] | None = None,
    upload_directory: UploadDirectorySpec | None = None,
) -> AsyncIterator[FileEntry]:
    """Iterate over files from files dict and upload_directory.

    Inline files take precedence over upload_directory.

    Args:
        files: Inline files as {relative_path: content}.
        upload_directory: Directory to upload from disk.

    Yields:
        FileEntry with path and content.
    """
    inline_paths = set(files.keys()) if files else set()

    # First yield inline files
    if files:
        for path, content in files.items():
            yield FileEntry(
                path=path,
                content=content.encode("utf-8") if isinstance(content, str) else content,
            )

    # Then yield files from upload_directory (excluding inline overrides)
    if upload_directory:
        source_path = Path(upload_directory.source).resolve()
        if source_path.exists() and source_path.is_dir():
            pattern = upload_directory.include

            file_paths: list[Path] = []

            # Collect matching files
            if pattern == "**/*":
                for p in source_path.rglob("*"):
                    if p.is_file() and not _should_ignore(p):
                        file_paths.append(p)
            elif "*" in pattern or "?" in pattern:
                for p in source_path.glob(pattern):
                    if p.is_file() and not _should_ignore(p):
                        file_paths.append(p)
            else:
                target = source_path / pattern
                if target.is_file():
                    file_paths.append(target)
                elif target.is_dir():
                    for p in target.rglob("*"):
                        if p.is_file() and not _should_ignore(p):
                            file_paths.append(p)

            # Yield files not overridden by inline files
            for p in file_paths:
                rel_path = p.relative_to(source_path).as_posix()
                if rel_path not in inline_paths:
                    content = p.read_bytes()
                    yield FileEntry(path=rel_path, content=content)
