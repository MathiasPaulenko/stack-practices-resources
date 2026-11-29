"""Continuous access evaluation as described in the Zero Trust guide.

Scores a request's context and returns an access decision:
allow, step-up authentication, or deny.
"""

from dataclasses import dataclass


@dataclass
class Context:
    location: str
    device_trust_score: float
    time_of_day: str


@dataclass
class User:
    id: str
    usual_location: str
    working_hours: set


def evaluate_access(user: User, context: Context) -> str:
    """Return 'allow', 'step-up', or 'deny' for a request."""
    risk_score = 0

    if context.location != user.usual_location:
        risk_score += 30
    if context.device_trust_score < 0.8:
        risk_score += 40
    if context.time_of_day not in user.working_hours:
        risk_score += 20

    if risk_score > 50:
        return "deny"
    if risk_score > 20:
        return "step-up"
    return "allow"


if __name__ == "__main__":
    user = User(id="u-42", usual_location="AR-BA", working_hours={"09", "10", "11", "14", "15", "16"})
    cases = [
        Context("AR-BA", 0.95, "10"),      # normal day -> allow
        Context("US-NY", 0.95, "10"),      # new location -> step-up
        Context("AR-BA", 0.50, "10"),      # untrusted device -> step-up
        Context("US-NY", 0.40, "03"),      # everything wrong -> deny
    ]
    for c in cases:
        print(f"{c} -> {evaluate_access(user, c)}")
