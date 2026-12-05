
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PageReplacementStep:
    """Represent one page access."""

    step_number: int
    page: int
    frame_number: int
    frames: tuple[int | None, ...]
    hit: bool
    evicted_page: int | None = None

    @property
    def page_fault(self) -> bool:
        return not self.hit


@dataclass(frozen=True, slots=True)
class PageReplacementResult:
    """Represent a complete page replacement simulation."""

    algorithm: str
    frame_count: int
    steps: tuple[PageReplacementStep, ...]

    @property
    def total_references(self) -> int:
        return len(self.steps)

    @property
    def page_hits(self) -> int:
        return sum(
            step.hit for step in self.steps
        )

    @property
    def page_faults(self) -> int:
        return (
            self.total_references - self.page_hits
        )

    @property
    def replacements(self) -> int:
        return sum(
            step.evicted_page is not None
            for step in self.steps
        )

    @property
    def hit_rate(self) -> float:
        if self.total_references == 0:
            return 0.0

        return (
            self.page_hits
            / self.total_references
            * 100
        )

    @property
    def fault_rate(self) -> float:
        if self.total_references == 0:
            return 0.0

        return (
            self.page_faults
            / self.total_references
            * 100
        )

    @property
    def final_frames(self) -> tuple[int | None, ...]:
        if not self.steps:
            return (None,) * self.frame_count

        return self.steps[-1].frames
