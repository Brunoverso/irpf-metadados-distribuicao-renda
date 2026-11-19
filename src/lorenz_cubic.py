from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from math import isfinite

import numpy as np
from scipy.optimize import linprog

from inequality_indices import InequalityIndices, TOLERANCE, prepare_lorenz_samples


METHOD = "convexity_preserving_piecewise_cubic_hermite"
VALIDATION_TOLERANCE = 1e-6


def _clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


@dataclass(frozen=True)
class CubicSegment:
    x0: float
    x1: float
    a: float
    b: float
    c: float
    d: float

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    def value_at_t(self, t_value: float) -> float:
        t_value = _clamp(t_value, 0.0, 1.0)
        return ((self.a * t_value + self.b) * t_value + self.c) * t_value + self.d

    def value(self, x_value: float) -> float:
        return self.value_at_t((x_value - self.x0) / self.width)

    def derivative_at_t(self, t_value: float) -> float:
        t_value = _clamp(t_value, 0.0, 1.0)
        return (3.0 * self.a * t_value**2 + 2.0 * self.b * t_value + self.c) / self.width

    def second_derivative_at_t(self, t_value: float) -> float:
        t_value = _clamp(t_value, 0.0, 1.0)
        return (6.0 * self.a * t_value + 2.0 * self.b) / self.width**2

    def integral_between_t(self, start_t: float, end_t: float) -> float:
        start_t = _clamp(start_t, 0.0, 1.0)
        end_t = _clamp(end_t, 0.0, 1.0)
        if end_t <= start_t:
            return 0.0

        def primitive(t_value: float) -> float:
            return (
                self.a * t_value**4 / 4.0
                + self.b * t_value**3 / 3.0
                + self.c * t_value**2 / 2.0
                + self.d * t_value
            )

        return self.width * (primitive(end_t) - primitive(start_t))


@dataclass(frozen=True)
class CubicLorenzCurve:
    knots: tuple[tuple[float, float], ...]
    segment_derivatives: tuple[tuple[float, float], ...]
    segments: tuple[CubicSegment, ...]
    method: str = METHOD

    def value(self, x_value: float) -> float:
        x_value = _clamp(float(x_value), 0.0, 1.0)
        index = min(
            bisect_right([segment.x1 for segment in self.segments], x_value),
            len(self.segments) - 1,
        )
        return self.segments[index].value(x_value)

    def integrate(self, start: float = 0.0, end: float = 1.0) -> float:
        start = _clamp(float(start), 0.0, 1.0)
        end = _clamp(float(end), 0.0, 1.0)
        if end <= start:
            return 0.0
        area = 0.0
        for segment in self.segments:
            segment_start = max(start, segment.x0)
            segment_end = min(end, segment.x1)
            if segment_end <= segment_start:
                continue
            area += segment.integral_between_t(
                (segment_start - segment.x0) / segment.width,
                (segment_end - segment.x0) / segment.width,
            )
        return area

    def samples(self, samples_per_segment: int = 48) -> list[tuple[float, float]]:
        samples: list[tuple[float, float]] = []
        for segment in self.segments:
            for sample_index in range(samples_per_segment):
                t_value = sample_index / samples_per_segment
                x_value = segment.x0 + t_value * segment.width
                samples.append((x_value, segment.value_at_t(t_value)))
        samples.append((1.0, 1.0))
        return samples


def _target_derivatives(secants: list[float]) -> list[float]:
    targets = [secants[0]]
    for left, right in zip(secants, secants[1:]):
        if left <= 0.0 or right <= 0.0:
            targets.append(max(left, right, 0.0))
        else:
            targets.append(2.0 * left * right / (left + right))
    targets.append(secants[-1])
    return targets


