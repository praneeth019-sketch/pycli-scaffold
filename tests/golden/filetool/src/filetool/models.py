from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class CopyInput:
    src: str
    dst: str
    retries: int = 3
    overwrite: bool = False


@dataclass(frozen=True, kw_only=True)
class ListInput:
    directory: str
