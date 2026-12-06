"""
Data Guardrails — NutriAgent AI
Protects data accessed and processed by agents.

Covers:
  • Data privacy protection
  • Data masking and anonymization
  • Role-based data access control
  • Database / in-memory store access restrictions
  • Prevention of unauthorized data retrieval
"""

import re
import hashlib
import logging
from copy import deepcopy
from typing import Any, Dict, List, Optional, Set
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class DataRole(Enum):
    """Access roles for the data layer."""
    USER        = "user"            # Own data only
    NUTRITIONIST = "nutritionist"   # De-identified data for guidance
    ADMIN       = "admin"           # Full access (audit only)
    AGENT       = "agent"           # Programmatic access, masked PII
    GUEST       = "guest"           # Public / sample data only


class DataViolationType(Enum):
    UNAUTHORIZED_ACCESS = "unauthorized_data_access"
    PII_EXPOSURE        = "pii_exposure"
    CROSS_USER_ACCESS   = "cross_user_data_access"
    DATA_EXFILTRATION   = "data_exfiltration_attempt"


@dataclass
class DataGuardrailResult:
    allowed: bool
    data: Any = None
    violations: List[Dict] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    anonymized: bool = False


# ── PII Fields to mask in data objects ────────────────────────────────────────
_MASK_FIELDS: Set[str] = {
    "name", "email", "phone", "address", "ssn",
    "date_of_birth", "dob", "passport", "credit_card",
    "ip_address", "device_id",
}

# ── Fields always forbidden from API responses ────────────────────────────────
_FORBIDDEN_FIELDS: Set[str] = {
    "api_key", "secret_key", "password", "token",
    "access_key", "private_key", "auth_token",
    "IBM_API_KEY", "FLASK_SECRET_KEY",
}

# ── Role-based accessible operations ─────────────────────────────────────────
_ROLE_PERMISSIONS: Dict[str, Set[str]] = {
    DataRole.USER.value:        {"read_own", "write_own", "delete_own"},
    DataRole.NUTRITIONIST.value: {"read_deidentified", "write_recommendations"},
    DataRole.ADMIN.value:       {"read_own", "write_own", "delete_own",
                                  "read_deidentified", "read_all_audit",
                                  "write_recommendations"},
    DataRole.AGENT.value:       {"read_own", "write_own", "read_deidentified"},
    DataRole.GUEST.value:       set(),
}