def _convex_segment_derivatives(secants: list[float]) -> list[tuple[float, float]]:
    if any(secants[index + 1] + VALIDATION_TOLERANCE < secants[index] for index in range(len(secants) - 1)):
        raise ValueError("Grouped Lorenz secant slopes must be nondecreasing.")

    scale = max(max(secants), 1.0)
    normalized = [value / scale for value in secants]
    targets = [value / scale for value in _target_derivatives(secants)]
    segment_count = len(secants)
    derivative_count = segment_count * 2
    variable_count = derivative_count * 2
    objective = np.concatenate([np.zeros(derivative_count), np.ones(derivative_count)])
    constraints: list[np.ndarray] = []
    limits: list[float] = []

    for index, secant in enumerate(normalized):
        left_index = index * 2
        right_index = left_index + 1
        monotonic = np.zeros(variable_count)
        monotonic[left_index] = 1.0
        monotonic[right_index] = -1.0
        constraints.append(monotonic)
        limits.append(0.0)

        left_convexity = np.zeros(variable_count)
        left_convexity[left_index] = 2.0
        left_convexity[right_index] = 1.0
        constraints.append(left_convexity)
        limits.append(3.0 * secant)

        right_convexity = np.zeros(variable_count)
        right_convexity[left_index] = -1.0
        right_convexity[right_index] = -2.0
        constraints.append(right_convexity)
        limits.append(-3.0 * secant)

        if index + 1 < segment_count:
            global_convexity = np.zeros(variable_count)
            global_convexity[right_index] = 1.0
            global_convexity[(index + 1) * 2] = -1.0
            constraints.append(global_convexity)
            limits.append(0.0)

    derivative_targets: list[float] = []
    for index in range(segment_count):
        derivative_targets.extend((targets[index], targets[index + 1]))

    for index, target in enumerate(derivative_targets):
        positive_error = np.zeros(variable_count)
        positive_error[index] = 1.0
        positive_error[derivative_count + index] = -1.0
        constraints.append(positive_error)
        limits.append(target)

        negative_error = np.zeros(variable_count)
        negative_error[index] = -1.0
        negative_error[derivative_count + index] = -1.0
        constraints.append(negative_error)
        limits.append(-target)

    result = linprog(
        objective,
        A_ub=np.asarray(constraints),
        b_ub=np.asarray(limits),
        bounds=[(0.0, None)] * variable_count,
        method="highs",
    )
    if not result.success:
        raise ValueError(f"Convex cubic derivative fit failed: {result.message}")
    fitted = [float(value * scale) for value in result.x[:derivative_count]]
    return [(fitted[index * 2], fitted[index * 2 + 1]) for index in range(segment_count)]


def build_convex_cubic_lorenz(samples: list[tuple[float, float]]) -> CubicLorenzCurve:
    knots = prepare_lorenz_samples(samples)
    x_values = [item[0] for item in knots]
    y_values = [item[1] for item in knots]
    secants = [
        (y_values[index + 1] - y_values[index]) / (x_values[index + 1] - x_values[index])
        for index in range(len(knots) - 1)
    ]
    segment_derivatives = _convex_segment_derivatives(secants)
    segments: list[CubicSegment] = []
    for index, secant in enumerate(secants):
        x0 = x_values[index]
        x1 = x_values[index + 1]
        y0 = y_values[index]
        y1 = y_values[index + 1]
        width = x1 - x0
        left_derivative, right_derivative = segment_derivatives[index]
        segments.append(
            CubicSegment(
                x0=x0,
                x1=x1,
                a=width * (left_derivative + right_derivative - 2.0 * secant),
                b=width * (3.0 * secant - 2.0 * left_derivative - right_derivative),
                c=width * left_derivative,
                d=y0,
            )
        )

    curve = CubicLorenzCurve(tuple(knots), tuple(segment_derivatives), tuple(segments))
    validate_convex_cubic_lorenz(curve)
    return curve


def _real_unit_roots(coefficients: list[float]) -> list[float]:
    while coefficients and abs(coefficients[0]) <= 1e-14:
        coefficients.pop(0)
    if len(coefficients) <= 1:
        return []
    roots = np.roots(coefficients)
    values: list[float] = []
    for root in roots:
        if abs(float(root.imag)) <= 1e-9:
            value = float(root.real)
            if -1e-9 <= value <= 1.0 + 1e-9:
                values.append(_clamp(value, 0.0, 1.0))
    return values


