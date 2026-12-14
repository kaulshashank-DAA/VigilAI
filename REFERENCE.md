# VigilAI technical reference and development history

For the current native Windows workflow, see [the README](README.md) and [Windows guide](WINDOWS.md). Browser workflows, historical import counts and test results below describe particular development environments. A fresh installation starts with an empty data directory unless you select an existing one.

## Start

For the native WinUI 3 Windows application, installer executable and Git build instructions, see [WINDOWS.md](WINDOWS.md). Its AI sidebar uses [provider browser sign-in](native/AI-CONNECTIONS.md). The browser-based source launcher below remains available for development.

Double-click **Start-VigilAI.cmd**, then open **http://127.0.0.1:8765**. Python 3.11 or later is required. The launcher uses the project virtual environment. Stop the server with Ctrl+C.

The application is for one user on this Windows computer. It binds only to loopback. Do not expose it to a network or deploy it as a public service without authentication, authorisation, encryption, upload isolation and a security review.

## Local storage

- `data/vigilai.sqlite3`: SQLite database, including imported constitutional text, legal source metadata/text, PDF pages, case records and audit entries.
- `data/library/`: original legal PDFs, named by SHA-256.
- `data/casefiles/`: original user uploads, named by SHA-256.
- `data/coverage.json`: generated corpus coverage and limitations.
- `data/source_versions` is **not** a folder: historical catalogue versions are in the database's `source_versions` table. PDF versions are rows in `files` and their original files remain in `library`.

These files are not encrypted by the application. Use an appropriately protected Windows account and encrypted storage for sensitive case files. The application has no telemetry. Local searching, uploads, chronology and notice frameworks do not require AI or network access.

Encrypted backup archives are available through **Backup-VigilAI.cmd**. This protects the backup archive; it does not encrypt the active SQLite database or originals.

## What works

1. Create multiple matters with court, jurisdiction, case/FIR number and incident date.
2. Upload PDF, DOCX, PNG, JPEG, UTF-8 TXT or MD documents. Preserve originals, extract page text locally, detect exact duplicates and flag pages needing OCR or review.
3. Record counsel, opposing counsel, firms, judicial officers, parties and witnesses.
4. Record hearings, manually entered deadlines, submissions, statements, discrepancies, counsel tasks and conduct concerns. Link entries to a person, document and page in the same matter.
5. Read and search the local legal collection. Distinguish full text from catalogue-only records, and open local PDFs or the official source.
6. Prepare unsigned notice frameworks using the user's selected advocate details. No sending, signature, filing or assertion of advocate authorisation occurs.
7. Assemble selected documents and laws into an editable research brief. Excerpt limits are disclosed. Copy the brief into the user's own AI website, or explicitly approve an API/local-model call.
8. Export a ZIP containing the matter record, chronology, original documents, extracted text and drafts.
9. Check near-identical English statements for changed numeric details or negation. View both quotations and page references. These are unverified candidates, not findings of dishonesty.
10. Create versioned, conditional defence/accountability plans for advocates, judges, petitioners, accused/respondents and others. Each step includes evidence needed, a possible opposing argument, a response and a review gate. New documents or case records mark older plans for review. Revising preserves the previous plan and lists new material. Scenarios are frameworks, not predictions of undisclosed facts or automatic legal determinations.
11. Track court compliance before escalation: a manually confirmed order deadline or the HMA section 21B(2) six-month endeavour target measured from service of notice. Record completion or a stay/extension and see in-app timing alerts. The daily updater also writes `compliance-alerts.json`. This is not an automatic all-judgments deadline interpreter, and the built-in statutory interpretation must be revalidated if the law changes.
12. Prepare an unsigned complaint framework from a plan identifying a subject person, including a judicial officer, and supporting pages. The recipient, legal threshold and complaint procedure must be verified. Identifying an officer in a conduct complaint is not permission to join them to unrelated litigation; the software cannot determine misconduct or engineer removal from office.

Audit entries form a hash chain for internal consistency checks. This is not independently timestamped, tamper-proof certification or proof of evidentiary admissibility.

## Automatic daily updates

