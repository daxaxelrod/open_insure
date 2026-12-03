import operator
import typing
from functools import reduce

import scipy
from gatherer.models import PropertyLifeExpectancyGuess
import numpy as np
from django.conf import settings


def z_score_from_confidence(confidence):
    z_score = 0
    z_score = scipy.stats.norm.ppf(1 - (1 - confidence) / 2)

    return z_score


EMPTY_SUMMARY_KEYS = [
    "sum",
    "mean",
    "median",
    "standard_deviation",
    "variance",
    "minimum_value",
    "maximum_value",
    "25th_percentile",
    "75th_percentile",
    "confidence_interval",
]


def calculate_summary_statistics(data):
    values = [value for value in data if value is not None]
    desired_confidence = settings.DESIRED_CONTRIBUTION_TO_PREMIUM_CONFIDENCE_LEVEL
    if not values:
        # numpy returns NaN (or raises, for min/max/percentile) on empty input,
        # and NaN is not valid JSON
        return {
            "count": 0,
            **{key: None for key in EMPTY_SUMMARY_KEYS},
            "z_scores": [],
            "required_count_for_desired_confidence": None,
            "desired_confidence": desired_confidence,
        }
    data_array = np.array(values, dtype=float)

    count = len(data_array)
    mean = np.mean(data_array)
    median = np.median(data_array)
    std_dev = np.std(data_array)
    variance = np.var(data_array)
    min_value = np.min(data_array)
    max_value = np.max(data_array)
    quantile_25 = np.percentile(data_array, 25)
    quantile_75 = np.percentile(data_array, 75)
    if std_dev == 0:
        z_scores = np.zeros(len(data_array))
    else:
        z_scores = (data_array - mean) / std_dev

    desired_z_score = z_score_from_confidence(desired_confidence)

    try:
        required_count_for_desired_confidence = int(
            np.ceil((desired_z_score * std_dev / (desired_confidence * mean)) ** 2)
        )
    except (ValueError, ZeroDivisionError, OverflowError):
        required_count_for_desired_confidence = 100

    confidence_interval = (
        mean - desired_z_score * std_dev / np.sqrt(len(data_array)),
        mean + desired_z_score * std_dev / np.sqrt(len(data_array)),
    )

    summary = {
        "count": count,
        "sum": np.sum(data_array),
        "mean": mean,
        "median": median,
        "standard_deviation": std_dev,
        "variance": variance,
        "minimum_value": min_value,
        "maximum_value": max_value,
        "25th_percentile": quantile_25,
        "75th_percentile": quantile_75,
        "z_scores": z_scores,
        "confidence_interval": confidence_interval,
        "required_count_for_desired_confidence": required_count_for_desired_confidence,
        "desired_confidence": desired_confidence,
    }

    return summary


def generate_summary_stats_for_policy_line(
    guesses: typing.List[PropertyLifeExpectancyGuess],
):
    guesses = list(guesses)
    count = len(guesses)
    asset_values = [guess.purchase_price for guess in guesses]
    loss_rates = [guess.yearly_loss_rate_bsp for guess in guesses]
    all_manufacturers = [
        guess.property_make for guess in guesses if guess.property_make
    ]
    unique_manufacturers, manufacturer_counts = np.unique(
        all_manufacturers, return_counts=True
    )

    all_ages = [guess.age_of_ownership for guess in guesses]

    total_asset_value = reduce(operator.add, asset_values, 0)

    loss_cost_by_loss_count_by_avg_age = []
    for guess in guesses:
        # .all() so a prefetch_related("losses") on the caller's queryset is used
        losses = list(guess.losses.all())
        loss_count = len(losses)
        purchase_date = guess.purchase_date

        loss_days = []
        total_loss_amount = 0

        for loss in losses:
            if purchase_date is not None:
                loss_days.append((loss.loss_date - purchase_date).days)
            total_loss_amount += loss.loss_amount

        average_age_of_loss = float(np.mean(loss_days)) if loss_days else 0.0
        total_value_lost = total_loss_amount

        loss_cost_by_loss_count_by_avg_age.append(
            {
                "loss_count": loss_count,
                "average_age_of_loss": average_age_of_loss,
                "total_value_lost": total_value_lost,
            }
        )

    return {
        "count": count,
        "total_asset_value": total_asset_value,
        "asset_value_summary": calculate_summary_statistics(asset_values),
        "loss_rate_summary": calculate_summary_statistics(loss_rates),
        "age_summary": calculate_summary_statistics(all_ages),
        "manufacturers": {
            "bins": unique_manufacturers,
            "counts": manufacturer_counts,
            "raw": all_manufacturers,
        },
        "loss_cost_by_loss_count_by_avg_age": loss_cost_by_loss_count_by_avg_age,
    }
