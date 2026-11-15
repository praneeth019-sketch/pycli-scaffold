from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class ListFilesInput:
    limit: int = 10
    directory: str
    threshold: float = 0.5
    scale: float = 2.0
    recursive: bool = False
    label: str | None = None


@dataclass(frozen=True, kw_only=True)
class CopyAllInput:
    pass
