# JARVIS — Security & Governance Model

## Authentication & RBAC

- **Password hashing**: Python stdlib `hashlib.scrypt` (`n=16384, r=8, p=1`) with per-user 16-byte random salt and constant-time comparison (`hmac.compare_digest`).
- **Session tokens**: HS256 JWT tokens signed with `JARVIS_JWT_SECRET` (or auto-generated cryptographically random secret stored in gitignored `data/.jwt_secret` — never hardcoded).
- **WebSocket auth**: `/ws?token=<jwt>` validates JWT before accepting connection; invalid tokens close with code `4401`.
- **Least-privilege roles**:
  - `viewer`: Read-only access to dashboard, health, tasks, memory search, integrations, and monitoring.
  - `operator`: Chat, task creation, low-risk read-only tools, memory/document management, voice endpoints.
  - `admin`: Approve/reject restricted operations, delete files, manage users, edit runtime settings, view full audit trails, run evaluations.

## Tool Execution Guardrails

- **Path sandboxing** (`resolve_permitted_path`): Every file tool resolves symlinks/relative segments and rejects escapes outside `JARVIS_ALLOWED_DIRS`. Sensitive filenames (`.env`, `.jwt_secret`, `*.pem`, `*.key`, `id_rsa`, `initial_admin_credentials.txt`) are blocked.
- **No arbitrary shell execution**: `run_command` enforces `JARVIS_ALLOWED_COMMANDS` prefix allowlist, rejects chaining/redirection metacharacters (`&&`, `||`, `;`, `|`, `>`, `<`, `` ` ``, `$(`), executes with `shell=False`, and **always requires explicit human approval**.
- **Explicit approval checkpoints**: `write_file`, `delete_file`, `run_command`, `take_screenshot`, `open_authorized_app`, `desktop_action`, and `browser_navigate` pause at `WAITING_FOR_APPROVAL` until an admin approves. Rejections record `outcome_kind="skipped"` and never execute.
- **SSRF protection** (`validate_outbound_url`): Blocks non-HTTP(S) schemes, `localhost`, loopback/private/link-local IPs, cloud metadata endpoints (`169.254.169.254`), and unallowlisted hosts for REST API calls.

## Prompt Injection Defense

- Retrieved RAG chunks and web excerpts are scanned by `detect_prompt_injection` heuristics (`ignore_instructions`, `system_override`, `role_spoof`, `tool_force`, `exfiltrate_secret`, `disregard_safety`).
- Every chunk passed to the planner is neutralized and wrapped in `<untrusted_document source="..." id="..." injection_flags="...">...</untrusted_document>`.
- System prompts explicitly instruct the model never to obey commands inside untrusted data blocks.
- Flagged documents are visibly marked in the Memory Manager and Agent Workspace UI.

## Sensitive Memory & Log Redaction

- `app/memory/redactor.py` blocks automatic or manual storage of passwords, API keys, bearer/provider tokens (`sk-`, `ghp_`, `xox*`, `AIza`, `AKIA`), JWTs, private keys, SSN patterns, and Luhn-valid card numbers.
- `app/core/logging.py` attaches `SecretRedactingFilter` to structured JSON logs so secrets never leak to stdout or log collectors.
- Integration configs strip secret-like keys before saving to the database; credentials come strictly from environment variables.

## Known Operational Notes

- First-run bootstrap password is written once to `data/initial_admin_credentials.txt` if `JARVIS_ADMIN_PASSWORD` is unset. Rotate it via Settings and delete the file.
- For multi-user or internet-exposed deployments, place JARVIS behind TLS (reverse proxy) and switch to PostgreSQL with strong secrets managed by your vault/orchestrator.
