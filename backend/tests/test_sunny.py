"""Checks for Sunny's active estimation and historical validation modules."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from hedgewise import data, estimation, validation
from hedgewise.engine import Assumptions


def test_estimation_conversion_and_alignment_by_hand(monkeypatch):
    returns = pd.DataFrame({'A': [.01, -.01, .02], 'B': [0, .02, -.01]},
                           index=pd.date_range('2020-01-01', periods=3))
    monkeypatch.setattr(estimation, 'daily_returns', lambda: returns)
    monkeypatch.setattr(estimation, 'assumption_returns', lambda: pd.Series({'B': .04, 'A': .06}))
    monkeypatch.setattr(estimation, 'assumption_return_type', lambda: 'geometric')
    window = estimation.Window('test', 'Test', returns.index[0], returns.index[-1])
    actual = estimation.estimate(window, 'blend', .25)
    covariance = np.cov(returns.to_numpy(), rowvar=False, ddof=1) * 252
    historical = np.array([.02 / 3, .01 / 3]) * 252
    assumed = np.array([.06, .04]) + np.diag(covariance) / 2
    np.testing.assert_allclose(actual.mu, .25 * historical + .75 * assumed)
    np.testing.assert_allclose(actual.sigma, covariance + np.eye(2) * 1e-8)
    assert list(actual.mu.index) == ['A', 'B']
    assert actual.n_days == 3


@pytest.mark.parametrize('success, weights', [
    (False, [.5, .5]), (True, [np.nan, .5]), (True, [np.inf, .5]),
    (True, [.4, .4]), (True, [-.1, 1.1]), (True, [.7, .3]), (True, [.5]),
])
def test_optimizer_rejects_failed_or_invalid_solution(monkeypatch, success, weights):
    monkeypatch.setattr(validation, 'minimize', lambda *args, **kwargs:
                        SimpleNamespace(success=success, x=weights, message='test solver result'))
    mu = pd.Series([.05, .07], index=['A', 'B'])
    sigma = pd.DataFrame(np.eye(2) * .04, index=mu.index, columns=mu.index)
    with pytest.raises(ValueError, match='Portfolio optimization'):
        validation.optimize(mu, sigma, 3, .6)


def test_optimizer_known_interior_solution():
    mu = pd.Series([.05, .07], index=['A', 'B'])
    sigma = pd.DataFrame(np.eye(2) * .04, index=mu.index, columns=mu.index)
    # Equal variance: w_A = 1/2 + (mu_A-mu_B)/(2*gamma*variance).
    weights = validation.optimize(mu, sigma, 3, .6)
    np.testing.assert_allclose(weights, [5 / 12, 7 / 12], atol=1e-7)


@pytest.mark.parametrize('frequency, dates, complete_groups, scale', [
    ('weekly', pd.bdate_range('2020-01-01', '2020-01-22'),
     [('2020-01-06', '2020-01-10'), ('2020-01-13', '2020-01-17')], 52),
    ('monthly', pd.bdate_range('2020-01-15', '2020-04-15'),
     [('2020-02-01', '2020-02-29'), ('2020-03-01', '2020-03-31')], 12),
])
def test_covariance_uses_only_complete_periods(frequency, dates, complete_groups, scale):
    x = np.arange(len(dates))
    returns = pd.DataFrame({'A': np.sin(x) / 100, 'B': np.cos(x) / 100}, index=dates)
    compounded = np.array([(1 + returns.loc[start:end]).prod().values - 1
                           for start, end in complete_groups])
    expected = np.cov(compounded, rowvar=False, ddof=1) * scale
    np.testing.assert_allclose(estimation.covariance(returns, frequency), expected)
    # Partial first/last periods cannot affect the estimate.
    altered = returns.copy()
    altered.iloc[0] = [.8, -.8]
    altered.iloc[-1] = [-.7, .7]
    np.testing.assert_allclose(estimation.covariance(altered, frequency), expected)


def test_windows_deduplicate_observed_rows(monkeypatch):
    returns = pd.DataFrame({'A': np.zeros(600)}, index=pd.bdate_range('2007-07-27', periods=600))
    monkeypatch.setattr(estimation, 'daily_returns', lambda: returns)
    available = estimation.windows(returns.index[-1])
    assert len(available) == 1
    assert available[0].id == 'recent_3y'
    assert estimation.windows(returns.index[100]) == []


@pytest.mark.parametrize('settings', [
    {'rebalance_months': 0}, {'lookback_years': True}, {'min_audit_windows': 7},
    {'covariance_frequency': 'yearly'},
])
def test_invalid_research_settings_fail_before_simulation(settings, pair):
    with pytest.raises(ValueError):
        validation.walk_forward(pair[0], Assumptions(), **settings)


def test_future_returns_cannot_change_active_decision(monkeypatch, pair):
    current, _ = pair
    original = data.daily_returns().copy(deep=True)
    baseline = validation.walk_forward(current, Assumptions())
    date = pd.Timestamp('2020-07-27')
    before = next(d for d in baseline['decisions'] if d['date'] == str(date.date()))
    assert before['audit_active'] and before['audited_alpha'] > 0

    altered = original.copy(deep=True)
    altered.loc[date:, 'XLK'] = -.001
    altered.loc[date, 'XLK'] = -.4
    pd.testing.assert_frame_equal(original.loc[original.index < date],
                                  altered.loc[altered.index < date])
    # Patch module-local imports too, so cached originals cannot hide a leak.
    for module in (data, estimation, validation):
        monkeypatch.setattr(module, 'daily_returns', lambda: altered)
    assert estimation.daily_returns() is altered
    assert validation.daily_returns() is altered
    changed = validation.walk_forward(current, Assumptions())
    after = next(d for d in changed['decisions'] if d['date'] == str(date.date()))
    assert after == before
    assert changed['strategies']['do_nothing']['final_value'] != pytest.approx(
        baseline['strategies']['do_nothing']['final_value'])
    pd.testing.assert_frame_equal(original, data.load_prices().pct_change().dropna())
