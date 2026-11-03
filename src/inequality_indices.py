from __future__ import annotations

from dataclasses import dataclass
from math import isfinite


TOLERANCE = 1e-10


@dataclass(frozen=True)
class InequalityIndices:
    gini: float
    zanardi: float
    kolkata: float
    kolkata_normalized: float
    pietra: float
    area_a: float
    area_b: float
    discriminant_population_share: float
    discriminant_income_share: float
    poor_segment_gini: float
    rich_segment_gini: float


def _clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


def prepare_lorenz_samples(samples: list[tuple[float, float]]) -> list[tuple[float, float]]:
    ordered = sorted((float(p), float(q)) for p, q in samples)
    unique: list[tuple[float, float]] = []
    for p, q in ordered:
        if not isfinite(p) or not isfinite(q):
            raise ValueError("Lorenz samples must be finite.")
        if p < -TOLERANCE or p > 1.0 + TOLERANCE:
            raise ValueError(f"Population share outside [0, 1]: {p}")
        if q < -TOLERANCE or q > 1.0 + TOLERANCE:
            raise ValueError(f"Income share outside [0, 1]: {q}")
        p = _clamp(p, 0.0, 1.0)
        q = _clamp(q, 0.0, 1.0)
        if unique and abs(p - unique[-1][0]) <= TOLERANCE:
            unique[-1] = (p, max(q, unique[-1][1]))
        else:
            unique.append((p, q))

    if len(unique) < 2:
        raise ValueError("At least two distinct Lorenz points are required.")
    if abs(unique[0][0]) > TOLERANCE or abs(unique[0][1]) > TOLERANCE:
        raise ValueError("The Lorenz curve must start at (0, 0).")
    if abs(unique[-1][0] - 1.0) > TOLERANCE or abs(unique[-1][1] - 1.0) > TOLERANCE:
        raise ValueError("The Lorenz curve must end at (1, 1).")

    unique[0] = (0.0, 0.0)
    unique[-1] = (1.0, 1.0)
    previous_q = -1.0
    for p, q in unique:
        if q + TOLERANCE < previous_q:
            raise ValueError("Income shares must be nondecreasing.")
        if q > p + TOLERANCE:
            raise ValueError("A Lorenz point lies above the equality line.")
        previous_q = q
    return unique


def value_on_piecewise_linear_curve(samples: list[tuple[float, float]], p_value: float) -> float:
    p_value = _clamp(p_value, 0.0, 1.0)
    for index in range(1, len(samples)):
        left_p, left_q = samples[index - 1]
        right_p, right_q = samples[index]
        if p_value <= right_p + TOLERANCE:
            width = right_p - left_p
            if width <= TOLERANCE:
                return right_q
            fraction = (p_value - left_p) / width
            return left_q + fraction * (right_q - left_q)
    return samples[-1][1]


def integrate_piecewise_linear(
    samples: list[tuple[float, float]],
    start: float = 0.0,
    end: float = 1.0,
) -> float:
    start = _clamp(start, 0.0, 1.0)
    end = _clamp(end, 0.0, 1.0)
    if end <= start + TOLERANCE:
        return 0.0

    integration_points = [(start, value_on_piecewise_linear_curve(samples, start))]
    integration_points.extend((p, q) for p, q in samples if start + TOLERANCE < p < end - TOLERANCE)
    integration_points.append((end, value_on_piecewise_linear_curve(samples, end)))

    area = 0.0
    for index in range(1, len(integration_points)):
        left_p, left_q = integration_points[index - 1]
        right_p, right_q = integration_points[index]
        area += (right_p - left_p) * (left_q + right_q) / 2.0
    return area


def discriminant_point(samples: list[tuple[float, float]]) -> tuple[float, float]:
    for index in range(1, len(samples)):
        left_p, left_q = samples[index - 1]
        right_p, right_q = samples[index]
        left_value = left_p + left_q - 1.0
        right_value = right_p + right_q - 1.0
        if abs(left_value) <= TOLERANCE:
            return left_p, left_q
        if left_value <= 0.0 <= right_value:
            denominator = right_value - left_value
            fraction = 0.0 if abs(denominator) <= TOLERANCE else -left_value / denominator
            p_value = left_p + fraction * (right_p - left_p)
            q_value = left_q + fraction * (right_q - left_q)
            return p_value, q_value
    return samples[-1]


def calculate_inequality_indices(samples: list[tuple[float, float]]) -> InequalityIndices:
    curve = prepare_lorenz_samples(samples)
    area_b = _clamp(integrate_piecewise_linear(curve), 0.0, 0.5)
    area_a = _clamp(0.5 - area_b, 0.0, 0.5)
    gini = _clamp(2.0 * area_a, 0.0, 1.0)
    pietra = _clamp(max(p - q for p, q in curve), 0.0, 1.0)

    p_d, q_d = discriminant_point(curve)
    kolkata = _clamp(p_d, 0.5, 1.0)
    kolkata_normalized = _clamp(2.0 * kolkata - 1.0, 0.0, 1.0)

    segment_scale = p_d * q_d
    triangle_area = segment_scale / 2.0
    if triangle_area <= TOLERANCE:
        poor_segment_gini = 0.0
        rich_segment_gini = 0.0
    else:
        poor_income_area = integrate_piecewise_linear(curve, 0.0, p_d)
        # Under the Gini transformation x = p + q and y = p - q,
        # these are the areas above the two inner triangles in Eq. A.9
        # of Clementi et al. (2019).
        poor_excess_area = _clamp(segment_scale - 2.0 * poor_income_area, 0.0, triangle_area)
        rich_excess_area = _clamp(
            gini - (p_d - q_d) - poor_excess_area,
            0.0,
            triangle_area,
        )
        poor_segment_gini = poor_excess_area / triangle_area
        rich_segment_gini = rich_excess_area / triangle_area

    if gini <= TOLERANCE:
        zanardi = 0.0
    else:
        zanardi = segment_scale * (rich_segment_gini - poor_segment_gini) / gini
        zanardi = _clamp(zanardi, -1.0, 1.0)

    return InequalityIndices(
        gini=gini,
        zanardi=zanardi,
        kolkata=kolkata,
        kolkata_normalized=kolkata_normalized,
        pietra=pietra,
        area_a=area_a,
        area_b=area_b,
        discriminant_population_share=p_d,
        discriminant_income_share=q_d,
        poor_segment_gini=poor_segment_gini,
        rich_segment_gini=rich_segment_gini,
    )
