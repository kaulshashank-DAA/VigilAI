# Browser sign-in in the native application

The native sidebar uses provider-owned clients and browser authentication. Users do not enter API keys into VigilAI. Plan eligibility, model access and limits remain the provider's decision; a website subscription does not universally guarantee access to its coding client.

* ChatGPT / Codex: the installed official Codex client runs an app-server. VigilAI starts its documented ChatGPT browser flow and supplies case-scoped dynamic tools. No token is read or copied by VigilAI. The verified protocol version is `0.171.0-alpha.13.2` from the installed VS Code extension. This experimental dynamic-tool protocol may need updating for other versions.
* Claude: the installed, unmodified Claude Code client opens its own account login. VigilAI invokes its print mode with native tools disabled, safe mode enabled and no external MCP configuration. JSON requests are executed only through VigilAI's validated matter-scoped tools. Verified command-line version: `2.1.289`.
* Gemini: official Gemini CLI `0.71.1` opens Google sign-in. Its interactive client may ask you to choose Login with Google; close that sign-in client when done and refresh connection status. Headless responses use that cached authentication. Built-in tools have an empty allowlist and an additional deny policy; case tools execute in VigilAI.

Provider profiles are separate under `%LOCALAPPDATA%\VigilAI\provider-auth`, outside the case database, backup archives and Git. The official clients own their credentials. Do not commit or copy that folder. The app never imports authentication from existing browser profiles or reads provider credential files. Gemini's cached-sign-in indicator checks only file existence; successful inference is the access check.

Codex and Claude Code must already be installed on the computer. The native release includes Gemini CLI and its Node runtime. Source builders use `scripts/prepare_provider_runtime.ps1` before packaging. Fresh-machine Codex/Claude installation instructions are available at their official sites; missing clients are reported rather than silently replaced by API billing.

Codex's code-mode tool host remains enabled: disabling it prevents dynamic application tools from executing even when thread creation succeeds. Shell, browser, computer-use and external app tools remain disabled; threads have no shell environments. Completed and rejected application tools appear in the run activity log.

The `lookup_case_record` tool tries ecourtsindia.com, explicitly labelled as a third-party index. If blocked, it starts official eCourts retrieval. `retrieve_official_case` opens that workflow directly, and `court_retrieval_status` reports progress and document IDs. A fresh Edge window fills the CNR; the user completes the official CAPTCHA and clicks Search. VigilAI validates the returned CNR, saves a browser-rendered history PDF (text fallback), and downloads accessible official PDF links, including the portal's known order viewer. Up to ten order links of each type are inspected and ten unique PDFs downloaded; inaccessible or additional links are reported. Case history captures are not court-signed orders. The requested CNR association is recorded as user supplied; existing matter title/court fields are preserved.

The native eCourts screen has **Retrieve by CNR** and a live status display. Imported records enter the normal document index with hashes, provenance and extracted pages for AI citations. The capture waits up to ten minutes for the user, then closes its own browser. Closing the browser cancels capture. Interrupted jobs are disclosed after restart. No CAPTCHA bypass, personal browser profile import, or inferred case details. Microsoft Edge must be installed; Playwright's driver is bundled with the app.

Version 0.2.4 accepts official order responses without a `status` field: the portal adds that flag in its JavaScript callback, not necessarily in its HTTP response. Retrieval waits for the portal to apply each rotated token before opening the next order. Missing orders report a partial import, including for older runs previously labelled complete with warnings. The sidebar exposes saved records directly and refreshes an open document list after capture. Empty or whitespace-only chat messages disable Send; the backend also rejects them before contacting any provider.

Regression evidence: 23 targeted backend tests; real Edge DOM/AJAX simulation of seven raw order responses without status, with token rotation and eight imported records including the history. PDF HTTP bodies in that simulation are fixtures; the user's seven missing orders still require a new official CAPTCHA session and have not been claimed as retrieved.

Validation: a live signed-in Codex response successfully called `matter_context` and returned the exact synthetic matter title. No real matter data was sent for this test. Automated tests cover tool-host configuration, scoped access, optional draft writes and CNR lookup failures. The user-supplied public CNR URL returned HTTP 403 during direct retrieval; its case details were not verified.

Official references:

* https://learn.chatgpt.com/docs/app-server
* https://code.claude.com/docs/en/legal-and-compliance
* https://code.claude.com/docs/en/cli-reference
* https://geminicli.com/docs/get-started/authentication/
* https://geminicli.com/docs/reference/configuration/
* https://geminicli.com/docs/reference/policy-engine/
