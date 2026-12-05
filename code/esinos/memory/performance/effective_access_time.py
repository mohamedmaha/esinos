
"""Effective access time and memory performance analysis for ESINOS.

This module implements a simplified mathematical model for evaluating
the performance of paged memory with and without a TLB.

The model considers three mutually exclusive access outcomes:

    1. TLB hit.
    2. TLB miss with a resident page.
    3. TLB miss with a page fault.

Model assumptions:
    - A single-level page table.
    - Sequential TLB lookup and memory access.
    - Identical memory access latency for data and page table entries.
    - A coherent TLB containing only valid resident page mappings.
    - An additional configurable penalty for page fault handling.

All probabilities are expressed as fractions between 0 and 1.
All latency values are expressed in nanoseconds.
"""

# ============================================================
# IMPORTS
# ============================================================

from dataclasses import dataclass
from math import isfinite


# ============================================================
# NUMERIC VALIDATION
# ============================================================


def _validate_number(name: str, value: int | float) -> float:
    """Validate and normalize a finite numeric parameter.

    Integer and floating-point values are accepted.
    Boolean values, NaN, infinity, and values that cannot be
    represented as finite floats are rejected.
    """
    if type(value) not in (int, float):
        raise TypeError(f"{name} must be a number")

    # Extremely large integers may overflow during conversion.
    try:
        value = float(value)
    except OverflowError as error:
        raise ValueError(f"{name} must be finite") from error

    if not isfinite(value):
        raise ValueError(f"{name} must be finite")

    return value


# ============================================================
# EFFECTIVE ACCESS TIME MODEL
# ============================================================


