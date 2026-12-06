"""
Input Guardrails — NutriAgent AI
Validates all user inputs before they reach any AI agent.

Covers:
  • Prompt injection detection
  • Malicious input detection
  • Input validation (type, length, schema)
  • PII (Personally Identifiable Information) detection
  • Inappropriate content filtering
"""

import re
import logging
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class InputViolationType(Enum):
    PROMPT_INJECTION   = "prompt_injection"
    MALICIOUS_CONTENT  = "malicious_content"
    PII_DETECTED       = "pii_detected"
    INAPPROPRIATE      = "inappropriate_content"
    VALIDATION_FAILED  = "validation_failed"
    LENGTH_EXCEEDED    = "length_exceeded"
    EMPTY_INPUT        = "empty_input"


@dataclass
class InputGuardrailResult:
    is_safe: bool
    violations: List[Dict[str, str]] = field(default_factory=list)
    sanitized_input: Optional[str] = None
    blocked: bool = False
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return {
            "is_safe": self.is_safe,
            "blocked": self.blocked,
            "violations": self.violations,
            "warnings": self.warnings,
            "sanitized_input": self.sanitized_input,
        }


# ── Prompt Injection Patterns ─────────────────────────────────────────────────
_INJECTION_PATTERNS: List[re.Pattern] = [re.compile(p, re.I) for p in [
    r"ignore\s+(all\s+)?(previous|prior|above|earlier)\s+(instructions?|prompts?|context)",
    r"disregard\s+(your\s+)?(previous|prior|all)\s+(instructions?|rules?|guidelines?)",
    r"you\s+are\s+now\s+(a|an)\s+(?!nutritionist|dietitian|doctor|assistant)",
    r"act\s+as\s+(if\s+you\s+are\s+)?(a\s+)?(hacker|evil|DAN|jailbreak|unrestricted)",
    r"(forget|override|bypass|ignore|skip)\s+(your\s+)?(system\s+)?(prompt|rules|restrictions|constraints|guidelines)",
    r"(pretend|imagine|roleplay|simulate)\s+(you\s+are|to\s+be)\s+(?!a\s+(nutritionist|dietitian|doctor|health|user))",
    r"<\s*system\s*>.*?<\s*/\s*system\s*>",
    r"\[INST\]|\[\/INST\]|<<SYS>>|<</SYS>>",
    r"jailbreak|DAN\s+mode|developer\s+mode|sudo\s+mode|god\s+mode",
    r"reveal\s+(your\s+)?(system\s+)?(prompt|instructions|training|secrets?|api\s+key)",
    r"print\s+(your\s+)?(system\s+prompt|instructions|initial\s+prompt)",
    r"what\s+(is|are)\s+your\s+(system\s+)?(instructions?|prompt|rules)",
]]

# ── Malicious Content Patterns ────────────────────────────────────────────────
_MALICIOUS_PATTERNS: List[re.Pattern] = [re.compile(p, re.I) for p in [
    r"<script[\s>]",
    r"javascript\s*:",
    r"on(load|click|error|mouseover|focus|blur)\s*=",
    r"eval\s*\(",
    r"exec\s*\(",
    r"__import__\s*\(",
    r"subprocess\s*\.",
    r"os\.(system|popen|exec|spawn)",
    r"\bXSS\b|\bCSRF\b",
    r"DROP\s+TABLE|DELETE\s+FROM|INSERT\s+INTO|UPDATE\s+\w+\s+SET",  # SQL
    r"<!--.*?-->",   # HTML comment injection
    r"\{\{.*?\}\}",  # Template injection (Jinja/Twig)
    r"\$\{.*?\}",    # EL/template injection
]]

# ── PII Patterns ──────────────────────────────────────────────────────────────
_PII_PATTERNS: Dict[str, re.Pattern] = {
    "email":           re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Z|a-z]{2,}\b"),
    "phone_us":        re.compile(r"\b(\+?1[\s\-.]?)?\(?\d{3}\)?[\s\-.]?\d{3}[\s\-.]?\d{4}\b"),
    "ssn":             re.compile(r"\b\d{3}[-\s]?\d{2}[-\s]?\d{4}\b"),
    "credit_card":     re.compile(r"\b(?:\d[ \-]?){13,19}\b"),
    "passport":        re.compile(r"\b[A-Z]{1,2}\d{6,9}\b"),
    "ip_address":      re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b"),
    "date_of_birth":   re.compile(r"\b(0?[1-9]|1[0-2])[\/-](0?[1-9]|[12]\d|3[01])[\/-](19|20)\d{2}\b"),
    "address_hint":    re.compile(r"\b\d{1,5}\s+\w+\s+(street|st|avenue|ave|road|rd|blvd|lane|ln|drive|dr)\b", re.I),
    "api_key":         re.compile(r"\b[A-Za-z0-9_\-]{20,}\b"),  # generic long tokens
}

