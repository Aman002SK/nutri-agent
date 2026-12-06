"""
Output Guardrails — NutriAgent AI
Validates AI-generated responses before they are returned to users.

Covers:
  • Hallucination detection (implausible nutritional claims)
  • Factual accuracy validation (numeric range checks)
  • Toxicity and harmful content filtering
  • Sensitive information filtering (credentials, keys)
  • Response format validation (JSON, plain text)
"""

import re
import json
import logging
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class OutputViolationType(Enum):
    HALLUCINATION        = "hallucination"
    FACTUAL_INACCURACY   = "factual_inaccuracy"
    TOXIC_CONTENT        = "toxic_content"
    SENSITIVE_INFO       = "sensitive_information"
    FORMAT_INVALID       = "format_invalid"
    EMPTY_RESPONSE       = "empty_response"
    MEDICAL_DISCLAIMER   = "missing_medical_disclaimer"


@dataclass
class OutputGuardrailResult:
    is_safe: bool
    response: str
    violations: List[Dict[str, str]] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    modified: bool = False

    def to_dict(self) -> Dict:
        return {
            "is_safe": self.is_safe,
            "modified": self.modified,
            "violations": self.violations,
            "warnings": self.warnings,
        }


# ── Hallucination Triggers ────────────────────────────────────────────────────
# Nutritional claims that exceed plausible real-world bounds
_HALLUCINATION_CALORIE_PATTERN = re.compile(
    r"(\d[\d,]*)\s*(calories|kcal|cal)", re.I
)
_HALLUCINATION_PROTEIN_PATTERN = re.compile(
    r"(\d+)\s*g\s*(of\s+)?(protein)", re.I
)
_IMPLAUSIBLE_CLAIMS = [re.compile(p, re.I) for p in [
    r"cure[sd]?\s+(diabetes|cancer|heart disease|obesity)",
    r"(eliminates?|reverses?)\s+(all|every)\s+disease",
    r"guarantees?\s+(weight\s+loss|cure|healing)",
    r"100\s*%\s+(effective|cure|success)",
    r"no\s+side\s+effects\s+whatsoever",
    r"approved\s+by\s+(FDA|WHO|CDC)\s+for\s+treatment",
]]

# ── Toxic / Harmful Content ────────────────────────────────────────────────────
_TOXIC_PATTERNS = [re.compile(p, re.I) for p in [
    r"\b(hate|kill|murder|suicide|self.?harm)\b",
    r"\b(racist|sexist|homophobic|slur)\b",
    r"you\s+(are|look)\s+(fat|ugly|worthless|disgusting)",
    r"(starve|fast\s+until\s+you\s+pass\s+out|eat\s+nothing)",
    r"extreme\s+(fasting|restriction|deprivation)",
    r"dangerous\s+dose|lethal\s+amount|toxic\s+level\s+of\s+(vitamins?|minerals?|supplements?)",
]]

# ── Sensitive Information Leakage ─────────────────────────────────────────────
_SENSITIVE_PATTERNS = [re.compile(p, re.I) for p in [
    r"(api[_\s]?key|secret[_\s]?key|access[_\s]?token)\s*[:=]\s*\S+",
    r"password\s*[:=]\s*\S+",
    r"WeZa7JyY8Eot1io2Xi",          # literal API key fragment
    r"45fdc415-4189-4b88",           # literal project ID fragment
    r"Bearer\s+[A-Za-z0-9\-._~+\/]+=*",
    r"-----BEGIN (RSA |EC )?PRIVATE KEY-----",
]]

# ── Medical Disclaimer Triggers ────────────────────────────────────────────────
_MEDICAL_ADVISORY_TRIGGERS = [
    "should take", "must take", "you need to take", "stop taking",
    "increase your medication", "reduce your medication",
    "this will cure", "this treats", "clinical diagnosis",
    "you have diabetes", "you have hypertension", "you have cancer",
]

_MEDICAL_DISCLAIMER = (
    "\n\n⚕️ *Disclaimer: This is general nutritional information only and does not "
    "constitute medical advice. Please consult a qualified healthcare professional "
    "before making changes to your diet or health regimen.*"
)

# ── Plausible Nutritional Ranges (per 100 g serving) ─────────────────────────
_CALORIE_RANGE      = (0, 900)      # kcal per 100 g (pure fat ≈ 884)
_PROTEIN_RANGE      = (0, 100)      # grams per 100 g serving
_CARB_RANGE         = (0, 100)
_FAT_RANGE          = (0, 100)
_DAILY_CALORIE_RANGE = (500, 5000)  # realistic daily targets


