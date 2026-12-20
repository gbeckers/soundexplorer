"""Analytical checks of array-based Soundlab features."""

from dataclasses import FrozenInstanceError, astuple

import numpy as np
import pytest

from soundlab.features import (
    contour_statistics,
    spectral_entropy,
    spectral_flatness,
    weighted_moments,
    weighted_quantiles,
)


@pytest.mark.parametrize("scale", [1e-310, 1.0, 1e308])
def test_spectral_extremes(scale):
    power = scale * np.array([[1, 1, 1, 1], [1, 0, 1, 0], [1, 0, 0, 0], [0, 0, 0, 0]])
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        np.testing.assert_allclose(
            spectral_entropy(power, axis=-1), [1, 0.5, 0, np.nan]
        )
        np.testing.assert_allclose(
            spectral_flatness(power, axis=1), [0, -np.inf, -np.inf, np.nan]
        )


def test_spectral_definitions():
    assert spectral_entropy([1, 3]) == pytest.approx(2 - 0.75 * np.log2(3))
    assert spectral_flatness([1, 3]) == pytest.approx(10 * np.log10(np.sqrt(3) / 2))
    assert spectral_flatness([1e-300, 1e300]) == pytest.approx(-3000 + 10 * np.log10(2))


@pytest.mark.parametrize("bad", [[], [1], 3])
def test_spectrum_needs_two_bins(bad):
    for measure in (spectral_entropy, spectral_flatness):
        with pytest.raises(ValueError):
            measure(bad)


@pytest.mark.parametrize("bad", [-1, np.nan, np.inf, -np.inf, 1j])
def test_invalid_masses(bad):
    for measure in (spectral_entropy, spectral_flatness):
        with pytest.raises(ValueError):
            measure([1, bad])
    for measure in (weighted_quantiles, weighted_moments):
        with pytest.raises(ValueError):
            measure([1, 2], [1, bad])


@pytest.mark.parametrize("scale", [1e-300, 1, 1e308])
def test_population_moments(scale):
    m = weighted_moments([1000, 2000, 3000], np.array([0.5, 1, 0.5]) * scale)
    np.testing.assert_allclose(astuple(m), [2000, 500000, 0, -1])
    with pytest.raises(FrozenInstanceError):
        m.mean = 2
    # Bernoulli with p = 1/4 shifted to a large baseline.
    b = weighted_moments([1e12, 1e12 + 1], [3, 1])
    assert b.mean == 1e12 + 0.25
    assert b.variance == 3 / 16
    assert b.skewness == pytest.approx(2 / np.sqrt(3))
    assert b.kurtosis == pytest.approx(-2 / 3)


def test_discrete_quantile_boundaries():
    x = [300, 0, 100, 400, 110]
    w = [25, 0, 7, 0, 68]
    np.testing.assert_array_equal(
        weighted_quantiles(x, w, [1, 0.07, 0.75, 0.76, 0]), [300, 100, 110, 300, 100]
    )
    assert weighted_quantiles(x, w, 0.5) == 110
    assert weighted_quantiles([2, 1], [1e308, 1e308], 0.5) == 1
    assert np.isnan(weighted_quantiles([5], [0], 0.7))


@pytest.mark.parametrize("axis", [0, 1, -1])
def test_independent_distributions(axis):
    w = np.moveaxis(np.array([[[1, 1, 0]], [[1, 0, 0]]], dtype=float), 0, axis)
    x = np.moveaxis(np.array([[[1, 42, 0]], [[5, 50, 1]]]), 0, axis)
    w.setflags(write=False)
    m = weighted_moments(x, w, axis=axis)
    np.testing.assert_allclose(m.mean, [[3, 42, np.nan]])
    np.testing.assert_allclose(m.variance, [[4, 0, np.nan]])
    np.testing.assert_allclose(m.skewness, [[0, np.nan, np.nan]])
    np.testing.assert_allclose(m.kurtosis, [[-2, np.nan, np.nan]])
    q = weighted_quantiles(x, w, [0.5, 0.9], axis=axis)
    np.testing.assert_allclose(q, [[[1, 42, np.nan]], [[5, 42, np.nan]]])
    np.testing.assert_allclose(
        weighted_quantiles([0, 1], w, 1, axis=axis), [[1, 0, np.nan]]
    )
    for array in (m.mean, q, spectral_entropy(w, axis), spectral_flatness(w, axis)):
        with pytest.raises(ValueError):
            array.setflags(write=True)


@pytest.mark.parametrize("levels", [1.01, -0.1, np.nan, [[0.5]]])
def test_invalid_levels(levels):
    with pytest.raises(ValueError):
        weighted_quantiles([1, 2], [1, 1], levels)


@pytest.mark.parametrize("x", [[1], [1, np.nan], [1, np.inf], 1])
def test_invalid_coordinates(x):
    for measure in (weighted_quantiles, weighted_moments):
        with pytest.raises(ValueError):
            measure(x, [1, 2])


def test_contour_summary():
    # Two equal maxima and nonuniform times. Rates are 2, -1 and 2.
    s = contour_statistics([0, 1, 3, 4], [1, 3, 1, 3], 5)
    assert (s.mean, s.var, s.sd, s.min, s.max) == (2, 1, 1, 1, 3)
    assert (s.q10, s.q25, s.q50, s.q75, s.q90, s.iqr) == (1, 1, 2, 3, 3, 2)
    assert (s.start, s.end, s.delta, s.slope) == (1, 3, 2, 0.2)
    assert (s.min_trel, s.max_trel) == (0, 0.2)
    assert s.rate_mean == 1
    assert s.rate_sd == pytest.approx(np.sqrt(2))
    assert s.absrate_mean == pytest.approx(5 / 3)
    with pytest.raises(FrozenInstanceError):
        s.mean = 123


def test_contour_gaps_and_empty_channels():
    n = np.nan
    s = contour_statistics(
        [0, 1, 2, 3], [[1, 3, n, 10], [2, n, 6, n], [n, 4, n, n], [n] * 4], 4, axis=-1
    )
    np.testing.assert_allclose(s.rate_mean, [2, n, n, n])
    np.testing.assert_allclose(s.slope, [43 / 14, 2, n, n])
    np.testing.assert_allclose(s.delta, [9, 4, n, n])
    np.testing.assert_allclose(s.var, [134 / 9, 4, 0, n])
    np.testing.assert_allclose(s.q25, [2, 3, 4, n])
    assert not s.slope.flags.writeable
    assert all(np.isnan(value) for value in astuple(contour_statistics([], [], 1)))


@pytest.mark.parametrize(
    "times,values,duration",
    [
        ([0, 0], [1, 2], 1),
        ([1, 0], [1, 2], 1),
        ([np.nan], [1], 1),
        ([0], [np.inf], 1),
        ([0], [1, 2], 1),
        ([0], [1], 0),
        ([0], [1], np.inf),
    ],
)
def test_invalid_contours(times, values, duration):
    with pytest.raises(ValueError):
        contour_statistics(times, values, duration)


def test_rare_point_has_finite_standardized_moments():
    with np.errstate(over="raise"):
        m = weighted_moments([0, 1], [1, 1e-200])
    assert m.skewness == pytest.approx(1e100)
    assert m.kurtosis == pytest.approx(1e200)
