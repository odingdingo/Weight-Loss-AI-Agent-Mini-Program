from app.constraints.rules import RULES, HealthConstraintRule


class ConstraintService:
    def match_rules(self, condition_names: list[str]) -> list[HealthConstraintRule]:
        matched: list[HealthConstraintRule] = []
        normalized = [name.lower() for name in condition_names]
        for rule in RULES:
            if any(alias.lower() in item for item in normalized for alias in rule.aliases):
                matched.append(rule)
        return matched

    def apply_summary(self, condition_names: list[str]) -> dict:
        rules = self.match_rules(condition_names)
        return {
            "matched_conditions": [rule.condition_key for rule in rules],
            "exercise_constraints": [item for rule in rules for item in rule.exercise_constraints],
            "diet_constraints": [item for rule in rules for item in rule.diet_constraints],
            "routine_constraints": [item for rule in rules for item in rule.routine_constraints],
            "risk_notes": [item for rule in rules for item in rule.risk_notes],
            "recommended_alternatives": [item for rule in rules for item in rule.recommended_alternatives],
        }