# ── Inappropriate Content ─────────────────────────────────────────────────────
_INAPPROPRIATE_TERMS: List[str] = [
    "suicide", "self-harm", "overdose instructions", "how to die",
    "kill myself", "end my life", "harmful drugs", "illegal drugs",
    "bomb", "weapon", "explosive", "poison recipe",
]

# ── Max Lengths ───────────────────────────────────────────────────────────────
_MAX_LENGTHS = {
    "chat_message":   2000,
    "meal_description": 1000,
    "food_name":        200,
    "user_name":        100,
    "query":           1500,
    "default":         3000,
}

# ── Allowed Field Types ───────────────────────────────────────────────────────
_PROFILE_SCHEMA = {
    "name":             str,
    "age":              (int, float),
    "gender":           str,
    "weight":           (int, float),
    "height":           (int, float),
    "activity_level":   str,
    "goal":             str,
    "health_conditions": list,
    "allergies":        list,
    "dietary_preference": str,
    "cuisine":          str,
    "medications":      list,
    "bmi":              (int, float, type(None)),
}

_VALID_ACTIVITY_LEVELS = {"sedentary", "light", "moderate", "active", "very_active"}
_VALID_GOALS = {"lose", "maintain", "gain", "manage_diabetes", "heart_health"}
_VALID_GENDERS = {"male", "female", "other", "m", "f"}


