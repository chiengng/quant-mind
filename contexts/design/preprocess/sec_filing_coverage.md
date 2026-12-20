# Expand SEC filing coverage for Greenwald research

## Quick Summary

- **Purpose**: Make issuer-submitted registration, prospectus, transaction, security-class and insider-sale filings available to the existing bounded SEC document and archive collectors.
- **Read when**: Researching share issuance, dilution, capital raises, mergers, tender offers, employee equity plans, insider-sale notices or changes in registered security classes.
- **Load next**: Read the [SEC EDGAR guide](../../../docs/sec_edgar.md#additional-filing-types-for-greenwald-research) and the form whitelist in `quantmind/configs/sec_edgar.py`.
- **Status**: Implemented as an expansion of accepted form identifiers. The default collection remains focused on 10-K/10-Q filings.

## Contents

- [Filing families](#filing-families)
- [Collection behavior](#collection-behavior)
- [Filer identity and completeness](#filer-identity-and-completeness)

## Filing families

The accepted form set includes:

- Registration statements and prospectuses: S-1/S-3/S-4/S-8/S-11 and F-1/F-3/F-4, amendments and supported automatic shelf forms.
- Prospectus supplements and free-writing prospectuses: 424B1–424B5, 424B7, 424B8 and FWP.
- Registered security classes and employee plans: 8-A, 8-A12B, 8-A12G, 10-12B, 10-12G and 11-K.
- Insider sale notices: Forms 144 and 144/A.
- Tender offers and mergers: SC TO-T, SC TO-I, SC 14D9, SC 13E3, and preliminary/definitive merger proxy forms.

The exact accepted identifiers are the whitelist in `SecFinancialsCfg.validate_forms`; unsupported or mistyped form strings fail configuration validation rather than silently returning an empty collection.

## Collection behavior

The existing `collect_sec_filing_documents` and `collect_sec_filing_archive` operations accept the expanded form set through their shared configuration. No new downloader or duplicate archive abstraction is introduced. Existing SEC request pacing, byte/document limits, archive safety checks, extracted-document provenance and warnings remain in force.

The default forms are unchanged. Researchers must opt in to these additional forms and set suitable date and document/archive limits. Not every form contains financial statements, XBRL or a downloadable exhibit; the source filing index remains authoritative for what was actually available.

## Filer identity and completeness

This expansion makes additional filing categories requestable from the queried CIK's submissions history. It does not solve cross-filer discovery. Forms 3/4/5, 13D/G, 13F and Form 144 may be filed by insiders, beneficial owners or institutional managers rather than the operating issuer. Their coverage requires cross-filer discovery or the relevant SEC datasets.

The form whitelist is not a completeness guarantee. Paper submissions, missing electronic artifacts, unsupported extraction formats and documents filed under other CIKs remain separate coverage limitations. Collection results and warnings must be reviewed.