`Install-DailyUpdates.ps1` installs the task **VigilAI-DailyLegalLibrary** at **03:00 India Standard Time**, plus a sign-in catch-up trigger. It uses `pythonw.exe` without a visible window and runs with the current user's ordinary privileges. It does not store a password. The user must be signed in; the computer must be awake and online. Missed runs catch up when available or at sign-in. Failed executions retry up to three times at 30-minute intervals.

The task has been registered on this computer; inspect the live task using:

```powershell
Get-ScheduledTask -TaskName VigilAI-DailyLegalLibrary
Get-ScheduledTaskInfo -TaskName VigilAI-DailyLegalLibrary
```

The updater checks the known official Constitution PDF, refreshes the India Code catalogue and available embedded section text, rechecks the priority statutes and known judgments, and expands the original-Act PDF archive by up to 100 records per run. Changed catalogue versions and changed PDF bytes are retained. Newly uploaded India Code records enter through the daily catalogue refresh. A new Constitution publication at a different URL or a new judgment outside the configured source list requires source discovery/curation; this is not a live, exhaustive Supreme Court judgment feed.

`data/update-status.json` records running, succeeded, partial or failed states, the last success, the current stage and errors. `data/update-logs/` contains run logs. A failed or incomplete update does not overwrite the last-success timestamp. The UI displays this status. `data/schedule.json` records the installed schedule; Windows Task Scheduler is authoritative if someone later changes the task.

Manual commands:

```powershell
.\.venv\Scripts\python -X utf8 -m vigil.updater --check
.\.venv\Scripts\python -X utf8 -m vigil.updater --force
.\.venv\Scripts\python -X utf8 -m vigil.corpus report
```

Run only one corpus-maintenance command at a time. The daily updater has a process lock; Task Scheduler also ignores overlapping task instances. A full refresh can take substantial time and bandwidth. Stop and resume the initial catalogue import with `python -m vigil.corpus catalogue`; completed 100-record batches are checkpointed. Use `--refresh` to revisit all batches.

## Coverage and legal reliability

The official Constitution edition initially imported is dated **10 September 2026**, with **402 PDF pages**. The initial India Code catalogue reports **132,073 records**; those are not 132,073 separate laws. They include Acts, sections, notifications, rules, schedules, amendments and other records. Read `coverage.json` for completed import counts. Catalogue-only entries do not contain full legal text.

The repository can itself contain incomplete, withdrawn, repealed, inconsistent or outdated records. Raw official metadata is retained, including dates and repeal indicators where provided. A complete catalogue snapshot does not establish coverage of every Indian state/local law, rule, gazette notification, amendment or judgment. Text extraction is not a certified transcription. Image-only content requires OCR and comparison against the original.

The library keeps historical laws because applicability may depend on dates, commencement, repeal and savings. It does not automatically decide whether IPC/CrPC/Evidence Act or BNS/BNSS/BSA applies to a particular proceeding. It does not certify whether a judgment has been overturned or distinguished. The Law Commission report is reference material, not enacted law.

Statements are observations or allegations unless independently established. An adverse order is not evidence of judicial misconduct. No system can promise acquittal, determine a complaint is false from one party's uploads alone, or substitute for counsel's assessment of complete evidence and applicable procedure.

## Legacy browser AI providers

The application **does not implement universal subscription OAuth**. Opening a provider's website and copying a brief is an explicit manual hand-off; it is not a connected login inside VigilAI. Consumer subscription entitlement and API entitlement are provider-specific.

Optional direct integrations use environment variables set before launching:

| Provider | Configuration | Interface |
| --- | --- | --- |
| OpenAI | `OPENAI_API_KEY` | Responses API; `store=false` |
| Anthropic | `ANTHROPIC_API_KEY` | Messages API |
| NVIDIA | `NVIDIA_API_KEY` | Hosted NIM chat completions |
| Ollama | Running at `127.0.0.1:11434` | Local chat API |

Enter a model ID supported by the selected provider. Credentials are read server-side from the process environment, not saved in the database or sent to the browser. The user reviews and approves the actual prompt before a call. Provider retention policies still apply. API responses are labelled unverified and saved as drafts. Live paid-provider calls were not tested because no credentials were supplied; protocol handling is tested with a mocked response.

