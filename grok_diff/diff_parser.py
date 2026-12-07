"""Unified git diff parser and size-bounded chunker."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class DiffFile:
    """Represents one changed file extracted from a unified diff."""

    path: str
    patch: str
    additions: int = 0
    deletions: int = 0
    hunks: list[str] = field(default_factory=list)


def parse_unified_diff(diff_text: str) -> list[DiffFile]:
    """Split a unified ``git diff`` string into per-file :class:`DiffFile` items."""
    if not diff_text.strip():
        return []

    files: list[DiffFile] = []
    current_lines: list[str] = []
    current_path: str | None = None

    def flush() -> None:
        if not current_lines:
            return
        path = current_path or "unknown"
        additions = sum(
            1
            for line in current_lines
            if line.startswith("+") and not line.startswith("+++")
        )
        deletions = sum(
            1
            for line in current_lines
            if line.startswith("-") and not line.startswith("---")
        )
        hunks = [line for line in current_lines if line.startswith("@@")]
        files.append(
            DiffFile(
                path=path,
                patch="\n".join(current_lines),
                additions=additions,
                deletions=deletions,
                hunks=hunks,
            )
        )

    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            flush()
            current_lines = [line]
            parts = line.split()
            if len(parts) >= 4 and parts[3].startswith("b/"):
                current_path = parts[3][2:]
            else:
                current_path = parts[-1] if parts else "unknown"
            continue

        if not current_lines:
            current_lines = [line]
        else:
            current_lines.append(line)

        if line.startswith("+++ b/"):
            current_path = line[len("+++ b/") :].strip()

    flush()
    return files


def chunk_diffs(files: list[DiffFile], max_chars: int = 12000) -> list[list[DiffFile]]:
    """Group :class:`DiffFile` entries into chunks under ``max_chars`` characters."""
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")

    batches: list[list[DiffFile]] = []
    current_batch: list[DiffFile] = []
    current_size = 0

    for item in files:
        item_size = len(item.patch)
        if current_batch and current_size + item_size > max_chars:
            batches.append(current_batch)
            current_batch = []
            current_size = 0

        if item_size > max_chars:
            truncated = DiffFile(
                path=item.path,
                patch=item.patch[:max_chars] + "\n... [truncated for review]",
                additions=item.additions,
                deletions=item.deletions,
                hunks=item.hunks,
            )
            batches.append([truncated])
            continue

        current_batch.append(item)
        current_size += item_size

    if current_batch:
        batches.append(current_batch)
    return batches