@dataclass(frozen=True, slots=True)
class EATResult:
    """Represent an immutable effective access time calculation.

    Attributes:
        tlb_hit_rate:
            Probability of finding a translation in the TLB.

        memory_access_ns:
            Time required for one main memory access.

        tlb_lookup_ns:
            Time required to consult the TLB.

        page_fault_rate:
            Probability of a page fault over all memory accesses.

        page_fault_penalty_ns:
            Additional latency introduced by page fault handling.

    Rates are expressed as fractions, not percentages.
    All latency values are expressed in nanoseconds.
    """

    tlb_hit_rate: float
    memory_access_ns: float
    tlb_lookup_ns: float

    page_fault_rate: float = 0.0
    page_fault_penalty_ns: float = 0.0

    # ========================================================
    # 1. PARAMETER VALIDATION
    # ========================================================

    def __post_init__(self) -> None:
        """Normalize numeric parameters and validate model invariants."""

        # Validate and normalize all numeric fields consistently.
        fields = (
            "tlb_hit_rate",
            "memory_access_ns",
            "tlb_lookup_ns",
            "page_fault_rate",
            "page_fault_penalty_ns",
        )

        for name in fields:
            value = _validate_number(name, getattr(self, name))

            # Normalize values during initialization despite the
            # frozen dataclass configuration.
            object.__setattr__(self, name, value)

        # ----------------------------------------------------
        # Probability validation
        # ----------------------------------------------------

        if not 0 <= self.tlb_hit_rate <= 1:
            raise ValueError(
                "tlb_hit_rate must be between 0 and 1"
            )

        if not 0 <= self.page_fault_rate <= 1:
            raise ValueError(
                "page_fault_rate must be between 0 and 1"
            )

        # TLB hits and page faults are mutually exclusive.
        # Their combined probability cannot exceed one.
        if self.tlb_hit_rate + self.page_fault_rate > 1:
            raise ValueError(
                "hit rate and fault rate cannot exceed 1"
            )

        # ----------------------------------------------------
        # Latency validation
        # ----------------------------------------------------

        if self.memory_access_ns <= 0:
            raise ValueError("memory_access_ns must be positive")

        if self.tlb_lookup_ns < 0:
            raise ValueError("tlb_lookup_ns cannot be negative")

        if self.page_fault_penalty_ns < 0:
            raise ValueError(
                "page_fault_penalty_ns cannot be negative"
            )

        # Individually finite values may still overflow when
        # combined into a complete memory access cost.
        if not isfinite(self.page_fault_cost_ns):
            raise ValueError("combined latency must be finite")

    # ========================================================
    # 2. ACCESS PROBABILITIES
    # ========================================================

    @property
    def tlb_miss_rate(self) -> float:
        """Return the probability of a TLB miss.

        Formula:
            miss rate = 1 - hit rate

        This includes both resident page misses and page faults.
        """
        return 1 - self.tlb_hit_rate

    @property
    def resident_page_miss_rate(self) -> float:
        """Return the probability of a miss with a resident page.

        Formula:
            resident miss rate = 1 - (hit rate + fault rate)

        The requested page is present in physical memory, but its
        translation must be obtained from the page table.
        """
        return 1 - (self.tlb_hit_rate + self.page_fault_rate)

    # ========================================================
    # 3. INDIVIDUAL ACCESS COSTS
    # ========================================================

    @property
    def tlb_hit_cost_ns(self) -> float:
        """Return the latency of a successful TLB lookup.

        Cost:
            TLB lookup + one memory access
        """
        return self.tlb_lookup_ns + self.memory_access_ns

    @property
    def tlb_miss_cost_ns(self) -> float:
        """Return the latency of a TLB miss with a resident page.

        Cost:
            TLB lookup + page table access + data access
        """
        return self.tlb_lookup_ns + 2 * self.memory_access_ns

    @property
    def page_fault_cost_ns(self) -> float:
        """Return the total modeled latency of a page fault.

        Cost:
            Resident TLB miss cost + additional page fault penalty
        """
        return self.tlb_miss_cost_ns + self.page_fault_penalty_ns

    # ========================================================
    # 4. AVERAGE MEMORY ACCESS COSTS
    # ========================================================

    @property
    def average_fault_penalty_ns(self) -> float:
        """Return the expected page fault overhead per memory access.

        Formula:
            average penalty = fault probability * fault penalty
        """
        return self.page_fault_rate * self.page_fault_penalty_ns

    @property
    def eat_with_tlb_ns(self) -> float:
        """Return the effective access time when using a TLB.

        Formula:
            EAT = t + (2 - h) * m + p * F

        Where:
            t = TLB lookup latency
            h = TLB hit probability
            m = memory access latency
            p = page fault probability
            F = additional page fault penalty
        """
        return (
            self.tlb_lookup_ns
            + (2 - self.tlb_hit_rate) * self.memory_access_ns
            + self.average_fault_penalty_ns
        )

    @property
    def eat_without_tlb_ns(self) -> float:
        """Return the effective access time without a TLB.

        Formula:
            EAT = 2 * m + p * F

        Every access requires a page table lookup and a data access.
        The page fault probability and penalty remain unchanged
        for a fair comparison under the same workload.
        """
        return 2 * self.memory_access_ns + self.average_fault_penalty_ns

    # ========================================================
    # 5. PERFORMANCE INDICATORS
    # ========================================================

    @property
    def saved_time_ns(self) -> float:
        """Return the average latency saved by using the TLB.

        Formula:
            saved time = h * m - t

        The direct expression avoids subtracting two potentially
        large EAT values, reducing numerical cancellation.

        A negative result means the TLB increases access latency.
        """
        return (
            self.tlb_hit_rate * self.memory_access_ns
            - self.tlb_lookup_ns
        )

    @property
    def latency_reduction(self) -> float:
        """Return the percentage reduction in average access latency.

        The baseline is the effective access time without a TLB.
        A negative percentage represents a performance degradation.
        """
        return self.saved_time_ns / self.eat_without_tlb_ns * 100

    @property
    def speedup(self) -> float:
        """Return the performance ratio between both memory models.

        Interpretation:
            speedup > 1: TLB improves performance.
            speedup = 1: No performance difference.
            speedup < 1: TLB reduces performance.

        The ratio compares average access latencies under the
        same workload and page fault conditions.
        """
        return self.eat_without_tlb_ns / self.eat_with_tlb_ns

    @property
    def is_beneficial(self) -> bool:
        """Return whether the TLB provides a positive latency gain."""
        return self.saved_time_ns > 0


# ============================================================
# PUBLIC EAT CALCULATOR
# ============================================================


def calculate_eat(
    *,
    tlb_hit_rate: float,
    memory_access_ns: float,
    tlb_lookup_ns: float,
    page_fault_rate: float = 0.0,
    page_fault_penalty_ns: float = 0.0,
) -> EATResult:
    """Calculate effective memory access times and performance metrics.

    Args:
        tlb_hit_rate: Probability of a successful TLB lookup.
        memory_access_ns: Main memory access latency.
        tlb_lookup_ns: TLB lookup latency.
        page_fault_rate: Probability of a page fault.
        page_fault_penalty_ns: Additional page fault handling latency.

    Returns:
        A validated immutable EATResult containing the calculated
        access costs and performance indicators.

    All latency parameters are expressed in nanoseconds.
    """

    # Delegate normalization, validation, and mathematical
    # calculations to the EATResult model.
    return EATResult(
        tlb_hit_rate=tlb_hit_rate,
        memory_access_ns=memory_access_ns,
        tlb_lookup_ns=tlb_lookup_ns,
        page_fault_rate=page_fault_rate,
        page_fault_penalty_ns=page_fault_penalty_ns,
    )