def pietra_point(curve: CubicLorenzCurve) -> tuple[float, float, float]:
    best_x = 0.0
    best_y = 0.0
    best_gap = 0.0
    for segment in curve.segments:
        candidates = [0.0, 1.0]
        candidates.extend(
            _real_unit_roots(
                [
                    -3.0 * segment.a,
                    -2.0 * segment.b,
                    segment.width - segment.c,
                ]
            )
        )
        for t_value in candidates:
            x_value = segment.x0 + t_value * segment.width
            y_value = segment.value_at_t(t_value)
            gap = x_value - y_value
            if gap > best_gap:
                best_x, best_y, best_gap = x_value, y_value, gap
    return best_x, best_y, _clamp(best_gap, 0.0, 1.0)


def kolkata_point(curve: CubicLorenzCurve) -> tuple[float, float]:
    for segment in curve.segments:
        roots = _real_unit_roots(
            [
                segment.a,
                segment.b,
                segment.c + segment.width,
                segment.d + segment.x0 - 1.0,
            ]
        )
        for t_value in sorted(roots):
            x_value = segment.x0 + t_value * segment.width
            if x_value + VALIDATION_TOLERANCE < 0.5:
                continue
            y_value = segment.value_at_t(t_value)
            if abs(x_value + y_value - 1.0) <= 1e-7:
                return x_value, y_value
    raise ValueError("Interpolated Lorenz curve has no Kolkata crossing.")


def calculate_cubic_inequality_indices(curve: CubicLorenzCurve) -> InequalityIndices:
    area_b = _clamp(curve.integrate(), 0.0, 0.5)
    area_a = _clamp(0.5 - area_b, 0.0, 0.5)
    gini = _clamp(2.0 * area_a, 0.0, 1.0)
    _pietra_x, _pietra_y, pietra = pietra_point(curve)
    p_d, q_d = kolkata_point(curve)
    kolkata = _clamp(p_d, 0.5, 1.0)
    kolkata_normalized = _clamp(2.0 * kolkata - 1.0, 0.0, 1.0)

    segment_scale = p_d * q_d
    triangle_area = segment_scale / 2.0
    if triangle_area <= TOLERANCE:
        poor_segment_gini = 0.0
        rich_segment_gini = 0.0
    else:
        poor_income_area = curve.integrate(0.0, p_d)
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


def validate_convex_cubic_lorenz(curve: CubicLorenzCurve) -> None:
    for segment in curve.segments:
        for t_value in (0.0, 0.25, 0.5, 0.75, 1.0):
            x_value = segment.x0 + t_value * segment.width
            y_value = segment.value_at_t(t_value)
            derivative = segment.derivative_at_t(t_value)
            second_derivative = segment.second_derivative_at_t(t_value)
            if not all(isfinite(value) for value in (x_value, y_value, derivative, second_derivative)):
                raise ValueError("Interpolated Lorenz curve contains a non-finite value.")
            if y_value < -VALIDATION_TOLERANCE or y_value > 1.0 + VALIDATION_TOLERANCE:
                raise ValueError("Interpolated Lorenz curve leaves the unit square.")
            if y_value > x_value + VALIDATION_TOLERANCE:
                raise ValueError("Interpolated Lorenz curve lies above the equality line.")
            if derivative < -VALIDATION_TOLERANCE:
                raise ValueError("Interpolated Lorenz curve is decreasing.")
            if second_derivative < -VALIDATION_TOLERANCE:
                raise ValueError("Interpolated Lorenz curve is not convex.")

    if abs(curve.value(0.0)) > VALIDATION_TOLERANCE or abs(curve.value(1.0) - 1.0) > VALIDATION_TOLERANCE:
        raise ValueError("Interpolated Lorenz curve does not preserve its endpoints.")
