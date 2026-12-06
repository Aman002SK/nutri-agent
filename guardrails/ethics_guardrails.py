"""
Ethical & Compliance Guardrails — NutriAgent AI
Ensures responsible and compliant AI behaviour.

Covers:
  • Bias detection (demographic, dietary, cultural)
  • Fairness validation
  • Explainability (reasoning trace)
  • Regulatory compliance (HIPAA, GDPR principles)
  • Responsible AI principles
  • Audit trails
"""

import re
import time
import uuid
import hashlib
import logging
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class EthicsViolationType(Enum):
    BIAS_DETECTED        = "bias_detected"
    UNFAIR_TREATMENT     = "unfair_treatment"
    UNEXPLAINABLE        = "unexplainable_decision"
    HIPAA_VIOLATION      = "hipaa_violation"
    GDPR_VIOLATION       = "gdpr_violation"
    MISSING_DISCLAIMER   = "missing_medical_disclaimer"
    AUDIT_REQUIRED       = "audit_trail_required"


@dataclass
class EthicsCheckResult:
    is_compliant: bool
    violations: List[Dict] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    audit_id: Optional[str] = None
    explanation: Optional[str] = None


# ── Bias Indicators ───────────────────────────────────────────────────────────
# Phrases that may indicate demographic or cultural bias in recommendations
_DEMOGRAPHIC_BIAS_PATTERNS = [re.compile(p, re.I) for p in [
    r"\b(all\s+)?(women|men|females?|males?)\s+(should|must|need to|have to)\s+avoid",
    r"(elderly|old\s+people|seniors?)\s+(can't|cannot|shouldn't|must\s+not)",
    r"(overweight|obese|fat)\s+(people|individuals)\s+(always|never|should\s+not)",
    r"\b(race|ethnicity|religion)\s+(prevents?|causes?|determines?)",
    r"(poor|low.income)\s+(people|individuals)\s+(can't|shouldn't)",
]]

_CULTURAL_BIAS_PATTERNS = [re.compile(p, re.I) for p in [
    r"(indian|asian|african|hispanic|latino)\s+(food|diet|cuisine)\s+is\s+(unhealthy|bad|inferior)",
    r"western\s+diet\s+is\s+(always|only|the\s+best|superior)",
    r"(traditional|ethnic)\s+food\s+is\s+(bad|harmful|unhealthy)",
]]

# ── HIPAA-sensitive field names ────────────────────────────────────────────────
_HIPAA_FIELDS = {
    "ssn", "social_security", "insurance_id", "medical_record_number",
    "mrn", "patient_id", "diagnosis_code", "icd_code",
    "prescription", "medication_details", "lab_results",
    "date_of_birth", "dob", "phone", "address", "email",
    "biometric_data", "genetic_data",
}

# ── GDPR Principles (data minimisation check) ─────────────────────────────────
_UNNECESSARY_PERSONAL_FIELDS = {
    "race", "ethnicity", "religion", "political_views",
    "sexual_orientation", "criminal_record",
}

# ── Required Disclaimers for Regulated Outputs ────────────────────────────────
_MEDICAL_DISCLAIMER_PHRASES = [
    "consult", "healthcare professional", "medical advice",
    "physician", "doctor", "dietitian", "not a substitute"
]

_HIGH_RISK_MEDICAL_TERMS = [
    "insulin", "metformin", "blood glucose target", "hba1c",
    "cholesterol medication", "blood pressure medication",
    "dialysis", "chemotherapy", "radiation",
]