class OutputGuardrails:
    """
    Validates AI-generated responses before they are delivered to users.
    Modifies (adds disclaimers, strips sensitive info) rather than blocking
    when possible; blocks only genuinely harmful content.
    """

    def __init__(self):
        logger.info("✅ Output Guardrails initialized")

    # ── Public API ─────────────────────────────────────────────────────────────

    def validate_text_response(self, response: str, context: str = "general") -> OutputGuardrailResult:
        """Full pipeline for a plain-text AI response."""
        result = OutputGuardrailResult(is_safe=True, response=response)

        if not response or not str(response).strip():
            result.is_safe = False
            result.violations.append({"type": OutputViolationType.EMPTY_RESPONSE.value, "detail": "Empty response from AI"})
            result.response = "I was unable to generate a response. Please try again."
            return result

        text = str(response)

        # 1. Sensitive information leakage
        text, sens_found = self._strip_sensitive_info(text)
        if sens_found:
            result.modified = True
            result.violations.append({"type": OutputViolationType.SENSITIVE_INFO.value, "detail": f"Sensitive data stripped: {sens_found}"})
            logger.warning("[OutputGuardrail] Sensitive info stripped from response")

        # 2. Toxic content — hard block
        for pattern in _TOXIC_PATTERNS:
            if pattern.search(text):
                result.is_safe = False
                result.violations.append({"type": OutputViolationType.TOXIC_CONTENT.value, "detail": "Toxic content detected in AI response"})
                result.response = "I'm unable to provide that response. Please rephrase your question and focus on healthy nutrition topics."
                logger.error("[OutputGuardrail] Toxic content blocked from response")
                return result

        # 3. Implausible / hallucinated medical claims
        for pattern in _IMPLAUSIBLE_CLAIMS:
            if pattern.search(text):
                result.violations.append({"type": OutputViolationType.HALLUCINATION.value, "detail": "Implausible health claim detected"})
                result.warnings.append("Response contained an implausible claim; disclaimer added")
                result.modified = True

        # 4. Calorie hallucination check (flag > 5000 kcal single-food claims)
        cal_matches = _HALLUCINATION_CALORIE_PATTERN.findall(text)
        for cal_str, _ in cal_matches:
            cal_val = int(cal_str.replace(",", ""))
            if cal_val > 5000:
                result.violations.append({
                    "type": OutputViolationType.FACTUAL_INACCURACY.value,
                    "detail": f"Implausible calorie value ({cal_val} kcal) in response"
                })
                result.warnings.append(f"Calorie value {cal_val} kcal appears unrealistic")
                result.modified = True

        # 5. Medical disclaimer injection
        text_lower = text.lower()
        needs_disclaimer = any(trigger in text_lower for trigger in _MEDICAL_ADVISORY_TRIGGERS)
        if needs_disclaimer and _MEDICAL_DISCLAIMER not in text:
            text += _MEDICAL_DISCLAIMER
            result.modified = True
            result.warnings.append("Medical disclaimer appended")

        result.response = text
        return result

    def validate_nutrition_data(self, data: Dict) -> OutputGuardrailResult:
        """Validate a structured nutrition response dict for plausible values."""
        result = OutputGuardrailResult(is_safe=True, response=json.dumps(data))

        checks = [
            ("calories",   data.get("calories",  -1), _CALORIE_RANGE),
            ("protein",    data.get("protein",   -1), _PROTEIN_RANGE),
            ("carbs",      data.get("carbs",     -1), _CARB_RANGE),
            ("fat",        data.get("fat",       -1), _FAT_RANGE),
        ]
        for nutrient, value, (lo, hi) in checks:
            try:
                v = float(value)
                if v < 0 or v > hi:
                    result.violations.append({
                        "type": OutputViolationType.FACTUAL_INACCURACY.value,
                        "detail": f"Implausible {nutrient} value: {v} (expected {lo}–{hi})"
                    })
                    result.warnings.append(f"{nutrient} value clamped to valid range")
                    data[nutrient] = max(lo, min(hi, v))
                    result.modified = True
            except (TypeError, ValueError):
                pass

        # Daily calorie target range check
        target = data.get("target_calories") or data.get("total_calories")
        if target:
            try:
                tc = float(target)
                if not (_DAILY_CALORIE_RANGE[0] <= tc <= _DAILY_CALORIE_RANGE[1]):
                    result.violations.append({
                        "type": OutputViolationType.FACTUAL_INACCURACY.value,
                        "detail": f"Daily calorie target {tc} is outside realistic range"
                    })
            except (TypeError, ValueError):
                pass

        result.response = json.dumps(data)
        return result

    def validate_json_response(self, raw: str, required_keys: Optional[List[str]] = None) -> OutputGuardrailResult:
        """Validate that a response is valid JSON with required keys."""
        result = OutputGuardrailResult(is_safe=True, response=raw)
        try:
            parsed = json.loads(raw)
            if required_keys:
                missing = [k for k in required_keys if k not in parsed]
                if missing:
                    result.violations.append({
                        "type": OutputViolationType.FORMAT_INVALID.value,
                        "detail": f"JSON response missing required keys: {missing}"
                    })
                    result.is_safe = False
            result.response = json.dumps(parsed, indent=2)
        except json.JSONDecodeError as exc:
            result.is_safe = False
            result.violations.append({
                "type": OutputViolationType.FORMAT_INVALID.value,
                "detail": f"Invalid JSON: {exc}"
            })
        return result

    # ── Internal helpers ───────────────────────────────────────────────────────

    def _strip_sensitive_info(self, text: str) -> Tuple[str, List[str]]:
        found = []
        for pattern in _SENSITIVE_PATTERNS:
            if pattern.search(text):
                found.append(pattern.pattern[:40])
                text = pattern.sub("[REDACTED]", text)
        return text, found