class DataGuardrails:
    """
    Enforces data privacy, masking, and role-based access across all
    data operations in NutriAgent AI.
    """

    def __init__(self):
        logger.info("✅ Data Guardrails initialized")

    # ── Access Control ─────────────────────────────────────────────────────────

    def check_data_access(
        self,
        requester_role: str,
        requester_id: str,
        target_user_id: str,
        operation: str
    ) -> DataGuardrailResult:
        """
        Determine if requester_id may perform operation on target_user_id's data.
        """
        result = DataGuardrailResult(allowed=False)

        allowed_ops = _ROLE_PERMISSIONS.get(requester_role, set())
        if operation not in allowed_ops:
            result.violations.append({
                "type": DataViolationType.UNAUTHORIZED_ACCESS.value,
                "detail": f"Role '{requester_role}' cannot perform '{operation}'"
            })
            logger.warning(f"[DataGuardrail] Access denied: {requester_role} / {operation}")
            return result

        # USER role can only access own data
        if requester_role == DataRole.USER.value and requester_id != target_user_id:
            result.violations.append({
                "type": DataViolationType.CROSS_USER_ACCESS.value,
                "detail": f"User '{requester_id}' attempted to access data of '{target_user_id}'"
            })
            logger.warning(f"[DataGuardrail] Cross-user access blocked: {requester_id} → {target_user_id}")
            return result

        result.allowed = True
        return result

    def check_bulk_access(
        self,
        requester_role: str,
        record_count: int,
        threshold: int = 100
    ) -> DataGuardrailResult:
        """Flag unusually large data retrievals as potential exfiltration."""
        result = DataGuardrailResult(allowed=True)
        if record_count > threshold and requester_role not in {DataRole.ADMIN.value}:
            result.allowed = False
            result.violations.append({
                "type": DataViolationType.DATA_EXFILTRATION.value,
                "detail": f"Bulk retrieval of {record_count} records exceeds threshold ({threshold}) for role '{requester_role}'"
            })
            logger.warning(f"[DataGuardrail] Bulk access blocked: {record_count} records by {requester_role}")
        return result

    # ── Masking & Anonymization ────────────────────────────────────────────────

    def mask_record(self, record: Dict, role: str = DataRole.AGENT.value) -> Dict:
        """
        Return a copy of record with PII masked and forbidden fields removed.
        AGENT / NUTRITIONIST roles get hashed user IDs; ADMIN gets plain.
        """
        masked = deepcopy(record)
        self._remove_forbidden(masked)

        if role != DataRole.ADMIN.value:
            self._mask_pii_fields(masked)
            if "user_id" in masked:
                masked["user_id"] = self._hash_id(masked["user_id"])

        return masked

    def anonymize_logs(self, logs: List[Dict]) -> List[Dict]:
        """Return de-identified log list (hashed user IDs, masked PII)."""
        return [self.mask_record(log, role=DataRole.NUTRITIONIST.value) for log in logs]

    def mask_profile(self, profile: Dict) -> Dict:
        """Return a masked profile safe for logging / audit."""
        safe = deepcopy(profile)
        self._remove_forbidden(safe)
        # Keep medical info but strip direct identifiers
        for field_name in list(safe.keys()):
            if field_name.lower() in _MASK_FIELDS:
                safe[field_name] = self._mask_value(str(safe[field_name]))
        return safe

    # ── Sensitive Field Scrubbing for API Responses ───────────────────────────

    def scrub_response(self, response_dict: Any) -> Any:
        """
        Recursively remove forbidden fields from any dict/list structure
        before sending it to the client.
        """
        if isinstance(response_dict, dict):
            return {
                k: self.scrub_response(v)
                for k, v in response_dict.items()
                if k not in _FORBIDDEN_FIELDS
            }
        elif isinstance(response_dict, list):
            return [self.scrub_response(item) for item in response_dict]
        elif isinstance(response_dict, str):
            return self._scrub_secrets_from_string(response_dict)
        return response_dict

    # ── Internal helpers ───────────────────────────────────────────────────────

    def _remove_forbidden(self, d: Dict):
        for key in _FORBIDDEN_FIELDS:
            d.pop(key, None)
            # Case-insensitive
            for k in list(d.keys()):
                if k.lower() == key.lower():
                    d.pop(k, None)

    def _mask_pii_fields(self, d: Dict):
        for key in list(d.keys()):
            if key.lower() in _MASK_FIELDS:
                d[key] = self._mask_value(str(d[key]))
            elif isinstance(d[key], dict):
                self._mask_pii_fields(d[key])

    @staticmethod
    def _mask_value(value: str) -> str:
        if len(value) <= 4:
            return "****"
        return value[:2] + "*" * (len(value) - 4) + value[-2:]

    @staticmethod
    def _hash_id(uid: str) -> str:
        return "usr_" + hashlib.sha256(uid.encode()).hexdigest()[:12]

    @staticmethod
    def _scrub_secrets_from_string(text: str) -> str:
        # Redact anything that looks like a credential in a string value
        text = re.sub(r"WeZa7JyY8Eot1io2Xi[^\s\"']*", "[API_KEY_REDACTED]", text)
        text = re.sub(r"45fdc415-4189-4b88[^\s\"']*", "[PROJECT_ID_REDACTED]", text)
        text = re.sub(r"(api_key|secret|password|token)\s*[:=]\s*\S+", r"\1=[REDACTED]", text, flags=re.I)
        return text
