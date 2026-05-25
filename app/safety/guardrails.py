SAFETY_DISCLAIMER = "以下内容仅用于日常生活方式管理，不构成诊断、治疗或用药建议。"


def with_health_disclaimer(answer: str) -> str:
    return f"{SAFETY_DISCLAIMER}\n\n{answer}"

