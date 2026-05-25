import json
import logging
import re

from langchain_core.messages import HumanMessage, SystemMessage

from app.llm.factory import get_chat_model


logger = logging.getLogger(__name__)

KNOWN_CONDITION_NAMES = ["高血压", "糖尿病", "胃炎", "胃病", "膝关节不适", "膝盖痛"]
SEVERITY_KEYWORDS = {
    "mild": ["轻度", "轻微", "mild"],
    "moderate": ["中度", "moderate"],
    "severe": ["重度", "严重", "severe"],
}


def _message_content_to_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text", "")))
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(part for part in parts if part)
    return str(content or "")


class MedicalConditionExtractor:
    def extract(self, text: str) -> tuple[list[dict], str]:
        cleaned_text = text.strip()
        if not cleaned_text:
            return [], "fallback"

        try:
            response = get_chat_model().bind(temperature=0, timeout=30).invoke(
                [
                    SystemMessage(
                        content=(
                            "你是健康档案信息抽取器，只从用户自述文本中抽取基础疾病条目。"
                            "不要诊断，不要推断用户没有明确提到的疾病，不要给治疗建议。"
                            "只返回 JSON，不要 Markdown。JSON 格式为："
                            '{"conditions":[{"name":"疾病名称","notes":"原文依据或补充说明",'
                            '"severity":"mild|moderate|severe|null","is_active":true}]}。'
                            "severity 只有在文本明确出现轻度/中度/重度等描述时填写，否则为 null。"
                            "is_active 只有在文本明确表示已治愈、既往史、目前无该病时才为 false。"
                        ),
                    ),
                    HumanMessage(content=cleaned_text),
                ]
            )
            result = _message_content_to_text(response.content)
            logger.info("Medical condition LLM raw output: %s", result)
            conditions = self._parse_llm_result(result)
            if conditions:
                return conditions, "llm"
        except Exception as exc:
            logger.warning(
                "Medical condition LLM extraction failed; using fallback extractor: %s",
                exc,
            )

        return self.fallback_extract(cleaned_text), "fallback"

    def fallback_extract(self, text: str) -> list[dict]:
        items: list[dict] = []
        for line in re.split(r"[\n；;]+", text):
            line = line.strip()
            if not line:
                continue
            items.extend(self._parse_line(line))
        return self._dedupe(items)

    def _parse_line(self, text: str) -> list[dict]:
        separator_index = self._find_separator(text)
        if separator_index >= 0:
            name = text[:separator_index].strip()
            notes = text[separator_index + 1 :].strip() or None
            return [self._build_condition(name, notes, text)] if name else []

        matched_names = [name for name in KNOWN_CONDITION_NAMES if name in text]
        if matched_names:
            return [self._build_condition(name, text, text) for name in matched_names]

        return [self._build_condition(text, None, text)]

    def _find_separator(self, text: str) -> int:
        indexes = [text.find(separator) for separator in ("：", ":", "，", ",")]
        indexes = [index for index in indexes if index >= 0]
        return min(indexes) if indexes else -1

    def _build_condition(self, name: str, notes: str | None, source_text: str) -> dict:
        return {
            "name": self._clean_name(name),
            "notes": notes,
            "severity": self._extract_severity(source_text),
            "is_active": not self._looks_inactive(source_text),
        }

    def _parse_llm_result(self, text: str) -> list[dict]:
        payload = self._extract_json(text)
        raw_conditions = payload.get("conditions", [])
        if not isinstance(raw_conditions, list):
            return []

        conditions = []
        for item in raw_conditions:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            if not name:
                continue
            severity = item.get("severity")
            severity = severity if severity in {"mild", "moderate", "severe"} else None
            conditions.append(
                {
                    "name": self._clean_name(name),
                    "notes": str(item.get("notes") or "").strip() or None,
                    "severity": severity,
                    "is_active": bool(item.get("is_active", True)),
                }
            )
        return self._dedupe(conditions)

    def _extract_json(self, text: str) -> dict:
        cleaned = text.strip()
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end >= start:
            cleaned = cleaned[start : end + 1]
        payload = json.loads(cleaned)
        return payload if isinstance(payload, dict) else {}

    def _clean_name(self, name: str) -> str:
        cleaned = re.sub(r"^(有|患有|存在|自报|曾经|既往)", "", name.strip())
        return cleaned.strip(" ：:,，。")

    def _extract_severity(self, text: str) -> str | None:
        lowered = text.lower()
        for severity, keywords in SEVERITY_KEYWORDS.items():
            if any(keyword in lowered for keyword in keywords):
                return severity
        return None

    def _looks_inactive(self, text: str) -> bool:
        return any(keyword in text for keyword in ["已治愈", "已恢复", "既往史", "曾经", "目前无", "现在没有"])

    def _dedupe(self, conditions: list[dict]) -> list[dict]:
        seen: set[str] = set()
        result: list[dict] = []
        for condition in conditions:
            name = condition["name"]
            if not name or name in seen:
                continue
            seen.add(name)
            result.append(condition)
        return result
