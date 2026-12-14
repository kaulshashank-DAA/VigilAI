# Native Windows release 0.2.5

Run `VigilAI-Setup-0.2.5-x64.exe` from `releases`. This installs a real WinUI 3 desktop interface, a private local backend, a desktop shortcut, an uninstaller and the daily update task. The application interface does not launch in a browser. Provider sign-in intentionally opens the provider's browser flow.

Adding a matter automatically creates its ChatGPT/Codex, Claude and Gemini conversations. Selecting a matter opens its matching conversation; there is no manual New session step. Existing matters gain missing provider conversations on startup, while saved conversations and their history are preserved. Creating these local records does not contact a provider or send case data.

During installation, choose **your existing data folder** to preserve your library and case records. On the development computer this is `G:\VIGILAI\data`. A new empty folder starts a new workspace. Installation does not copy, move or delete case data. The native app and private backend share the chosen directory through `desktop-config.json`.

Open the VigilAI desktop shortcut. Existing passwords continue to work. New installations set their password in a native dialog; a short password displays an error and remains editable. The native interface provides matter records, document upload and OCR review, legal library search, procedural intake, people and chronology, plans, precedent assessments, evidence annexures, filing maps, eCourts public-PDF imports, drafts, encrypted backup and recovery.

The sidebar has separate ChatGPT/Codex, Claude and Gemini sessions. Click **Browser sign-in**, complete the provider's authentication, then check **Connection status**. No API key is required by the native application. See [AI connection details](native/AI-CONNECTIONS.md) for supported official clients, dependencies and what has actually been verified. Provider login and inference require network access; local case preparation does not.

Build the native release with Windows x64, .NET SDK 8, Inno Setup 6 and the Python build environment:

```powershell
.venv\Scripts\python scripts\fetch_ocr_models.py
powershell -ExecutionPolicy Bypass -File scripts\prepare_provider_runtime.ps1
powershell -ExecutionPolicy Bypass -File scripts\build_native.ps1
.venv\Scripts\python scripts\smoke_native.py
```

The native binaries include the .NET and Windows App SDK runtimes. The installer is unsigned. Its source is `native/installer.iss`; generated installer files stay out of Git. Source builds need network access to restore dependencies. For UI tests, install `requirements-native-test.txt` into the build environment. Test windows use synthetic data and are explicitly labeled.

Uninstalling preserves the selected case directory. Stop the app before updating and keep an encrypted backup. For the legacy console backup commands and source launcher, see the historical notes below.

## Historical 0.1 browser package

The following notes describe the earlier browser-based package, not the native 0.2 installer.

This is a single-user Windows application with a browser interface and integrated AI sidebar. Its console stays open while the application is running. The release includes Python and OCR models; Python installation is not required to run it.

## Install and launch

Extract the entire Windows release ZIP, then run:

```powershell
powershell -ExecutionPolicy Bypass -File .\Install-Windows.ps1
```

The installer creates a desktop shortcut and installs into `%LOCALAPPDATA%\Programs\VigilAI`. Data defaults to `%LOCALAPPDATA%\VigilAI\data`. Open the shortcut and choose a local password privately in the console. Keep the console open; Ctrl+C stops the app. If port 8765 is occupied, close the existing VigilAI server first. The launcher refuses to open an unidentified service on that port.

To use this computer's existing library and matters without copying or deleting them:

```powershell
powershell -ExecutionPolicy Bypass -File .\Install-Windows.ps1 -DataDirectory 'G:\VIGILAI\data'
```

The installed program records that data path separately from its code. Do not delete the selected data directory. No user records are bundled in the release. A fresh installation starts with an empty library; daily downloads populate it gradually.

The installer registers daily updates at 03:00 IST, with catch-up at Windows sign-in. The computer needs internet access and the user must be signed in. Failed or incomplete downloads remain visible in update status and logs; a scheduled task is not proof that a download succeeded. `-SkipSchedule` installs only the app. This replaces the existing task named `VigilAI-DailyLegalLibrary` when enabled.

Change the password with `VigilAI.exe --configure-access`. Inspect update readiness with `VigilAI.exe --update --check`; manually run downloads with `VigilAI.exe --update`. Local authentication does not encrypt files on disk.

## Build from Git

Use Windows x64 and Python 3.11:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-build.txt
.venv\Scripts\python scripts\fetch_ocr_models.py
.venv\Scripts\python -m PyInstaller --noconfirm VigilAI.spec
.venv\Scripts\python scripts\smoke_windows.py
```

The OCR manifest pins upstream URLs, revisions and SHA-256 hashes. The build includes only web assets and OCR models as data, never the case database. The binary is unsigned; no signing certificate is configured.

## Updating and removing

Stop the running app, make an encrypted backup with `VigilAI.exe --backup C:\Backups\matter.vigilbak`, and install a new release to a new version directory with the same `-DataDirectory`. The backup password is prompted privately. Recover with `VigilAI.exe --restore C:\Backups\matter.vigilbak --destination C:\Recovery\VigilAI-new`; the destination must not already exist. The installer refuses to overwrite an existing application directory. Startup applies additive database migrations; restore a backup into a separate data folder if rollback is needed. Keep the old application until the new version is verified.

To uninstall, stop the app, remove the `VigilAI-DailyLegalLibrary` scheduled task and desktop shortcut, then delete only the installed application folder. Keep the data folder and backups unless you explicitly intend to erase your records.

## Git and release boundaries

Source, tests, build scripts and the public OCR manifest belong in Git. `.gitignore` excludes data, credentials, virtual environments, generated binaries and backups. Review `git diff --cached` and `git status` before publishing. Do not use `git add -f` on ignored case files. No remote is configured automatically.

The current AI adapters use provider API credentials; browser-subscription connectors, including Codex, remain unfinished. No provider credentials ship with the app. The legal catalogue is broader than the downloaded full-text collection. Documents are unsigned preparation material requiring source verification and advocate review; the app does not promise outcomes, sign or submit filings.

## Professional conduct review

In a matter, add the individual under People, then use Conduct review to record a professional profile, sourced case history and balanced concerns. Local judgment-name search supplies unverified leads; it does not enumerate every case or establish identity. Record enrolment/posting identifiers, coverage gaps and exact supporting pages. Reviews require a quoted rule from available local full text, an applicability explanation, contrary evidence and alternative explanations. Reclassify or withdraw concerns with an audited reason.

Export review pack includes a conditional route/action plan, unsigned complaint framework, evidence matrix, complete selected originals with hashes, and available case-specific precedent assessments and originals. Changed rules, changed evidence or missing originals block export. No universal similarity claim, misconduct score, guaranteed sanction or automatic submission is produced. All-withdrawn reviews produce no proposed complaint. Specific filing forms, address, fees, standing and deadlines still require current jurisdiction-specific verification. General route references were checked on 2 December 2026; they are not an automatic certification of current procedure.

Alternative legal options can be recorded with a matched legal-source quotation, factual fit, prerequisites, likely obstacles, proposed lawful responses, risks to the user and conditions for stopping or reassessment. They remain unvalidated proposals, not established entitlements. The AI instruction set requires those distinctions and does not permit invented authority or evasion of operative orders or procedural duties.
