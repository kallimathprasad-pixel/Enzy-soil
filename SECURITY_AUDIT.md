# EnzySoil AI — Security & Input Validation Audit Report

**Date:** November 23, 2026  
**Auditor:** Principal AI Systems Architect & Security Lead  
**Evaluation Scope:** Codebase Secret Audit, Prompt-Injection Protection, Untrusted Input Handling, and Access Controls  

---

## 1. Executive Summary

This security audit inspects the entire EnzySoil AI codebase for potential credential leaks, injection vulnerabilities, untrusted input handling in scientific literature parsing, and process isolation.

**Overall Security Status:** **SECURE / HARDENED**  
- **Live Credentials in Codebase:** **0 detected** (all API keys reside in environment variables or safe `.env.example` placeholders).
- **Service-Role Key Exposure in Frontend:** **0 detected** (no database keys in `app.js` or `index.html`).
- **Prompt-Injection Protections:** Hardened JSON schema boundaries on all LLM queries.
- **Untrusted Scientific Source Handling:** Peer-reviewed abstracts and external API responses are parsed strictly as plain text data, never executed as code or system prompts.

---

## 2. Detailed Security Verification Matrix

| Security Domain | Verified Implementation | Threat Mitigated | Status |
| :--- | :--- | :--- | :---: |
| **API Key Storage** | Managed via `app/config.py` using `pydantic-settings`. Only `.env.example` committed. | Accidental secret exposure in version control. | **PASS** |
| **Frontend Secrets** | `app/static/app.js` interacts only with backend REST endpoints (`/api/...`). Zero DB or API keys embedded. | Client-side credential theft. | **PASS** |
| **SQL Injection** | Parameterized SQL queries used exclusively across `app/db.py` and `persistence_manager.py`. Zero raw string concatenation. | Database compromise via malicious compound names. | **PASS** |
| **Untrusted Content** | PubMed and Crossref abstracts parsed through JSON and HTML entity escaping before frontend rendering. | Stored Cross-Site Scripting (XSS) via poisoned literature citations. | **PASS** |
| **Prompt Injection** | LLM prompts utilize strict system message boundaries with hardcoded `response_format={"type": "json_object"}`. | Jailbreaks and system instruction overrides from adversarial scientific abstracts. | **PASS** |
| **API Timeouts** | Explicit 8–15 second timeouts on all external requests (`urllib.request`). | Server denial of service via hung external connections. | **PASS** |
| **CORS Policy** | Configured in `app/main.py` allowing controlled origin access. | Unauthorized cross-origin browser requests. | **PASS** |

---

## 3. Sandboxed Process & Isolation Security

- The staging AI engine runs in an isolated namespace (`app/staging_ai_engine/`) and does not modify production tables in `data/enzysoil.db` without transactional commit.
- External computational binaries (AutoDock, FoldX) are invoked only through sanitized subprocess wrappers with explicit timeout and exit code verification.
