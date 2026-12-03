
from dataclasses import dataclass
from math import isfinite


def _validate_number(name, value):

    if type(value) not in (int, float):
        raise TypeError(
            f"{name} must be a number"
        )

    try:
        value = float(value)

    except OverflowError as error:
        raise ValueError(
            f"{name} must be finite"
        ) from error

    if not isfinite(value):
        raise ValueError(
            f"{name} must be finite"
        )

    return value


@dataclass(frozen=True, slots=True)
class EATResult:
    """
    Represent an Effective Access Time calculation.

    Rates are expressed as probabilities from 0 to 1.
    All latencies are expressed in nanoseconds.
    """

    tlb_hit_rate: float
    memory_access_ns: float
    tlb_lookup_ns: float

    page_fault_rate: float = 0.0
    page_fault_penalty_ns: float = 0.0

    def __post_init__(self) -> None:

        fields = (
            "tlb_hit_rate",
            "memory_access_ns",
            "tlb_lookup_ns",
            "page_fault_rate",
            "page_fault_penalty_ns",
        )

        for name in fields:

            value = _validate_number(
                name,
                getattr(self, name),
            )

            object.__setattr__(
                self,
                name,
                value,
            )

        if not 0 <= self.tlb_hit_rate <= 1:
            raise ValueError(
                "tlb_hit_rate must be between 0 and 1"
            )

        if not 0 <= self.page_fault_rate <= 1:
            raise ValueError(
                "page_fault_rate must be between 0 and 1"
            )

        if (
            self.tlb_hit_rate
            + self.page_fault_rate
            > 1
        ):
            raise ValueError(
                "hit rate and fault rate cannot exceed 1"
            )

        if self.memory_access_ns <= 0:
            raise ValueError(
                "memory_access_ns must be positive"
            )

        if self.tlb_lookup_ns < 0:
            raise ValueError(
                "tlb_lookup_ns cannot be negative"
            )

        if self.page_fault_penalty_ns < 0:
            raise ValueError(
                "page_fault_penalty_ns cannot be negative"
            )

        if not isfinite(self.page_fault_cost_ns):
            raise ValueError(
                "combined latency must be finite"
            )

    # ==========================================
    # ACCESS PROBABILITIES
    # ==========================================

    @property
    def tlb_miss_rate(self) -> float:

        return 1 - self.tlb_hit_rate

    @property
    def resident_page_miss_rate(self) -> float:

        return 1 - (
            self.tlb_hit_rate
            + self.page_fault_rate
        )

    # ==========================================
    # INDIVIDUAL ACCESS COSTS
    # ==========================================

    @property
    def tlb_hit_cost_ns(self) -> float:

        return (
            self.tlb_lookup_ns
            + self.memory_access_ns
        )

    @property
    def tlb_miss_cost_ns(self) -> float:

        return (
            self.tlb_lookup_ns
            + 2 * self.memory_access_ns
        )

    @property
    def page_fault_cost_ns(self) -> float:

        return (
            self.tlb_miss_cost_ns
            + self.page_fault_penalty_ns
        )

    # ==========================================
    # AVERAGE COSTS
    # ==========================================

    @property
    def average_fault_penalty_ns(self) -> float:

        return (
            self.page_fault_rate
            * self.page_fault_penalty_ns
        )

    @property
    def eat_with_tlb_ns(self) -> float:

        return (
            self.tlb_lookup_ns
            + (2 - self.tlb_hit_rate)
            * self.memory_access_ns
            + self.average_fault_penalty_ns
        )

    @property
    def eat_without_tlb_ns(self) -> float:

        return (
            2 * self.memory_access_ns
            + self.average_fault_penalty_ns
        )

    # ==========================================
    # PERFORMANCE INDICATORS
    # ==========================================

    @property
    def saved_time_ns(self) -> float:
        """Calculate latency gain without cancellation."""

        return (
            self.tlb_hit_rate
            * self.memory_access_ns
            - self.tlb_lookup_ns
        )

    @property
    def latency_reduction(self) -> float:

        return (
            self.saved_time_ns
            / self.eat_without_tlb_ns
            * 100
        )

    @property
    def speedup(self) -> float:

        return (
            self.eat_without_tlb_ns
            / self.eat_with_tlb_ns
        )

    @property
    def is_beneficial(self) -> bool:

        return self.saved_time_ns > 0


def calculate_eat(
    *,
    tlb_hit_rate: float,
    memory_access_ns: float,
    tlb_lookup_ns: float,
    page_fault_rate: float = 0.0,
    page_fault_penalty_ns: float = 0.0,
) -> EATResult:
    """Calculate effective memory access times."""

    return EATResult(
        tlb_hit_rate=tlb_hit_rate,
        memory_access_ns=memory_access_ns,
        tlb_lookup_ns=tlb_lookup_ns,
        page_fault_rate=page_fault_rate,
        page_fault_penalty_ns=page_fault_penalty_ns,
    )
