
import pytest

from esinos.memory.performance.effective_access_time import EATResult

from esinos.memory.performance.eat_integration import evaluate_tlb_eat

from esinos.memory.tlb.tlb_simulation import simulate_with_tlb
from esinos.memory.tlb.tlb_simulation import compare_tlb_policies


ADDRESSES = [0, 128, 10, 256, 20]


def simulate(
    addresses=ADDRESSES,
    strategy="FIFO",
):

    return simulate_with_tlb(
        addresses=addresses,
        page_count=8,
        frame_count=3,
        page_size=128,
        ram_strategy="FIFO",
        tlb_capacity=2,
        tlb_strategy=strategy,
    )


def evaluate(simulation, **overrides):

    parameters = {
        "memory_access_ns": 100,
        "tlb_lookup_ns": 10,
        "page_fault_penalty_ns": 1000,
    }

    parameters.update(overrides)

    return evaluate_tlb_eat(
        simulation,
        **parameters,
    )


@pytest.mark.parametrize(
    "strategy,hit_rate,eat,saved",
    [
        ("FIFO", 0.2, 790, 10),
        ("LRU", 0.4, 770, 30),
    ],
)
def test_eat_from_observed_statistics(
    strategy,
    hit_rate,
    eat,
    saved,
):

    simulation = simulate(
        strategy=strategy
    )

    result = evaluate(simulation)

    assert isinstance(result, EATResult)

    assert result.tlb_hit_rate == pytest.approx(
        hit_rate
    )

    assert result.page_fault_rate == pytest.approx(
        0.6
    )

    assert result.eat_with_tlb_ns == pytest.approx(
        eat
    )

    assert result.eat_without_tlb_ns == pytest.approx(
        800
    )

    assert result.saved_time_ns == pytest.approx(
        saved
    )

    assert result.is_beneficial is True


@pytest.mark.parametrize(
    "strategy",
    ["FIFO", "LRU"],
)
def test_eat_matches_individual_access_costs(
    strategy,
):

    simulation = simulate(
        strategy=strategy
    )

    result = evaluate(simulation)

    costs = []

    # Independently calculate every access cost
    for access in simulation.memory.accesses:

        cost = 10

        if access.tlb_hit:

            cost += 100

        else:

            cost += 200

        if access.page_fault:

            cost += 1000

        costs.append(cost)

    expected = sum(costs) / len(costs)

    assert result.eat_with_tlb_ns == pytest.approx(
        expected
    )


def test_empty_simulation_is_rejected():

    simulation = simulate([])

    with pytest.raises(
        ValueError,
        match="empty simulation",
    ):

        evaluate(simulation)


def test_invalid_simulation_type():

    for invalid in (
        None,
        True,
        100,
        "FIFO",
        [],
    ):

        with pytest.raises(TypeError):

            evaluate(invalid)


def test_invalid_latency_parameters():

    simulation = simulate()

    for value in (
        0,
        -1,
        float("inf"),
        float("nan"),
    ):

        with pytest.raises(ValueError):

            evaluate(
                simulation,
                memory_access_ns=value,
            )

    with pytest.raises(ValueError):

        evaluate(
            simulation,
            tlb_lookup_ns=-1,
        )

    with pytest.raises(ValueError):

        evaluate(
            simulation,
            page_fault_penalty_ns=-1,
        )

    with pytest.raises(TypeError):

        evaluate(
            simulation,
            memory_access_ns="100",
        )

    with pytest.raises(TypeError):

        evaluate(
            simulation,
            tlb_lookup_ns=True,
        )


def test_all_accesses_cause_page_faults():

    simulation = simulate_with_tlb(
        addresses=[0, 128, 256, 384],
        page_count=8,
        frame_count=1,
        page_size=128,
        tlb_capacity=2,
    )

    result = evaluate(simulation)

    assert result.tlb_hit_rate == 0

    assert result.page_fault_rate == 1

    assert result.resident_page_miss_rate == 0

    assert result.eat_with_tlb_ns == 1210

    assert result.eat_without_tlb_ns == 1200

    assert result.is_beneficial is False


def test_zero_page_fault_penalty():

    simulation = simulate(
        strategy="LRU"
    )

    result = evaluate(
        simulation,
        page_fault_penalty_ns=0,
    )

    assert result.page_fault_rate == pytest.approx(
        0.6
    )

    assert result.average_fault_penalty_ns == 0

    assert result.eat_with_tlb_ns == pytest.approx(
        170
    )

    assert result.eat_without_tlb_ns == 200


def test_zero_tlb_lookup_cost():

    simulation = simulate(
        strategy="LRU"
    )

    result = evaluate(
        simulation,
        tlb_lookup_ns=0,
    )

    assert result.eat_with_tlb_ns == pytest.approx(
        760
    )

    assert result.eat_without_tlb_ns == 800

    assert result.saved_time_ns == pytest.approx(
        40
    )


def test_eat_evaluation_preserves_simulation():

    simulation = simulate(
        strategy="LRU"
    )

    accesses = simulation.memory.accesses

    frames = simulation.memory.frames

    cache = simulation.tlb_entries

    first = evaluate(simulation)

    second = evaluate(
        simulation,
        memory_access_ns=200,
    )

    assert first != second

    assert simulation.memory.accesses == accesses

    assert simulation.memory.frames == frames

    assert simulation.tlb_entries == cache

    assert first == evaluate(simulation)

    assert simulation.tlb_hits == 2

    assert simulation.memory.page_faults == 3


def test_eat_supports_different_ram_policies():

    results = {}

    for ram_strategy in ("FIFO", "LRU"):

        simulation = simulate_with_tlb(
            addresses=ADDRESSES,
            page_count=8,
            frame_count=2,
            page_size=128,
            ram_strategy=ram_strategy,
            tlb_capacity=2,
            tlb_strategy="LRU",
        )

        results[ram_strategy] = evaluate(
            simulation
        )

    fifo = results["FIFO"]
    lru = results["LRU"]

    assert fifo.page_fault_rate == pytest.approx(
        0.8
    )

    assert lru.page_fault_rate == pytest.approx(
        0.6
    )

    assert fifo.eat_with_tlb_ns == pytest.approx(
        990
    )

    assert lru.eat_with_tlb_ns == pytest.approx(
        770
    )

    assert lru.eat_with_tlb_ns < (
        fifo.eat_with_tlb_ns
    )
