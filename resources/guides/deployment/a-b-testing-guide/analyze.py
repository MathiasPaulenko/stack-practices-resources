# Experiment result analysis (two-proportion z-test)
# Requires: statsmodels — proportions_ztest lives there, not in scipy.
from statsmodels.stats.proportion import proportions_ztest


def analyze_experiment(control_converted: int, control_total: int,
                       treatment_converted: int, treatment_total: int) -> dict:
    """Run a two-proportion z-test and return rates, lift and p-value."""
    control_rate = control_converted / control_total
    treatment_rate = treatment_converted / treatment_total

    z_stat, p_value = proportions_ztest(
        [control_converted, treatment_converted],
        [control_total, treatment_total]
    )

    diff = treatment_rate - control_rate
    se = (control_rate * (1 - control_rate) / control_total
          + treatment_rate * (1 - treatment_rate) / treatment_total) ** 0.5
    ci = (diff - 1.96 * se, diff + 1.96 * se)

    return {
        "control_rate": control_rate,
        "treatment_rate": treatment_rate,
        "relative_lift": diff / control_rate,
        "absolute_lift_pp": diff * 100,
        "z_stat": z_stat,
        "p_value": p_value,
        "ci_95_pp": (ci[0] * 100, ci[1] * 100),
        "significant": p_value < 0.05
    }


if __name__ == "__main__":
    # Same counts as the worked example in the guide:
    # checkout experiment, 50/50 split after two weeks.
    result = analyze_experiment(
        control_converted=1305, control_total=6509,
        treatment_converted=1450, treatment_total=6509
    )
    print(result)
