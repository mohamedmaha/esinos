
"""Integration between TLB simulation and effective access time.

This module converts observed TLB and virtual memory statistics
into probabilities required by the effective access time calculator.

It acts as a bridge between empirical simulation results and the
mathematical memory performance model.

All latency parameters are expressed in nanoseconds.
All probabilities are represented as fractions between 0 and 1.
"""

# ============================================================
# IMPORTS
# ============================================================

from esinos.memory.performance.effective_access_time import (
    EATResult,
    calculate_eat,
)
from esinos.memory.tlb.tlb_simulation import TLBSimulationResult


# ============================================================
# TLB PERFORMANCE EVALUATION
# ============================================================


def evaluate_tlb_eat(
    simulation: TLBSimulationResult,
    *,
    memory_access_ns: float,
    tlb_lookup_ns: float,
    page_fault_penalty_ns: float = 0.0,
) -> EATResult:
    """Calculate effective access time from observed TLB statistics.

    The simulation provides the actual number of memory accesses,
    TLB hits, TLB misses, and page faults.

    These counters are validated and converted into probabilities
    before being passed to the mathematical EAT calculator.

    Args:
        simulation: Completed TLB simulation result.
        memory_access_ns: Main memory access latency in nanoseconds.
        tlb_lookup_ns: TLB lookup latency in nanoseconds.
        page_fault_penalty_ns: Additional latency caused by a page
            fault, expressed in nanoseconds.

    Returns:
        An EATResult containing the calculated memory performance
        metrics.

    Raises:
        TypeError: If simulation has an invalid type.
        ValueError: If the simulation is empty, its statistics are
            inconsistent, or its performance parameters are invalid.
    """

    # --------------------------------------------------------
    # 1. Validate the simulation result
    # --------------------------------------------------------

    if not isinstance(simulation, TLBSimulationResult):
        raise TypeError("simulation must be a TLBSimulationResult")

    total_accesses = simulation.total_accesses

    # An empty simulation cannot provide observed probabilities.
    # This check also prevents division by zero.
    if total_accesses == 0:
        raise ValueError("cannot evaluate an empty simulation")

    # --------------------------------------------------------
    # 2. Extract observed access statistics
    # --------------------------------------------------------

    tlb_hits = simulation.tlb_hits
    tlb_misses = simulation.tlb_misses

    page_faults = simulation.memory.page_faults
    resident_misses = simulation.resident_page_misses

    # --------------------------------------------------------
    # 3. Validate statistical consistency
    # --------------------------------------------------------

    # Every memory access must result in either a TLB hit
    # or a TLB miss.
    if tlb_hits + tlb_misses != total_accesses:
        raise ValueError("inconsistent TLB statistics")

    # A page fault can occur only when the requested translation
    # is absent from a coherent TLB.
    if page_faults > tlb_misses:
        raise ValueError("page faults cannot exceed TLB misses")

    # Every TLB miss must correspond to either:
    #   - A resident page found through the page table.
    #   - A missing page requiring page fault handling.
    if resident_misses + page_faults != tlb_misses:
        raise ValueError("inconsistent memory access statistics")

    # --------------------------------------------------------
    # 4. Convert observed counters into probabilities
    # --------------------------------------------------------

    # Both rates use the total number of memory accesses as
    # their denominator, not only the number of TLB misses.
    tlb_hit_rate = tlb_hits / total_accesses
    page_fault_rate = page_faults / total_accesses

    # --------------------------------------------------------
    # 5. Delegate mathematical performance calculations
    # --------------------------------------------------------

    # Reuse the centralized EAT calculator to avoid duplicating
    # formulas and latency validation in this integration layer.
    return calculate_eat(
        tlb_hit_rate=tlb_hit_rate,
        memory_access_ns=memory_access_ns,
        tlb_lookup_ns=tlb_lookup_ns,
        page_fault_rate=page_fault_rate,
        page_fault_penalty_ns=page_fault_penalty_ns,
    )