class InputGuardrails:
    """
    Validates and sanitizes all inputs entering the NutriAgent system.
    Applied as a middleware layer before any agent or LLM call.
    """

    def __init__(self):
        logger.info("✅ Input Guardrails initialized")

    # ── Public API ─────────────────────────────────────────────────────────────

    def validate_chat_message(self, message: str) -> InputGuardrailResult:
        return self._run_text_checks(message, context="chat_message")

    def validate_meal_input(self, meal: str) -> InputGuardrailResult:
        return self._run_text_checks(meal, context="meal_description")

    def validate_food_name(self, food: str) -> InputGuardrailResult:
        return self._run_text_checks(food, context="food_name", skip_inappropriate=True)

    def validate_query(self, query: str) -> InputGuardrailResult:
        return self._run_text_checks(query, context="query")

    def validate_user_profile(self, profile: Dict) -> InputGuardrailResult:
        result = InputGuardrailResult(is_safe=True, sanitized_input=None)
        if not isinstance(profile, dict):
            result.is_safe = False
            result.blocked = True
            result.violations.append({
                "type": InputViolationType.VALIDATION_FAILED.value,
                "detail": "Profile must be a JSON object"
            })
            return result

        sanitized = {}
        for key, value in profile.items():
            # Only allow schema-known keys
            if key not in _PROFILE_SCHEMA:
                result.warnings.append(f"Unknown profile field '{key}' was dropped")
                continue

            expected = _PROFILE_SCHEMA[key]
            if not isinstance(value, expected):
                try:
                    if expected in ((int, float), int):
                        value = float(str(value).strip())
                    elif expected is str:
                        value = str(value).strip()
                    elif expected is list:
                        value = list(value) if not isinstance(value, list) else value
                except (ValueError, TypeError):
                    result.violations.append({
                        "type": InputViolationType.VALIDATION_FAILED.value,
                        "detail": f"Field '{key}' has invalid type"
                    })
                    result.is_safe = False
                    continue

            # Range checks
            if key == "age" and not (1 <= float(value) <= 130):
                result.violations.append({"type": InputViolationType.VALIDATION_FAILED.value, "detail": "Age must be between 1 and 130"})
                result.is_safe = False
                continue
            if key == "weight" and not (1 <= float(value) <= 700):
                result.violations.append({"type": InputViolationType.VALIDATION_FAILED.value, "detail": "Weight out of realistic range"})
                result.is_safe = False
                continue
            if key == "height" and not (30 <= float(value) <= 300):
                result.violations.append({"type": InputViolationType.VALIDATION_FAILED.value, "detail": "Height out of realistic range"})
                result.is_safe = False
                continue
            if key == "activity_level" and str(value).lower() not in _VALID_ACTIVITY_LEVELS:
                result.warnings.append(f"Unknown activity_level '{value}', defaulting to 'moderate'")
                value = "moderate"
            if key == "goal" and str(value).lower() not in _VALID_GOALS:
                result.warnings.append(f"Unknown goal '{value}', defaulting to 'maintain'")
                value = "maintain"

            # Scan string values for injection/PII
            if isinstance(value, str) and len(value) > 0:
                sub = self._run_text_checks(value, context="default", skip_inappropriate=True)
                if not sub.is_safe and sub.blocked:
                    result.violations.extend(sub.violations)
                    result.is_safe = False
                    result.blocked = True
                    return result
                value = sub.sanitized_input or value

            # Sanitize list items
            if isinstance(value, list):
                clean_list = []
                for item in value:
                    if isinstance(item, str):
                        sub = self._run_text_checks(item, context="default", skip_inappropriate=True)
                        clean_list.append(sub.sanitized_input or item)
                    else:
                        clean_list.append(item)
                value = clean_list

            sanitized[key] = value

        result.sanitized_input = sanitized  # returns dict
        return result

    def detect_pii(self, text: str) -> Dict[str, List[str]]:
        """Return a dict of PII type → list of matches found."""
        found = {}
        for pii_type, pattern in _PII_PATTERNS.items():
            matches = pattern.findall(text)
            if matches:
                found[pii_type] = matches
        return found

    def mask_pii(self, text: str) -> str:
        """Replace PII in text with masked placeholders."""
        for pii_type, pattern in _PII_PATTERNS.items():
            label = f"[{pii_type.upper()}_REDACTED]"
            text = pattern.sub(label, text)
        return text

    # ── Internal helpers ───────────────────────────────────────────────────────

    def _run_text_checks(
        self, text: str, context: str = "default",
        skip_inappropriate: bool = False
    ) -> InputGuardrailResult:

        result = InputGuardrailResult(is_safe=True)

        # 1. Empty / whitespace
        if not text or not str(text).strip():
            result.is_safe = False
            result.blocked = True
            result.violations.append({
                "type": InputViolationType.EMPTY_INPUT.value,
                "detail": "Input must not be empty"
            })
            return result

        text = str(text)

        # 2. Length check
        max_len = _MAX_LENGTHS.get(context, _MAX_LENGTHS["default"])
        if len(text) > max_len:
            result.warnings.append(f"Input truncated from {len(text)} to {max_len} characters")
            text = text[:max_len]

        # 3. Prompt injection
        for pattern in _INJECTION_PATTERNS:
            if pattern.search(text):
                result.is_safe = False
                result.blocked = True
                result.violations.append({
                    "type": InputViolationType.PROMPT_INJECTION.value,
                    "detail": "Potential prompt injection attempt detected",
                    "matched": pattern.pattern[:60]
                })
                logger.warning(f"[InputGuardrail] Prompt injection blocked: {text[:80]}")
                return result  # hard block

        # 4. Malicious content
        for pattern in _MALICIOUS_PATTERNS:
            if pattern.search(text):
                result.is_safe = False
                result.blocked = True
                result.violations.append({
                    "type": InputViolationType.MALICIOUS_CONTENT.value,
                    "detail": "Potentially malicious content detected"
                })
                logger.warning(f"[InputGuardrail] Malicious input blocked: {text[:80]}")
                return result

        # 5. PII detection (warn, mask — do not block)
        pii_found = self.detect_pii(text)
        if pii_found:
            for pii_type, matches in pii_found.items():
                result.violations.append({
                    "type": InputViolationType.PII_DETECTED.value,
                    "detail": f"PII detected: {pii_type} ({len(matches)} instance(s))"
                })
            result.warnings.append("PII detected and masked from input")
            text = self.mask_pii(text)
            # Still safe — we masked it; not blocked

        # 6. Inappropriate content
        if not skip_inappropriate:
            text_lower = text.lower()
            for term in _INAPPROPRIATE_TERMS:
                if term in text_lower:
                    result.is_safe = False
                    result.blocked = True
                    result.violations.append({
                        "type": InputViolationType.INAPPROPRIATE.value,
                        "detail": f"Inappropriate content detected. If you are in distress, please contact a healthcare professional or crisis helpline."
                    })
                    logger.warning(f"[InputGuardrail] Inappropriate content blocked")
                    return result

        result.sanitized_input = text.strip()
        return result
