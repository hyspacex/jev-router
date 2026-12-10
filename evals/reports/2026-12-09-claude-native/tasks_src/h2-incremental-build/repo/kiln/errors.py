"""Errors raised by kiln."""


class KilnError(Exception):
    """Base class."""


class KilnfileError(KilnError):
    """The Kilnfile is malformed."""


class CycleError(KilnError):
    def __init__(self, cycle: list[str]) -> None:
        super().__init__("dependency cycle: " + " -> ".join(cycle))
        self.cycle = cycle


class MissingInputError(KilnError):
    def __init__(self, target: str, path: str) -> None:
        super().__init__(f"{target}: input {path} does not exist")
        self.target = target
        self.path = path


class BuildError(KilnError):
    def __init__(self, target: str, message: str) -> None:
        super().__init__(f"{target} failed: {message}")
        self.target = target
