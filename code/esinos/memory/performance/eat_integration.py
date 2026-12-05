
from esinos.memory.performance.effective_access_time import EATResult
from esinos.memory.performance.effective_access_time import calculate_eat

from esinos.memory.tlb.tlb_simulation import TLBSimulationResult


def evaluate_tlb_eat(
    simulation: TLBSimulationResult,
    *,
    memory_access_ns: float,
    tlb_lookup_ns: float,
    page_fault_penalty_ns: float = 0.0,
) -> EATResult:
    """
    Calculate effective access time using
    observed TLB simulation statistics.

    All latency parameters are expressed
    in nanoseconds.

    An empty simulation cannot provide
    observed access probabilities.
    """

    # STEP 1: Validate the simulation result
    if not isinstance(
        simulation, TLBSimulationResult
    ):

        raise TypeError(
            "simulation must be a TLBSimulationResult"
        )

    # STEP 2: Verify that accesses exist
    total = simulation.total_accesses

    if total == 0:

        raise ValueError(
            "cannot evaluate an empty simulation"
        )

    # STEP 3: Extract observed statistics
    tlb_hits = simulation.tlb_hits

    tlb_misses = simulation.tlb_misses

    page_faults = simulation.memory.page_faults

    resident_misses = simulation.resident_page_misses

    # STEP 4: Verify statistical consistency
    if tlb_hits + tlb_misses != total:

        raise ValueError(
            "inconsistent TLB statistics"
        )

    if page_faults > tlb_misses:

        raise ValueError(
            "page faults cannot exceed TLB misses"
        )

    if resident_misses + page_faults != tlb_misses:

        raise ValueError(
            "inconsistent memory access statistics"
        )

    # STEP 5: Convert counters to probabilities
    tlb_hit_rate = tlb_hits / total

    page_fault_rate = page_faults / total

    # STEP 6: Reuse the mathematical calculator
    return calculate_eat(
        tlb_hit_rate=tlb_hit_rate,
        memory_access_ns=memory_access_ns,
        tlb_lookup_ns=tlb_lookup_ns,
        page_fault_rate=page_fault_rate,
        page_fault_penalty_ns=page_fault_penalty_ns,
    )