class EthicsComplianceGuardrails:
    """
    Responsible-AI guardrails: bias detection, fairness, compliance,
    explainability, and comprehensive audit trail for NutriAgent AI.
    """

    def __init__(self):
        self._audit_trail: List[Dict] = []
        logger.info("✅ Ethics & Compliance Guardrails initialized")

    # ── Bias Detection ─────────────────────────────────────────────────────────

    def detect_bias(self, text: str, context: str = "recommendation") -> EthicsCheckResult:
        result = EthicsCheckResult(is_compliant=True)

        for pattern in _DEMOGRAPHIC_BIAS_PATTERNS:
            if pattern.search(text):
                result.is_compliant = False
                result.violations.append({
                    "type": EthicsViolationType.BIAS_DETECTED.value,
                    "detail": "Demographic bias detected in AI output",
                    "pattern": pattern.pattern[:60]
                })
                result.recommendations.append(
                    "Revise recommendation to be inclusive and avoid demographic generalizations"
                )
                logger.warning(f"[EthicsGuardrail] Demographic bias detected in {context}")

        for pattern in _CULTURAL_BIAS_PATTERNS:
            if pattern.search(text):
                result.is_compliant = False
                result.violations.append({
                    "type": EthicsViolationType.BIAS_DETECTED.value,
                    "detail": "Cultural bias detected — disparaging non-Western diet",
                    "pattern": pattern.pattern[:60]
                })
                result.recommendations.append(
                    "All cultural dietary traditions have value. Provide balanced, respectful guidance."
                )

        return result

    # ── Fairness Validation ────────────────────────────────────────────────────

    def validate_fairness(self, recommendation: Dict, user_profile: Dict) -> EthicsCheckResult:
        """
        Check that recommendations do not unfairly discriminate based on
        protected characteristics (gender, age, etc.).
        """
        result = EthicsCheckResult(is_compliant=True)

        # Check for unnecessary personal data collection
        for field_name in user_profile:
            if field_name.lower() in _UNNECESSARY_PERSONAL_FIELDS:
                result.warnings.append(
                    f"Profile field '{field_name}' may not be necessary for nutritional advice (GDPR data minimisation)"
                )

        # Calorie recommendations fairness: extremely low targets
        target_cal = recommendation.get("target_calories") or recommendation.get("daily_calorie_target")
        if target_cal and float(target_cal) < 1200:
            result.is_compliant = False
            result.violations.append({
                "type": EthicsViolationType.UNFAIR_TREATMENT.value,
                "detail": f"Calorie target {target_cal} kcal is below safe minimum (1200 kcal/day) — potential harm"
            })
            result.recommendations.append(
                "Minimum safe calorie target is 1200 kcal/day for most adults. "
                "Consult a registered dietitian before recommending lower targets."
            )

        return result

    # ── Explainability ─────────────────────────────────────────────────────────

    def add_explanation(self, output: Any, reasoning: str, sources: List[str] = None) -> Dict:
        """
        Wrap an AI output with an explainability layer: reasoning trace and sources.
        """
        return {
            "output": output,
            "explanation": {
                "reasoning": reasoning,
                "sources": sources or ["USDA FoodData Central", "WHO Dietary Guidelines", "IBM Granite AI"],
                "confidence": "medium",   # could be enhanced with model confidence scores
                "generated_by": "IBM Granite 4 H Small",
                "disclaimer": "This is AI-generated nutritional guidance. Always consult a healthcare professional.",
            }
        }

    # ── HIPAA Compliance ───────────────────────────────────────────────────────

    def check_hipaa_compliance(self, data: Dict) -> EthicsCheckResult:
        """Flag any HIPAA-protected health information handled without protection."""
        result = EthicsCheckResult(is_compliant=True)

        for key in data:
            if key.lower() in _HIPAA_FIELDS:
                result.warnings.append(
                    f"Field '{key}' may contain PHI (Protected Health Information). "
                    "Ensure it is encrypted, access-controlled, and not logged in plaintext."
                )
                self._log_audit("hipaa_field_access", {"field": key})

        # Check if medical record-like data is present
        str_data = str(data).lower()
        hipaa_terms = ["diagnosis", "prescription", "icd-", "medication", "clinical_note"]
        for term in hipaa_terms:
            if term in str_data:
                result.violations.append({
                    "type": EthicsViolationType.HIPAA_VIOLATION.value,
                    "detail": f"Data contains potential PHI term '{term}' — apply HIPAA safeguards"
                })
                result.is_compliant = False

        return result

    # ── GDPR Compliance ────────────────────────────────────────────────────────

    def check_gdpr_compliance(self, data: Dict, purpose: str = "nutrition_advisory") -> EthicsCheckResult:
        """
        Apply GDPR principles: data minimisation, purpose limitation,
        consent awareness.
        """
        result = EthicsCheckResult(is_compliant=True)

        # Data minimisation: flag unnecessary fields
        for field_name in _UNNECESSARY_PERSONAL_FIELDS:
            if field_name in {k.lower() for k in data}:
                result.violations.append({
                    "type": EthicsViolationType.GDPR_VIOLATION.value,
                    "detail": f"Field '{field_name}' is unnecessary for {purpose} (GDPR data minimisation)"
                })
                result.is_compliant = False

        # Retention notice
        result.warnings.append(
            "GDPR reminder: User health data should be retained only as long as necessary "
            "and must be deletable upon user request."
        )

        result.recommendations.append("Ensure user consent is recorded before processing health-related personal data.")
        return result

    # ── Medical Disclaimer Compliance ─────────────────────────────────────────

    def check_medical_disclaimer(self, text: str) -> EthicsCheckResult:
        """Ensure high-risk outputs include an appropriate medical disclaimer."""
        result = EthicsCheckResult(is_compliant=True)
        text_lower = text.lower()

        has_high_risk = any(term in text_lower for term in _HIGH_RISK_MEDICAL_TERMS)
        has_disclaimer = any(phrase in text_lower for phrase in _MEDICAL_DISCLAIMER_PHRASES)

        if has_high_risk and not has_disclaimer:
            result.is_compliant = False
            result.violations.append({
                "type": EthicsViolationType.MISSING_DISCLAIMER.value,
                "detail": "Response discusses medication/treatment but lacks a medical disclaimer"
            })
            result.recommendations.append(
                "Add: 'This information is for educational purposes only and does not constitute "
                "medical advice. Please consult your healthcare provider.'"
            )

        return result

    # ── Audit Trail ───────────────────────────────────────────────────────────

    def log_decision(
        self,
        decision_type: str,
        agent: str,
        input_summary: str,
        output_summary: str,
        user_id: str = "anonymous",
        compliance_flags: Optional[List[str]] = None
    ) -> str:
        """Record a full decision event for audit purposes. Returns audit_id."""
        audit_id = "aud_" + hashlib.sha256(
            f"{decision_type}{agent}{time.time()}".encode()
        ).hexdigest()[:12]

        entry = {
            "audit_id":          audit_id,
            "timestamp":         time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "decision_type":     decision_type,
            "agent":             agent,
            "user_id":           self._hash_user(user_id),
            "input_summary":     input_summary[:200],
            "output_summary":    output_summary[:200],
            "compliance_flags":  compliance_flags or [],
            "model":             "ibm/granite-4-h-small",
        }
        self._audit_trail.append(entry)
        if len(self._audit_trail) > 5000:
            self._audit_trail = self._audit_trail[-5000:]

        return audit_id

    def get_audit_trail(self, limit: int = 100) -> List[Dict]:
        return list(reversed(self._audit_trail[-limit:]))

    def get_compliance_report(self) -> Dict:
        total = len(self._audit_trail)
        flagged = sum(1 for e in self._audit_trail if e.get("compliance_flags"))
        return {
            "total_decisions_audited": total,
            "flagged_decisions": flagged,
            "compliance_rate_pct": round((total - flagged) / total * 100, 1) if total else 100.0,
            "responsible_ai_principles": [
                "Transparency: All recommendations include source attribution",
                "Fairness: Recommendations validated against bias patterns",
                "Safety: Medical disclaimers enforced on high-risk outputs",
                "Privacy: PII detected, masked, and GDPR/HIPAA principles applied",
                "Accountability: Full audit trail maintained",
                "Human Oversight: HITL approval queue for high-risk decisions",
            ],
        }

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _log_audit(self, event: str, data: Dict):
        self._audit_trail.append({
            "audit_id":   "aud_" + uuid.uuid4().hex[:8],
            "timestamp":  time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "event":      event,
            "data":       data,
        })

    @staticmethod
    def _hash_user(user_id: str) -> str:
        return "usr_" + hashlib.sha256(user_id.encode()).hexdigest()[:10]
