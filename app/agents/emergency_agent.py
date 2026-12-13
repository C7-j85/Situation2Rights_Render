"""Emergency Assessment Agent: runs BEFORE any lengthy analysis and its guidance is shown immediately."""
from app.emergency.urgency_classifier import UrgencyAssessment, classify


def run(text: str) -> UrgencyAssessment:
    return classify(text)
