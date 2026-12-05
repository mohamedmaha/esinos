
from dataclasses import FrozenInstanceError

import pytest

from esinos.memory.performance.effective_access_time import EATResult
from esinos.memory.performance.effective_access_time import calculate_eat


def calculate(**overrides):

    parameters = {
        "tlb_hit_rate": 0.8,
        "memory_access_ns": 100,
        "tlb_lookup_ns": 10,
        "page_fault_rate": 0.0,
        "page_fault_penalty_ns": 0,
    }

    parameters.update(overrides)

    return calculate_eat(**parameters)


def test_classic_effective_access_time():

    result = calculate()

    assert isinstance(result, EATResult)

    assert result.tlb_hit_cost_ns == 110

    assert result.tlb_miss_cost_ns == 210

    assert result.eat_with_tlb_ns == pytest.approx(
        130
    )

    assert result.eat_without_tlb_ns == 200

    assert result.saved_time_ns == pytest.approx(
        70
    )

    assert result.latency_reduction == pytest.approx(
        35
    )

    assert result.speedup == pytest.approx(
        200 / 130
    )

    assert result.is_beneficial is True


def test_zero_tlb_hit_rate():

    result = calculate(
        tlb_hit_rate=0,
    )

    assert result.tlb_miss_rate == 1

    assert result.eat_with_tlb_ns == 210

    assert result.eat_without_tlb_ns == 200

    assert result.saved_time_ns == -10

    assert result.latency_reduction == -5

    assert result.is_beneficial is False


def test_perfect_tlb_hit_rate():

    result = calculate(
        tlb_hit_rate=1,
    )

    assert result.tlb_miss_rate == 0

    assert result.resident_page_miss_rate == 0

    assert result.eat_with_tlb_ns == 110

    assert result.eat_without_tlb_ns == 200

    assert result.saved_time_ns == 90

    assert result.latency_reduction == 45


def test_effective_access_time_with_page_faults():

    result = calculate(
        page_fault_rate=0.01,
        page_fault_penalty_ns=5_000_000,
    )

    assert result.page_fault_cost_ns == 5_000_210

    assert result.average_fault_penalty_ns == 50_000

    assert result.eat_with_tlb_ns == pytest.approx(
        50_130
    )

    assert result.eat_without_tlb_ns == 50_200

    assert result.saved_time_ns == pytest.approx(
        70
    )

    assert result.is_beneficial is True


def test_all_accesses_cause_page_faults():

    result = calculate(
        tlb_hit_rate=0,
        page_fault_rate=1,
        page_fault_penalty_ns=5_000_000,
    )

    assert result.tlb_miss_rate == 1

    assert result.resident_page_miss_rate == 0

    assert result.eat_with_tlb_ns == 5_000_210

    assert result.eat_without_tlb_ns == 5_000_200

    assert result.is_beneficial is False


def test_access_probabilities():

    result = calculate(
        tlb_hit_rate=0.7,
        page_fault_rate=0.1,
    )

    assert result.tlb_miss_rate == pytest.approx(
        0.3
    )

    assert result.resident_page_miss_rate == pytest.approx(
        0.2
    )

    assert (
        result.tlb_hit_rate
        + result.resident_page_miss_rate
        + result.page_fault_rate
    ) == pytest.approx(1)


def test_invalid_probability_values():

    for rate in (
        -0.1,
        1.1,
        80,
        float("nan"),
        float("inf"),
    ):

        with pytest.raises(ValueError):

            calculate(
                tlb_hit_rate=rate,
            )

        with pytest.raises(ValueError):

            calculate(
                tlb_hit_rate=0,
                page_fault_rate=rate,
            )

    with pytest.raises(ValueError):

        calculate(
            tlb_hit_rate=0.9,
            page_fault_rate=0.2,
        )


def test_invalid_numeric_types():

    fields = (
        "tlb_hit_rate",
        "memory_access_ns",
        "tlb_lookup_ns",
        "page_fault_rate",
        "page_fault_penalty_ns",
    )

    for field in fields:

        for invalid in (
            None,
            True,
            "100",
            [],
        ):

            with pytest.raises(TypeError):

                calculate(
                    **{field: invalid}
                )


def test_invalid_latency_values():

    for value in (
        0,
        -100,
        float("nan"),
        float("inf"),
    ):

        with pytest.raises(ValueError):

            calculate(
                memory_access_ns=value,
            )

    for field in (
        "tlb_lookup_ns",
        "page_fault_penalty_ns",
    ):

        for value in (
            -1,
            float("nan"),
            float("inf"),
        ):

            with pytest.raises(ValueError):

                calculate(
                    **{field: value}
                )

    with pytest.raises(ValueError):

        calculate(
            memory_access_ns=1e308,
        )


def test_tlb_break_even_and_slowdown():

    equal = calculate(
        tlb_hit_rate=0.1,
        tlb_lookup_ns=10,
    )

    assert equal.eat_with_tlb_ns == pytest.approx(
        200
    )

    assert equal.speedup == pytest.approx(1)

    assert equal.is_beneficial is False

    slower = calculate(
        tlb_hit_rate=0.05,
        tlb_lookup_ns=10,
    )

    assert slower.eat_with_tlb_ns == pytest.approx(
        205
    )

    assert slower.speedup < 1

    assert slower.latency_reduction < 0

    assert slower.is_beneficial is False


def test_eat_result_is_immutable():

    result = calculate()

    with pytest.raises(FrozenInstanceError):

        result.tlb_hit_rate = 0.5

    with pytest.raises(FrozenInstanceError):

        result.memory_access_ns = 200


def test_weighted_formula_matches_simplified_formula():

    for hit, fault in (
        (0.0, 0.0),
        (0.8, 0.0),
        (0.7, 0.1),
        (0.3, 0.5),
        (0.0, 1.0),
        (1.0, 0.0),
        (0.8, 0.2),
    ):

        result = calculate(
            tlb_hit_rate=hit,
            page_fault_rate=fault,
            page_fault_penalty_ns=500_000,
        )

        weighted = (
            hit * result.tlb_hit_cost_ns
            + result.resident_page_miss_rate
            * result.tlb_miss_cost_ns
            + fault * result.page_fault_cost_ns
        )

        assert result.eat_with_tlb_ns == pytest.approx(
            weighted
        )
