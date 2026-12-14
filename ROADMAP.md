# Product direction

The strongest version of VigilAI should make a case auditable: every material claim linked to evidence, every proposed remedy linked to authority, every deadline visible, and every uncertainty explicit. This helps a person contest false or unsupported allegations through lawful process.

## Next implementation priorities

1. **Complete ingestion:** OCR with page images and confidence, DOCX and email support, Hindi/regional-language extraction, document-type classification, version comparison, and a review queue for dates, parties and assertions extracted from documents. Never silently turn extracted assertions into established facts.
2. **Evidence and contradiction matrix:** link each allegation to supporting and adverse material, compare statements across dates, identify inconsistent amounts/locations/timelines, track missing annexures and allow users/counsel to resolve candidate discrepancies. Every automated suggestion needs exact document/page references.
3. **Procedural applicability:** dated legal versions, commencement and savings, central/state applicability, case stage, jurisdiction, limitation and court-calendar rules. Deadline calculation needs source-specific rules and human confirmation.
4. **Judgment treatment:** expand the official judgment corpus through permitted feeds or licensed data, map bench strength and relevant passages, detect subsequent treatment, and separate ratio, dicta, interim observations and factual distinctions. Maintain adverse precedents alongside supportive ones.
5. **Counsel collaboration:** role-based access, assignments, hearing preparation, document requests, fee records, delivery milestones and approvals. A missed task is a record to discuss, not an automatic finding of professional misconduct.
6. **Accountability review:** attach the applicable conduct standard, exact observed event, contemporaneous source, explanation and requested remedy. Separate appeal/review issues from misconduct complaints. Jurisdiction-specific complaint channels and procedural requirements require verification.
7. **Drafting:** document-aware notice and application drafting, verified citation insertion, annexure indexing, tracked revisions, lawyer approval, and PDF/DOCX export. No automatic signature or impersonation of counsel. Any future service/filing needs a distinct authorised workflow.
8. **Case status:** official eCourts/court integrations where access is supported, with manual import fallback. Do not bypass captchas or treat a failed lookup as proof that no hearing/order exists.
9. **Privacy and resilience:** encrypted case storage, authenticated multi-user access, access logs, redaction previews, backup/restore, deletion and retention controls, permission boundaries and malware-isolated document processing before deployment beyond one trusted local user.
10. **Provider integrations:** supported provider-specific subscription authentication only where authorised and documented, alongside manual browser hand-off, API credentials and local models. No collection of provider passwords or session cookies.

## Initial research collection

The local collection starts with original judgments dealing with arrest safeguards, general allegations against relatives, quashing on particular facts, maintenance disclosures and the limits of extra-statutory procedures. These are research starting points, not a promise that a similarly named case will end the same way. The database stores the actual downloaded PDFs rather than generated case citations.

The core constitutional research areas include equality, protection of life and personal liberty, arrest safeguards, remedies and fair process. The app should surface the actual relevant text and adverse authority, then ask counsel to assess applicability to the user's dates, jurisdiction and evidence.

## Release gates

Before offering this to the public: complete a legal-data licence/provenance review, independent security review, jurisdiction-specific lawyer evaluation, citation-accuracy and hallucination evaluation, document-extraction tests on representative scans, accessibility checks, encrypted backup recovery tests, and provider authentication review. The current build is a usable local foundation; these gates are not yet completed.
