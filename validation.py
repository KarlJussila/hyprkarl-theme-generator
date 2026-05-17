from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import List

from generate import PALETTES_DIR, GenerationError, generate


@dataclass
class ValidationIssue:
    palette: str
    relative_path: str
    message: str


def iter_palette_names(palettes_dir: Path = PALETTES_DIR) -> List[str]:
    return sorted(
        path.name
        for path in palettes_dir.iterdir()
        if path.is_dir() and (path / "palette.yaml").exists()
    )


def validate_palette(palette_name: str) -> List[ValidationIssue]:
    issues: List[ValidationIssue] = []

    with TemporaryDirectory(prefix=f"validate-{palette_name}-") as temp_dir:
        try:
            generate(palette_name, Path(temp_dir) / palette_name)
        except GenerationError as exc:
            issues.append(
                ValidationIssue(
                    palette=palette_name,
                    relative_path="*",
                    message=str(exc),
                )
            )

    return issues


def validate_repository() -> List[ValidationIssue]:
    issues: List[ValidationIssue] = []
    for palette_name in iter_palette_names():
        issues.extend(validate_palette(palette_name))
    return issues
