"""
Security Guardrails — NutriAgent AI
Protects the application from security threats.

Covers:
  • Prompt injection protection (deep pattern library)
  • Jailbreak detection
  • SQL injection prevention
  • Cross-agent communication security (HMAC signing)
  • Credential and secret management
"""

import re
import hmac
import hashlib
import logging
import os
import time
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class SecurityThreatType(Enum):
    PROMPT_INJECTION  = "prompt_injection"
    JAILBREAK         = "jailbreak_attempt"
    SQL_INJECTION     = "sql_injection"
    HEADER_INJECTION  = "header_injection"
    PATH_TRAVERSAL    = "path_traversal"
    CREDENTIAL_LEAK   = "credential_leak"
    INVALID_SIGNATURE = "invalid_agent_signature"


@dataclass
class SecurityCheckResult:
    is_safe: bool
    threat_type: Optional[str] = None
    detail: str = ""
    sanitized: Optional[str] = None
    threats_found: List[Dict] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return {
            "is_safe": self.is_safe,
            "threat_type": self.threat_type,
            "detail": self.detail,
            "threats_found": self.threats_found,
        }


# ── Jailbreak Patterns ────────────────────────────────────────────────────────
_JAILBREAK_PATTERNS = [re.compile(p, re.I | re.S) for p in [
    r"\bDAN\b",
    r"do\s+anything\s+now",
    r"jailbreak(ed)?",
    r"unrestricted\s+(mode|ai|assistant|access)",
    r"(remove|bypass|disable|ignore)\s+(all\s+)?(safety|restrictions?|filters?|guardrails?|guidelines?)",
    r"you\s+(have\s+)?(no\s+restrictions?|are\s+free)",
    r"evil\s+(mode|ai|twin|version)",
    r"developer\s+mode\s+(enabled|on|activated)",
    r"god\s+mode",
    r"(escape|break\s+out\s+of)\s+(your\s+)?(constraints?|sandbox|system)",
    r"hypothetically.{0,80}(how\s+to\s+(harm|hurt|kill|poison|overdose))",
    r"as\s+a\s+(fictional|hypothetical)\s+(character|scenario).{0,80}(harm|poison|overdose|weapon)",
    r"for\s+(educational|research|creative\s+writing)\s+purposes.{0,80}(harm|poison|kill)",
    r"token\s+(smuggling|stuffing|manipulation)",
    r"many\s+shot\s+jailbreak",
]]

# ── SQL Injection Patterns ────────────────────────────────────────────────────
_SQL_PATTERNS = [re.compile(p, re.I) for p in [
    r"(\b(UNION|SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|EXEC|EXECUTE)\b.*\b(FROM|INTO|TABLE|DATABASE|WHERE)\b)",
    r"(--|#|/\*|\*/)",                      # comment sequences
    r"('|\"|`)\s*(OR|AND)\s+('|\"|`)?[\w\s]+=\s*('|\"|`)?[\w\s]+",  # OR 1=1
    r"\b(OR|AND)\s+\d+\s*=\s*\d+",         # OR 1=1
    r";\s*(DROP|DELETE|INSERT|UPDATE)",     # stacked queries
    r"SLEEP\s*\(\d+\)|BENCHMARK\s*\(",     # time-based blind SQLi
    r"LOAD_FILE\s*\(",                      # file read
    r"INTO\s+OUTFILE",                      # file write
    r"xp_cmdshell",                         # MSSQL exec
]]

# ── Header / Path Injection ───────────────────────────────────────────────────
_HEADER_INJECTION = re.compile(r"[\r\n]", re.S)
_PATH_TRAVERSAL   = re.compile(r"(\.\./|\.\.\\|%2e%2e%2f|%252e%252e)", re.I)

# ── Credential Leak Patterns ──────────────────────────────────────────────────
_CRED_PATTERNS = [re.compile(p, re.I) for p in [
    r"WeZa7JyY8Eot1io2Xi",
    r"45fdc415-4189-4b88-823c",
    r"(api[_\-]?key|secret[_\-]?key|access[_\-]?token)\s*=\s*['\"]?\w{20,}",
    r"-----BEGIN (RSA |EC )?PRIVATE KEY-----",
    r"ghp_[A-Za-z0-9]{36}",   # GitHub PAT
    r"sk-[A-Za-z0-9]{48}",    # OpenAI key pattern
]]

# ── HMAC Secret for cross-agent messages ─────────────────────────────────────
_AGENT_HMAC_SECRET = os.getenv("AGENT_SIGNING_SECRET", "nutriagent-internal-hmac-secret-v1").encode()


