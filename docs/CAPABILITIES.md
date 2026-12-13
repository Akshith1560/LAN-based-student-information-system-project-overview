# LAN Student System Design · Phase 0 capabilities

[VERIFIED-TOOL] 42 cloud skills, zero executor skills. Availability means guidance, without implying account access. Conditional tools remain idle until relevant and authorized.

- **nvidia** — H · GPU discovery only if a local ML requirement emerges. nvidia-skill-finder
- **cloud-environment** — 0/K/M · runtime checks and shared UI checks. cloud-desktop, cloud-environment-runtime
- **cloud-environment-onboarding** — 0/M · reproducible setup if requested. setup
- **endor-labs-agent-kit** — I/J/K/M · dependency, security and CI review if available locally. ai-sast-remediation, cicd-posture, configuration-automation, dependency-reviewer, endor-agent-kit-setup, findings-browser, malware-responder, oss-upgrade-investigator, remediation-planning, sca-remediation, troubleshooting, vulnerability-explainer
- **firebase** — H/M · optional cloud integration only after scope and privacy review. extension-to-functions-codebase, firebase-ai-logic-basics, firebase-analytics, firebase-app-hosting-basics, firebase-auth-basics, firebase-basics, firebase-crashlytics, firebase-data-connect, firebase-firestore, firebase-hosting-basics, firebase-remote-config-basics, firebase-security-rules-auditor, firestore-rules-creation, xcode-project-setup
- **auth0** — G · optional federated login evaluation. auth0
- **egm** — A/B/N · optional requirements and drift reviews. egm-bootstrap, egm-brainstorm, egm-draft, egm-drift-report, egm-lite, egm-resolve, egm-review, egm-review-loop
- **sentry** — L · optional sanitized error reporting. sentry
- **coderabbit** — J · optional independent review. code-review
- **apple-ui** — C · visual reference for accessible controls. apple-ui

## Callable surface

- apply_patch
- clock__curr_time
- download_file
- exec_command
- image_gen__imagegen
- list_mcp_resource_templates
- list_mcp_resources
- mcp__codex_apps__cloud_environment_environment_diagnostics
- mcp__codex_apps__cloud_environment_environment_status
- mcp__codex_apps__cloud_environment_onboarding_read_environment_config_draft
- mcp__codex_apps__cloud_environment_onboarding_update_environment_config_draft
- mcp__codex_apps__cloud_environment_onboarding_update_environment_config_metadata
- mcp__codex_apps__cloud_environment_read_environment_diagnostic
- mcp__codex_apps__codex_goals_set_goal
- mcp__codex_apps__codex_goals_stop_goal
- message_user__request_user_input
- read_mcp_resource
- request_plugin_install
- skills__list
- skills__read
- view_image
- wait_for_environment
- write_stdin

Cloud environment MCP handles status and diagnostics in 0/K/M. Onboarding MCP reads or saves configuration in 0/M. Goals MCP tracks explicit goals across milestones. Generic MCP resource and template readers support authorized non-app references in A–N. No dedicated web search, docs, GitHub, Figma, database, identity, messaging or monitoring API exposed. Plugin installation suggestions require an eligible explicit request.

Functions exec/wait orchestrate tools and session storage, clock, shell and process input across phases. Skill list/read for guidance, download_file for supplied documents (32 MiB cap), apply_patch for scoped edits, image generation and inspection for C/K. User input and message tools for decisions. Agent model listing, spawn, follow-up, send, wait, interrupt and list for explicitly authorized parallel work only. CUA MCP js/js_reset offers shared browser and Linux desktop automation in K. No browser session inspected.

[VERIFIED-EXECUTION] python3 -V → Python 3.12.14, node -v → v24.22.3, playwright --version → Version 1.62.0. Docker server reported 29.9.2. Python SQLite 3.53.1. PATH checks found Bash environment with Git, gh, rg, curl, OpenSSL (0–N inspection and HTTPS), pip, uv, npm, pnpm shim (D–K tooling), Chromium (K), Java, Go, GCC/G++, make (alternative builds). Django import failed. No psql, pytest, Caddy, gitleaks, Endor CLI or CodeRabbit CLI on PATH. No installation attempted. This covers exposed tools and checked development commands, not every OS executable.

Write roots /workspace and /tmp with protected subpaths. Network enabled subject to platform and destination permissions. Elevated or destructive operations can require review. No verified access to physical school devices, external accounts or production data.