Provider references: [OpenAI API quickstart](https://developers.openai.com/api/docs/quickstart), [Claude authentication guidance](https://support.claude.com/en/articles/13189465-log-in-to-your-claude-account), [NVIDIA NIM API](https://docs.api.nvidia.com/nim/reference/llm-apis).

## Validation

```powershell
.\.venv\Scripts\python -m pytest -q
node --check web/app.js
.\.venv\Scripts\python scripts/browser_check.py
```

The browser check uses installed Microsoft Edge, the application running on port 8765, and an isolated test database/server on port 8766. It covers desktop/mobile display, matter creation, people, uploads, chronology, notices and research briefs. It does not modify the user's case database. Screenshots and results are saved under `tmp/browser/`.

The complete installed environment is pinned in `requirements.txt`; `requirements-dev.txt` identifies the test tooling as well.

### Maintenance timing verified

The compliance tracker includes Rajnesh v Neha (4 November 2020), paragraph 72.10: an endeavour to decide interim maintenance within four to six months after disclosure affidavits are filed. It records the four-month review date and six-month target separately from a specific court-order deadline. The six-month direction for the main Section 125 petition in that judgment applied to the particular case; the application does not generalise it to every maintenance proceeding. Source: https://judicialacademy.nic.in/sites/default/files/1.%20Rajnesh%20v.%20Neha.pdf


## Precedent database and case application

Open **Precedent database** to search annotated holdings and inspect archived original PDFs. The initial reviewed collection contains six holdings across five Supreme Court judgments: Rajnesh, Shahjahan, Arnesh Kumar, Kahkashan Kausar and Social Action Forum. Other downloaded judgment sources remain available for annotation. This is a starter collection, not a complete case-law service.

An annotation records citation, court, decision date, bench where known, issues, material facts, holding, paragraph, exact quotation, source page, original SHA-256, limitations and known treatment. The quotation must match the extracted page; this does not certify the interpretation. Case application requires supporting case evidence, factual similarities, differences, applicability reasoning, court hierarchy, treatment checks, likely opposing distinctions and the requested remedy. Search is literal discovery, not automatic factual-similarity or binding-authority certification.

Included case assessments are copied into new action plans, complaint frameworks, defence preparation drafts, notices and AI briefs. Plans retain a snapshot. New or withdrawn assessments flag old plans for revision; changed judgment files also require review. No matching assessment produces an explicit research gap, never an invented citation. Defence drafts are available from the plan reader. Case exports include the precedent assessments.

Daily updates re-fetch the configured judgment PDFs; changed files preserve prior versions and flag dependent assessments. Newly discovered case law and comprehensive subsequent-treatment checking are not yet automated. Reviewed seed annotations are pinned to the precise PDF hash actually inspected.

### Verified maintenance timing

The original Supreme Court Rajnesh judgment is archived separately from the circulated compilation. Its Part B-II(j), PDF pages 36-37, concerns the four-to-six-month interim-maintenance endeavour after disclosure affidavits. Its Part A clause (d), PDF page 6, directs final disposal of the specific pending petition within six months. Section 125(1) CrPC's third proviso (also reproduced at PDF page 18 of Rajnesh) and BNSS section 144(1)'s third proviso specify a separate qualified 60-day interim-maintenance target from service. The tracker keeps these triggers separate; it does not treat the affidavit-based window as extending the statutory target. Confirm procedural applicability, service, affidavit exceptions, stays and date computation with counsel.

Validation added: `python -m pytest -q` and `python scripts/browser_precedents.py`. The latter uses an isolated synthetic database and checks annotation, exact-page reading, case assessment, mobile layout and defence propagation.


## Evidence annexures and filing packs

In a matter, open **Evidence & filing pack**. Map each material proposition to the supporting, contradicting or contextual document pages. Record provenance, authenticity checks and limitations. The app never treats an uploaded record as automatically true or admissible.

Record each filing step's exact forum, channel, trigger/date, procedural source, reviewer, drafts, annexures, forms/fees/prerequisites, service and conditional next steps. These are source-backed user/counsel instructions; the application does not invent local procedure or represent a checked box as independent legal certification.

**Download preparation pack with annexures** exports a ZIP containing the actual original case files, annexure index, evidence matrix, cited judgment PDFs, precedent-application analysis, chronology, every saved draft, versioned plans, filing map, printable HTML, verification results and SHA-256 manifest. The printable document references the originals included alongside it; original PDF bytes are preserved, not rewritten. Open the HTML in a browser to print/save as PDF. The ZIP is a preparation archive, not a court's prescribed filing format.

Export rechecks original document hashes, judgment hashes, quotations in stored text and quotations re-extracted from the actual cited PDF page. Integrity mismatches block export. Missing facts, unchecked procedure, missing mappings and stale precedent snapshots remain visible in the review manifest. Hashes establish preserved bytes, not factual truth or legal admissibility. No notices or complaints are signed, sent or filed by this application.

Source review finding: the historical central CrPC archive contains an older unconsolidated text (the former maintenance ceiling is visible on PDF page 58). The source reader and AI research brief carry a specific warning; it must not be presented as the updated CrPC text. See `vigil/source_notes.py`.


## Guided intake, eCourts and document organization

New matters open at **Start here: procedure**. The women's-cell track has separate complaint-copy and notice-to-appear slots, records pending copy requests, and captures the issuing authority, jurisdiction, addressee, dates, venue, exact provision and instructions. Both copies and valid source pages are required before the user can mark the records reviewed. This is an app checklist, not a statement that missing paperwork suspends an actual notice. Revisions preserve earlier records. Police/FIR and court tracks are separate record groups, not compulsory successive stages.

The Delhi Police SPUWAC Standing Order 04/2024 is archived locally. Its guidance is explicitly restricted to that profile and requires the user to confirm applicability; other authorities default to recordkeeping guidance with local procedure unverified. The PDF is scanned and remains flagged for extraction review. The original pages were visually checked; OCR text is not invented.

**eCourts records** supports a saved CNR, official district/High Court search links, user-requested public PDF downloads and browser-assisted imports. The official site may require CAPTCHA/session access. VigilAI does not bypass those checks, collect session cookies, claim a background CNR sync or infer a case's absence from a failed lookup. Only official public HTTPS eCourts hosts are accepted for remote downloads, with redirect/size/type checks. Browser source attribution is labelled user-reported. A live download of the official blank Filing Form verified public transport without importing any real person's case.

**Documents** groups originals by user-selected type/classification, supports search and sorting, and records display titles, actual dates, issuer, reference and related-document relationships. Unknown details remain unknown. Originals, original filenames and stable annexure IDs are preserved; duplicate bytes remain deduplicated. Source history, procedure links and evidence mappings are visible. Filing packs include a CSV/JSON document register, intake history and eCourts provenance, alongside original annexures.

Additional verification: `python scripts/browser_intake.py` exercises both document uploads, a pending and then reviewed intake, document organization, mobile layout, CNR handoff and annexed export using isolated synthetic records.


## Offline scan reading and transcript review

Open an uploaded PDF from **Documents**, choose its page, then select **Extract page text**. OCR runs locally through PyMuPDF/Tesseract with the installed English, Hindi, Marathi, Gujarati, Bengali, Tamil, Telugu, Kannada, Malayalam, Punjabi, Odia, Urdu and Assamese models. Model download provenance and hashes are in `data/ocr-models/manifest.json`. Availability of a model does not establish recognition accuracy for a particular script or scan.

The proposed text does not replace the record until the user compares it with the displayed original page and accepts a corrected transcript. Names, dates, amounts and section numbers need particular care. Original bytes remain unchanged. Accepted and rejected proposals, previous text, reviewed text, model hashes and review timestamps are retained. Accepted changes flag prior plans and drafts for review. Filing packs include derived transcripts and their review history alongside original annexures. OCR is bounded to one PDF page or image per request with a 90-second timeout; it is not handwriting certification or a finding of authenticity.

## Browser AI responses and reference checking

After preparing a research brief, use your provider's own browser session and paste the answer into **Bring back an answer from your browser AI session**. The answer is saved with checks for structured document, legal-library and precedent-assessment references. Cross-case, unknown and absent-from-prompt references are flagged. API responses receive the same check. This validates record references, not the truth of claims, quotation accuracy, precedential effect or current legal treatment. Every imported or generated answer remains `ai_unverified`.

## Encrypted backup and isolated recovery

Double-click **Backup-VigilAI.cmd**. Enter and confirm a password of at least 12 characters in the private console prompt. The application creates a SQLite snapshot and archives the local originals, OCR models and metadata into `backups/vigilai-TIMESTAMP.vigilbak`. Passwords are never stored or passed on the command line. Encryption uses Scrypt-derived keys and authenticated AES-256-GCM chunks, including an authenticated end marker. Retain the password separately: there is no recovery key or password reset for an archive. Temporary plaintext snapshot/archive files are removed after completion; temporary-file deletion is not secure erasure.

Double-click **Restore-VigilAI.cmd**, provide the archive path and password, and wait for verification. Recovery checks authentication, safe paths, the manifest, every archived file hash, SQLite integrity, foreign keys and all database-referenced original-file hashes. It creates a new `recovered/TIMESTAMP` folder and never overwrites the active records. To inspect that recovered workspace, stop the active server and launch with `VIGIL_DATA` set to that folder; first retain the current active data and its backup. Recovery does not automatically replace the live library or case records.

Backups may be large and take several minutes. Keep the encrypted archive on a separate protected device as well as this disk. Automatic daily legal-library updates do not create a case backup. A tested synthetic backup/recovery round trip is not a claim that an encrypted backup of your live records has already been created.

## Release verification and remaining scope

Automated checks cover reference isolation, original hashes, annexures, stale plans, offline OCR review, encrypted recovery, update scheduling logic and provider response parsing. `scripts/browser_ocr.py` exercises actual OCR acceptance, mobile layout and browser-response import against a synthetic isolated database. External paid-provider requests are not exercised without credentials.

This remains a single-user local preparation edition. It is not a production public legal service. The legal catalogue is not a complete full-text database of every Indian law or judgment; comprehensive new-judgment discovery, subsequent-treatment checks and all-state/court procedural verification remain incomplete. Subscription use inside the app requires provider-supported authorization; the implemented browser workflow is manual transfer. eCourts CAPTCHA/session records require browser-assisted access. Active data lacks application-level encryption. Optional local password protection is available, but must be configured by the owner. Independent legal/security review and a complete per-court filing-format certification have not been performed. No automatic signing, service or court filing occurs.


## Local password protection

Run **Configure-Access.cmd** to choose and confirm a password privately in the Windows console. No password has been assigned on your behalf. Until setup is complete, the application explicitly displays that local password protection is not configured. Setup takes effect without a server restart; reload the browser to sign in.

The gate covers case APIs, originals, library downloads and exports. Passwords are stored as salted Scrypt-derived hashes, not plaintext. Sessions use random HttpOnly, SameSite cookies, expire after 30 minutes of inactivity or 8 hours, and disappear on server restart. **Lock workspace** clears the current session. Five incorrect login attempts trigger a one-minute cooldown. Running the setup command again requires the current password and invalidates existing sessions. A malformed access configuration fails closed.

This is a loopback-only, single-user gate, not a multi-user authorization system. A Windows user able to read or alter the data directory can access the underlying files or alter the gate. Active files remain unencrypted. A password gate therefore does not substitute for protected Windows access, encrypted storage or an independent security review. Keep encrypted backups and their separate passwords. The backup includes the access configuration, so a restored workspace retains its local password.

## Additional document formats

PNG and JPEG originals can be uploaded and processed through the same original-image comparison and explicit OCR-review workflow. Original image bytes remain annexed unchanged. Rendering is bounded by a pixel budget.

DOCX imports extract main-document text plus headers, footers, footnotes and endnotes. They retain the original Word file and label the transcript as unpaginated. Tracked-change deletions can appear in extracted text, and comments, drawings and embedded objects are not extracted. Inspect the original and obtain a rendered PDF when physical-page references are needed. Evidence matrices, annexure indexes and AI briefs distinguish PDF pages, images and logical text blocks. XML entities/DTDs and excessive expanded ZIP contents are rejected.

Verification: `tests/test_auth.py`, `tests/test_document_formats.py` and `scripts/browser_access.py` cover access isolation, original preservation, actual image OCR, Word transcript limitations, unsafe XML, password rotation, expiry, lock and mobile login. These checks are engineering validation, not independent security certification.


## Embedded AI workspace

**AI workspace** and **Research & AI** open a persistent right-hand chat sidebar inside VigilAI. It does not open ChatGPT, Claude or Gemini websites. Choose OpenAI, Claude or Gemini, enter an available model ID and ask a question about the selected matter. The request must authorize sharing retrieved case text with that provider. Draft creation is separately selectable. Set `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` or `GEMINI_API_KEY` in the launch environment before starting the app. These are API connections with provider billing, not reuse of browser-subscription sessions. No credentials were found or configured during development.

The assistant can call application tools to read the selected matter and its document index, search case text, retrieve exact document pages or logical blocks, search/read public legal sources, read precedent assessments and recent plans, and save unsigned review drafts. Case IDs are fixed by the server; model-generated IDs cannot select another matter. There is no tool for arbitrary SQL, filesystem access, shell execution, deleting originals, signing, sending or filing. Tool arguments are validated, actions are audited, and drafts remain unverified with mechanical reference checks.

Runs retain the question, response, tool activity and reference review. The screen supports stopping and continuing a completed answer. Runs are limited to eight provider rounds, 24 tool calls, bounded excerpts and four concurrent tasks. A stop can take effect only after an in-flight provider request returns; it does not undo drafts already saved. Interrupted tasks are not replayed automatically. Model/tool failures remain visible. Clicking **Open manual brief export / import** accesses the earlier optional workflow.

The OpenAI Responses, Anthropic Messages and Gemini generateContent tool loops have been tested with controlled provider responses that drive real local reads and draft creation. `scripts/browser_workspace_ai.py` verifies desktop/mobile operation without another window. This is not evidence of live provider authentication or successful paid inference. No real case text was transmitted during these tests.

Subscription integration remains distinct and unfinished. OpenAI documents local app-server and Sign in with ChatGPT paths; Anthropic documents its own rules for unmodified Claude Code versus third-party Claude login, and Gemini CLI documents its cached-authentication behavior. None of those native-client connections is implemented by these API adapters. Provider-supported sign-in, connection registration where required, and live account verification must be completed before advertising subscription-backed embedded operation.

Official integration references checked during this change:
- https://learn.chatgpt.com/docs/app-server
- https://developers.openai.com/api/docs/guides/function-calling
- https://code.claude.com/docs/en/legal-and-compliance
- https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview
- https://geminicli.com/docs/get-started/authentication/
- https://ai.google.dev/api/generate-content


### Provider tabs and saved chat sessions

The right-hand sidebar remains open alongside documents and case navigation. It has Codex, Claude, Gemini and OpenAI API tabs. Each provider can have multiple named sessions per matter. Session selection and sidebar width are remembered locally; typed unsent messages survive tab/session changes within the open page. Submitted conversations persist in SQLite and return after reload. Changing the main page does not silently change the matter attached to a chat.

Four tasks can run concurrently across different sessions. A second request in the same running session is rejected. Each request carries only that session's recent conversation, never another provider's session history. The model receives at most eight completed prior exchanges, each answer capped at 12,000 characters; the sidebar displays the 20 most recent exchanges. Earlier records remain stored. Each session is fixed to its provider, model and matter; create a new session to change them. Running indicators, stop controls and expandable tool/source records are available.

The Codex tab is explicitly not connected: its native subscription connector is unfinished. Creating a Codex session record does not authenticate an account or run a model. Claude, Gemini and OpenAI API tabs require their respective API credentials. These limitations are visible in the sidebar; a provider tab is not proof of a working subscription integration.