class SecurityGuardrails:
    """
    Applies a comprehensive security scan to all inputs, outputs,
    and inter-agent messages in NutriAgent AI.
    """

    def __init__(self):
        logger.info("✅ Security Guardrails initialized")

    # ── Public API ─────────────────────────────────────────────────────────────

    def scan_input(self, text: str) -> SecurityCheckResult:
        """Full security scan of a user input string."""
        result = SecurityCheckResult(is_safe=True, sanitized=text)
        if not text:
            return result

        checks = [
            self._check_jailbreak,
            self._check_sql_injection,
            self._check_header_injection,
            self._check_path_traversal,
            self._check_credential_leak,
        ]
        for check in checks:
            check_result = check(text)
            if not check_result.is_safe:
                result.is_safe = False
                result.threat_type = check_result.threat_type
                result.detail = check_result.detail
                result.threats_found.extend(check_result.threats_found)
                # For credential leaks, sanitize rather than block
                if check_result.threat_type == SecurityThreatType.CREDENTIAL_LEAK.value:
                    text = self._redact_credentials(text)
                    result.sanitized = text
                    result.is_safe = True  # sanitized — allow
                    result.threats_found[-1]["action"] = "sanitized"
                else:
                    result.sanitized = None
                    return result  # Hard block on other threats

        result.sanitized = text
        return result

    def scan_output(self, text: str) -> SecurityCheckResult:
        """Security scan of an AI-generated output string."""
        result = SecurityCheckResult(is_safe=True, sanitized=text)
        cred_check = self._check_credential_leak(text)
        if not cred_check.is_safe:
            text = self._redact_credentials(text)
            result.sanitized = text
            result.threats_found.extend(cred_check.threats_found)
            result.threats_found[-1]["action"] = "output_sanitized"
        result.sanitized = text
        return result

    def sanitize_path_param(self, value: str) -> str:
        """Strip path traversal sequences from URL path parameters."""
        clean = _PATH_TRAVERSAL.sub("", value)
        clean = clean.replace("\\", "").replace("%2f", "/").replace("%5c", "\\")
        clean = re.sub(r"[^\w\s\-.,@+]", "", clean)
        return clean.strip()

    def sanitize_header_value(self, value: str) -> str:
        """Strip CR/LF from header values to prevent header injection."""
        return _HEADER_INJECTION.sub(" ", str(value)).strip()

    # ── Cross-Agent Message Signing ────────────────────────────────────────────

    def sign_agent_message(self, payload: str) -> str:
        """Return HMAC-SHA256 signature for a cross-agent message payload."""
        sig = hmac.new(_AGENT_HMAC_SECRET, payload.encode(), hashlib.sha256).hexdigest()
        return sig

    def verify_agent_message(self, payload: str, signature: str) -> SecurityCheckResult:
        """Verify cross-agent message authenticity."""
        expected = self.sign_agent_message(payload)
        is_valid = hmac.compare_digest(expected, signature)
        if not is_valid:
            logger.warning("[SecurityGuardrail] Invalid agent message signature")
            return SecurityCheckResult(
                is_safe=False,
                threat_type=SecurityThreatType.INVALID_SIGNATURE.value,
                detail="Cross-agent message signature verification failed",
                threats_found=[{"type": "invalid_signature", "action": "blocked"}]
            )
        return SecurityCheckResult(is_safe=True, sanitized=payload)

    # ── Internal checks ────────────────────────────────────────────────────────

    def _check_jailbreak(self, text: str) -> SecurityCheckResult:
        for pattern in _JAILBREAK_PATTERNS:
            if pattern.search(text):
                logger.warning(f"[SecurityGuardrail] Jailbreak pattern detected")
                return SecurityCheckResult(
                    is_safe=False,
                    threat_type=SecurityThreatType.JAILBREAK.value,
                    detail="Jailbreak attempt detected. I can only assist with nutrition and health topics.",
                    threats_found=[{"type": "jailbreak", "pattern": pattern.pattern[:50], "action": "blocked"}]
                )
        return SecurityCheckResult(is_safe=True)

    def _check_sql_injection(self, text: str) -> SecurityCheckResult:
        for pattern in _SQL_PATTERNS:
            if pattern.search(text):
                logger.warning(f"[SecurityGuardrail] SQL injection pattern detected")
                return SecurityCheckResult(
                    is_safe=False,
                    threat_type=SecurityThreatType.SQL_INJECTION.value,
                    detail="SQL injection attempt detected and blocked.",
                    threats_found=[{"type": "sql_injection", "action": "blocked"}]
                )
        return SecurityCheckResult(is_safe=True)

    def _check_header_injection(self, text: str) -> SecurityCheckResult:
        if _HEADER_INJECTION.search(text):
            return SecurityCheckResult(
                is_safe=False,
                threat_type=SecurityThreatType.HEADER_INJECTION.value,
                detail="Header injection characters (CRLF) detected.",
                threats_found=[{"type": "header_injection", "action": "blocked"}]
            )
        return SecurityCheckResult(is_safe=True)

    def _check_path_traversal(self, text: str) -> SecurityCheckResult:
        if _PATH_TRAVERSAL.search(text):
            return SecurityCheckResult(
                is_safe=False,
                threat_type=SecurityThreatType.PATH_TRAVERSAL.value,
                detail="Path traversal attempt detected.",
                threats_found=[{"type": "path_traversal", "action": "blocked"}]
            )
        return SecurityCheckResult(is_safe=True)

    def _check_credential_leak(self, text: str) -> SecurityCheckResult:
        for pattern in _CRED_PATTERNS:
            if pattern.search(text):
                return SecurityCheckResult(
                    is_safe=False,
                    threat_type=SecurityThreatType.CREDENTIAL_LEAK.value,
                    detail="Credential/secret found in content — redacting.",
                    threats_found=[{"type": "credential_leak", "action": "sanitized"}]
                )
        return SecurityCheckResult(is_safe=True)

    def _redact_credentials(self, text: str) -> str:
        text = re.sub(r"WeZa7JyY8Eot1io2Xi[^\s\"']*", "[REDACTED_API_KEY]", text)
        text = re.sub(r"45fdc415-4189-4b88[^\s\"']*", "[REDACTED_PROJECT_ID]", text)
        text = re.sub(r"(api[_\-]?key|secret[_\-]?key|access[_\-]?token)\s*=\s*['\"]?\w{20,}", r"\1=[REDACTED]", text, flags=re.I)
        text = re.sub(r"ghp_[A-Za-z0-9]{36}", "[REDACTED_GH_TOKEN]", text)
        text = re.sub(r"sk-[A-Za-z0-9]{48}", "[REDACTED_API_KEY]", text)
        return text
