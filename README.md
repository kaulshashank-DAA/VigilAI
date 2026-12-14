# VigilAI

**Build a case file you can defend, page by page.**

VigilAI is a Windows workspace for people preparing Indian legal matters with their advocates. Track a judge's past judgments or a lawyer's documented conduct across cases you collect. Build an evidence-backed case for independent review, with every concern linked to the original record.

> [!IMPORTANT]
> **Legal disclaimer**
>
> VigilAI is independent software for organizing records and preparing drafts. It provides no legal representation or guarantee of accuracy, confidentiality, admissibility or outcome. Have a qualified advocate check the originals, applicable law, deadlines and filing requirements before acting. [Read the full disclaimer](DISCLAIMER.md).

## How VigilAI helps protect your position

**If you need to raise a concern about opposing counsel or a judge, build a record that someone else can check.** VigilAI helps you preserve the original evidence, identify gaps and prepare a documented request for independent examination.

- **Opposing counsel.** If a submission describes an exhibit differently from the original, record both passages with page references. Include any later correction and the surrounding context. A discrepancy alone cannot establish intent.
- **The presiding judge.** If a signed order appears inconsistent with the hearing record, preserve both records and identify the precise difference. Keep a challenge to the decision separate from any evidence of conduct. An adverse ruling alone does not establish misconduct.
- **Your own counsel.** Compare documented instructions, acknowledgements and filings. Include later changes to instructions and any explanation already provided.

## How to build a case from past judgments and conduct

1. **Find earlier cases.** Add the judge or lawyer under **Workspace > People**. Create a profile in **Conduct review** and select **Search case leads**. VigilAI searches the local judgment library by name. Check each original to confirm identity and role, especially where people share a name.
2. **Document the history.** Use **Add sourced case** for each relevant record. Save the court, case reference, exact page, quotation and recorded outcome. For a judge, distinguish decisions they authored from cases that merely mention them. For a lawyer, distinguish a submission they made from a court's finding about it.
3. **Test the concern.** Compare the earlier records with your matter. Explain what makes the facts comparable, what differs and whether a later order or correction changes the picture. Use **Add balanced review** to quote the relevant rule, explain why it may apply and include evidence that challenges your interpretation.

VigilAI tracks the records you add. A name match is a research lead. Repeated appearances or similar outcomes alone cannot establish misconduct.

**Export review pack** brings together an evidence matrix, original annexures, available precedent assessments, an action plan and an unsigned complaint framework. The plan distinguishes advocate and judicial review channels. Confirm the competent recipient, procedure and deadlines with counsel. The library cannot establish a person's entire professional history.

## From a disputed claim to a reviewable record

Suppose a notice carries one date and the delivery receipt shows another. Upload both. Record the dates separately and link each to its source page. Ask your advocate which event matters for the next step. Keep the question open until the record supports an answer.

| Task | What you can do |
| --- | --- |
| Reconstruct events | Organize complaints, notices, statements, hearings and orders by matter. Compare OCR text with the original scan. |
| Check court records | Enter a CNR, complete the official portal's CAPTCHA and inspect the saved history and available orders. A partial import may leave orders missing. |
| Test an argument | Compare supporting and contrary evidence. Record how a judgment fits, where it differs and what the other side might challenge. |
| Review conduct | Document identity, source quotations, alternative explanations and unresolved concerns. Treat name matches as leads. |
| Plan the next step | Record prerequisites, possible objections, risks, alternatives and reasons to stop. Export review material with indexed annexures for counsel. |

## Get started on Windows

1. Follow the [Windows installation and build guide](WINDOWS.md). This repository contains source code. Generated installers, legal databases and personal files are excluded.
2. Select a protected data folder. Choose your existing folder when upgrading. Set the local password and add a matter.
3. Upload the earliest available record. Check the extracted text and add the next event. Keep a separate backup of the originals.
4. To use optional AI, choose a provider tab and follow [browser sign-in](native/AI-CONNECTIONS.md). Adding a matter creates its conversations automatically. Provider eligibility and client requirements vary.

## Know what gets checked

- A matching quotation helps you find the passage. Its meaning, context and legal effect still need review.
- A file hash helps detect changes to saved bytes. It cannot establish who created a document or whether its contents are true.
- Daily updates cover configured sources. Some entries contain only metadata. Check the last successful update and current official text before relying on a provision or judgment.
- The conduct review pack is unsigned. VigilAI makes no finding of wrongdoing and does not submit a complaint for you.

## Protect your records

The local database and working files are **not encrypted by VigilAI**. Use encrypted storage and a protected Windows account. AI requests can send prompts, record excerpts and tool results to an external provider. Online case lookups disclose the search identifier to the service. Review permissions and redact sensitive material before sharing.

**Never post real case records, names, CNRs, credentials or unredacted screenshots in GitHub issues.** Use fictional examples to report problems.

## Development

Use Python 3.11 on Windows x64. The native build also needs .NET 8, Inno Setup 6, Node.js and npm. From the repository root in PowerShell, prepare the environment and run the backend tests.

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-build.txt -r requirements-dev.txt -r requirements-native-test.txt
.venv\Scripts\python.exe -m pytest -q tests
```

Follow the [native build steps](WINDOWS.md#native-windows-release-025) to package the app and run the isolated Windows interface tests. See the [technical reference](REFERENCE.md) for storage, library coverage, backups and earlier browser workflows.
