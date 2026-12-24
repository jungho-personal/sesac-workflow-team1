"""최종 답변의 판정값으로 가상 여론 점수를 계산합니다."""

SCORES = {
    "admission": 15,
    "empathy": 10,
    "prevention": 15,
    "evasion": -15,
    "contradiction": -20,
    "aggression": -20,
}


def calculate_reaction(evaluation: dict[str, bool]) -> int:
    """여섯 판정값을 검증하고 0~100점의 여론 점수를 돌려줍니다."""
    if not isinstance(evaluation, dict) or any(
        key not in evaluation or type(evaluation[key]) is not bool for key in SCORES
    ):
        raise ValueError("여섯 항목의 불리언 판정값을 확인해 주세요.")

    score = 50 + sum(points for key, points in SCORES.items() if evaluation[key])
    return max(0, min(100, score))
