"""Offline tests for SEC EDGAR parsing and normalization."""

import hashlib
import unittest
from datetime import date
from decimal import Decimal

import httpx
import respx

from quantmind.preprocess.sec_edgar import (
    SEC_ARCHIVES_URL,
    SEC_SUBMISSIONS_URL,
    SecEdgarClient,
    SecFact,
    SecFiling,
    classify_sec_fact_period,
    compare_sec_fact_candidates,
    enrich_issuer_from_submissions,
    filter_sec_filings,
    normalize_sec_facts,
    parse_company_facts,
    parse_submissions,
    parse_ticker_mapping,
)


class SecEdgarParsingTests(unittest.TestCase):
    def test_ticker_mapping_zero_pads_cik(self):
        result = parse_ticker_mapping(
            {
                "0": {
                    "cik_str": 320193,
                    "ticker": "AAPL",
                    "title": "Apple Inc.",
                }
            }
        )
        self.assertEqual(result["AAPL"].cik, "0000320193")

    def test_submissions_enrich_issuer_with_sic_profile(self):
        from quantmind.preprocess.sec_edgar import SecIssuer

        issuer = SecIssuer(cik="0000320193", name="Apple Inc.", ticker="AAPL")
        enriched = enrich_issuer_from_submissions(
            issuer,
            {
                "name": "Apple Inc.",
                "sic": "3571",
                "sicDescription": "Electronic Computers",
                "tickers": ["AAPL"],
                "exchanges": ["Nasdaq"],
            },
        )
        self.assertEqual(enriched.cik, issuer.cik)
        self.assertEqual(enriched.ticker, "AAPL")
        self.assertEqual(enriched.exchange, "Nasdaq")
        self.assertEqual(enriched.sic_code, "3571")
        self.assertEqual(enriched.sic_description, "Electronic Computers")

    def test_missing_or_malformed_sic_remains_unknown(self):
        from quantmind.preprocess.sec_edgar import SecIssuer

        issuer = enrich_issuer_from_submissions(
            SecIssuer(cik="0000000001", name="Example Co"),
            {"sic": "not-a-code", "sicDescription": "  "},
        )
        self.assertIsNone(issuer.sic_code)
        self.assertIsNone(issuer.sic_description)

    def test_recent_submissions_preserve_amendments_and_document_url(self):
        payload = {
            "filings": {
                "recent": {
                    "accessionNumber": ["0001", "0002"],
                    "filingDate": ["2024-02-01", "2024-02-02"],
                    "reportDate": ["2023-12-31", "2023-12-31"],
                    "form": ["10-K", "10-K/A"],
                    "primaryDocument": ["a.htm", "b.htm"],
                    "primaryDocDescription": ["Annual", "Amended"],
                    "acceptanceDateTime": ["", ""],
                }
            }
        }
        filings = parse_submissions("320193", payload)
        self.assertEqual(len(filings), 2)
        self.assertEqual(filings[1].form, "10-K/A")
        self.assertEqual(
            filings[0].document_url,
            "https://www.sec.gov/Archives/edgar/data/320193/0001/a.htm",
        )
        self.assertEqual(
            len(filter_sec_filings(filings, forms=("10-K", "10-K/A"))),
            2,
        )

    def test_historical_shard_uses_top_level_arrays(self):
        payload = {
            "accessionNumber": ["a"],
            "filingDate": ["2020-01-01"],
            "reportDate": ["2019-09-30"],
            "form": ["10-Q"],
            "primaryDocument": ["q.htm"],
            # Historical shards may omit these optional recent columns.
        }
        filings = parse_submissions("1", payload)
        self.assertEqual(filings[0].report_date, date(2019, 9, 30))

    def test_fact_period_classifier_identifies_duration_lengths(self):
        base = SecFact(
            cik="0000000001",
            taxonomy="us-gaap",
            tag="Revenues",
            label="Revenue",
            value=Decimal("100"),
            unit="USD",
            start=date(2023, 1, 1),
            end=date(2023, 3, 31),
            accession_number="a",
            form="10-Q",
            filed=date(2023, 5, 1),
            fiscal_year=2023,
            fiscal_period="Q1",
            frame="CY2023Q1",
        )
        result = classify_sec_fact_period(base)
        self.assertEqual(result.kind, "quarter_length")
        self.assertEqual(result.duration_days, 90)
        self.assertEqual(result.classification_basis, "calendar_day_count")

        annual = SecFact(
            cik=base.cik,
            taxonomy=base.taxonomy,
            tag=base.tag,
            label=base.label,
            value=Decimal("400"),
            unit=base.unit,
            start=date(2023, 1, 1),
            end=date(2023, 12, 31),
            accession_number="b",
            form="10-K",
            filed=date(2024, 2, 1),
            fiscal_year=2023,
            fiscal_period="FY",
            frame="CY2023",
        )
        self.assertEqual(classify_sec_fact_period(annual).kind, "annual_length")

        fifty_three_week_year = SecFact(
            cik=base.cik,
            taxonomy=base.taxonomy,
            tag=base.tag,
            label=base.label,
            value=Decimal("410"),
            unit=base.unit,
            start=date(2023, 1, 1),
            end=date(2024, 1, 6),
            accession_number="c",
            form="10-K",
            filed=date(2024, 2, 15),
            fiscal_year=2023,
            fiscal_period="FY",
            frame=None,
        )
        self.assertEqual(
            classify_sec_fact_period(fifty_three_week_year).kind,
            "annual_length",
        )

    def test_fact_period_classifier_keeps_instants_and_irregular_periods_distinct(
        self,
    ):
        base = SecFact(
            cik="0000000001",
            taxonomy="us-gaap",
            tag="Assets",
            label="Assets",
            value=Decimal("100"),
            unit="USD",
            start=None,
            end=date(2023, 12, 31),
            accession_number="a",
            form="10-K",
            filed=date(2024, 2, 1),
            fiscal_year=2023,
            fiscal_period="FY",
            frame="CY2023",
        )
        instant = classify_sec_fact_period(base)
        self.assertEqual(instant.kind, "instant")
        self.assertIsNone(instant.duration_days)

        irregular = SecFact(
            cik=base.cik,
            taxonomy=base.taxonomy,
            tag=base.tag,
            label=base.label,
            value=base.value,
            unit=base.unit,
            start=date(2023, 1, 1),
            end=date(2023, 5, 10),
            accession_number="b",
            form="10-Q",
            filed=date(2023, 7, 1),
            fiscal_year=2023,
            fiscal_period="Q2",
            frame=None,
        )
        self.assertEqual(
            classify_sec_fact_period(irregular).kind, "other_duration"
        )

    def test_company_facts_keep_decimal_and_context(self):
        payload = {
            "facts": {
                "us-gaap": {
                    "Revenues": {
                        "label": "Revenue",
                        "units": {
                            "USD": [
                                {
                                    "val": 123.45,
                                    "end": "2023-12-31",
                                    "start": "2023-01-01",
                                    "accn": "abc",
                                    "form": "10-K",
                                    "filed": "2024-02-01",
                                    "fy": 2023,
                                    "fp": "FY",
                                    "frame": "CY2023",
                                }
                            ]
                        },
                    }
                }
            }
        }
        fact = parse_company_facts("1", payload)[0]
        self.assertEqual(fact.value, Decimal("123.45"))
        self.assertEqual(fact.accession_number, "abc")
        self.assertEqual(fact.fiscal_period, "FY")
        self.assertEqual(normalize_sec_facts((fact,))[0][0], "revenue")

    def test_conflicting_same_context_facts_are_not_silently_normalized(self):
        base = SecFact(
            cik="0000000001",
            taxonomy="us-gaap",
            tag="Revenues",
            label="Revenue",
            value=Decimal("100"),
            unit="USD",
            start=date(2023, 1, 1),
            end=date(2023, 12, 31),
            accession_number="same-accession",
            form="10-K",
            filed=date(2024, 2, 1),
            fiscal_year=2023,
            fiscal_period="FY",
            frame=None,
        )
        conflicting = SecFact(
            cik=base.cik,
            taxonomy=base.taxonomy,
            tag=base.tag,
            label=base.label,
            value=Decimal("95"),
            unit=base.unit,
            start=base.start,
            end=base.end,
            accession_number=base.accession_number,
            form=base.form,
            filed=base.filed,
            fiscal_year=base.fiscal_year,
            fiscal_period=base.fiscal_period,
            frame=base.frame,
        )
        comparisons = compare_sec_fact_candidates((base, conflicting))
        self.assertEqual(len(comparisons), 1)
        self.assertEqual(comparisons[0].status, "conflict")
        self.assertIsNone(comparisons[0].selected_fact)
        self.assertEqual(len(comparisons[0].candidates), 2)
        self.assertEqual(normalize_sec_facts((base, conflicting)), ())

    def test_fact_candidates_from_different_issuers_stay_separate(self):
        first = SecFact(
            cik="0000000001",
            taxonomy="us-gaap",
            tag="Revenues",
            label="Revenue",
            value=Decimal("100"),
            unit="USD",
            start=date(2023, 1, 1),
            end=date(2023, 12, 31),
            accession_number="same-accession",
            form="10-K",
            filed=date(2024, 2, 1),
            fiscal_year=2023,
            fiscal_period="FY",
            frame=None,
        )
        second = SecFact(
            cik="0000000002",
            taxonomy=first.taxonomy,
            tag=first.tag,
            label=first.label,
            value=Decimal("95"),
            unit=first.unit,
            start=first.start,
            end=first.end,
            accession_number=first.accession_number,
            form=first.form,
            filed=first.filed,
            fiscal_year=first.fiscal_year,
            fiscal_period=first.fiscal_period,
            frame=first.frame,
        )
        comparisons = compare_sec_fact_candidates((first, second))
        self.assertEqual(len(comparisons), 2)
        self.assertEqual(
            {item.cik for item in comparisons}, {first.cik, second.cik}
        )
        self.assertTrue(
            all(item.status == "consistent" for item in comparisons)
        )

    def test_consistent_alternative_tags_use_preferred_tag(self):
        preferred = SecFact(
            cik="0000000001",
            taxonomy="us-gaap",
            tag="RevenueFromContractWithCustomerExcludingAssessedTax",
            label="Revenue from contracts",
            value=Decimal("100"),
            unit="USD",
            start=date(2023, 1, 1),
            end=date(2023, 12, 31),
            accession_number="same-accession",
            form="10-K",
            filed=date(2024, 2, 1),
            fiscal_year=2023,
            fiscal_period="FY",
            frame=None,
        )
        alternative = SecFact(
            cik=preferred.cik,
            taxonomy=preferred.taxonomy,
            tag="Revenues",
            label="Revenue",
            value=preferred.value,
            unit=preferred.unit,
            start=preferred.start,
            end=preferred.end,
            accession_number=preferred.accession_number,
            form=preferred.form,
            filed=preferred.filed,
            fiscal_year=preferred.fiscal_year,
            fiscal_period=preferred.fiscal_period,
            frame=preferred.frame,
        )
        comparisons = compare_sec_fact_candidates((alternative, preferred))
        self.assertEqual(comparisons[0].status, "consistent")
        self.assertEqual(comparisons[0].selected_fact, preferred)
        self.assertEqual(
            normalize_sec_facts((alternative, preferred)),
            (("revenue", preferred),),
        )

    def test_normalization_keeps_amendments_as_distinct_accessions(self):
        first = SecFact(
            cik="0000000001",
            taxonomy="us-gaap",
            tag="Revenues",
            label="Revenue",
            value=Decimal("100"),
            unit="USD",
            start=date(2023, 1, 1),
            end=date(2023, 12, 31),
            accession_number="original",
            form="10-K",
            filed=date(2024, 2, 1),
            fiscal_year=2023,
            fiscal_period="FY",
            frame=None,
        )
        amended = SecFact(
            cik=first.cik,
            taxonomy=first.taxonomy,
            tag=first.tag,
            label=first.label,
            value=Decimal("95"),
            unit=first.unit,
            start=first.start,
            end=first.end,
            accession_number="amended",
            form="10-K/A",
            filed=date(2024, 3, 1),
            fiscal_year=2023,
            fiscal_period="FY",
            frame=None,
        )
        normalized = normalize_sec_facts((first, amended))
        self.assertEqual(len(normalized), 2)
        self.assertEqual(
            {fact.accession_number for _, fact in normalized},
            {"original", "amended"},
        )

    def test_invalid_nonfinite_values_are_ignored(self):
        payload = {
            "facts": {
                "us-gaap": {
                    "Assets": {
                        "units": {
                            "USD": [
                                {"val": "NaN", "end": "2023-12-31"},
                                {"val": True, "end": "2023-12-31"},
                            ]
                        }
                    }
                }
            }
        }
        self.assertEqual(parse_company_facts("1", payload), ())

    def test_filing_filter_uses_filing_date_and_form(self):
        payload = {
            "filings": {
                "recent": {
                    "accessionNumber": ["a", "b"],
                    "filingDate": ["2023-12-31", "2024-02-01"],
                    "reportDate": ["2023-09-30", "2023-12-31"],
                    "form": ["10-Q", "8-K"],
                    "primaryDocument": ["q.htm", "8k.htm"],
                    "primaryDocDescription": ["Quarterly", "Current"],
                    "acceptanceDateTime": ["", ""],
                }
            }
        }
        filings = parse_submissions("1", payload)
        selected = filter_sec_filings(
            filings,
            forms=("10-Q",),
            start_date=date(2024, 1, 1),
        )
        self.assertEqual(selected, ())


class SecFilingDocumentTests(unittest.IsolatedAsyncioTestCase):
    @respx.mock
    async def test_get_filings_attaches_sec_issuer_profile(self):
        cik = "0000320193"
        payload = {
            "name": "Apple Inc.",
            "sic": "3571",
            "sicDescription": "Electronic Computers",
            "tickers": ["AAPL"],
            "exchanges": ["Nasdaq"],
            "filings": {
                "recent": {
                    "accessionNumber": ["000032019324000001"],
                    "filingDate": ["2024-02-01"],
                    "reportDate": ["2023-12-30"],
                    "form": ["10-K"],
                    "primaryDocument": ["aapl.htm"],
                }
            },
        }
        route = respx.get(SEC_SUBMISSIONS_URL.format(cik=cik)).mock(
            return_value=httpx.Response(200, json=payload)
        )
        async with SecEdgarClient(
            user_agent="QuantMind test test@example.org"
        ) as client:
            issuer, filings, sources = await client.get_filings(cik)
        self.assertTrue(route.called)
        self.assertEqual(issuer.name, "Apple Inc.")
        self.assertEqual(issuer.sic_code, "3571")
        self.assertEqual(issuer.sic_description, "Electronic Computers")
        self.assertEqual(issuer.ticker, "AAPL")
        self.assertEqual(issuer.exchange, "Nasdaq")
        self.assertEqual(len(filings), 1)
        self.assertEqual(len(sources), 1)

    @respx.mock
    async def test_fetch_html_document_extracts_tables_and_hashes_source(self):
        html = (
            "<html><head><title>Annual report</title></head><body>"
            "<h1>Item 1. Business</h1><p>Operations summary.</p>"
            "<table><tr><th>Metric</th><th>Value</th></tr>"
            "<tr><td>Revenue</td><td>125</td></tr></table>"
            "</body></html>"
        )
        filing = SecFiling(
            cik="0000320193",
            accession_number="000032019324000001",
            form="10-K",
            filing_date=date(2024, 2, 1),
            report_date=date(2023, 12, 30),
            primary_document="aapl-20231230.htm",
        )
        url = SEC_ARCHIVES_URL.format(
            cik=320193,
            accession="000032019324000001",
            document="aapl-20231230.htm",
        )
        route = respx.get(url).mock(
            return_value=httpx.Response(
                200,
                text=html,
                headers={"content-type": "text/html; charset=utf-8"},
            )
        )
        user_agent = "QuantMind test test@example.org"
        async with SecEdgarClient(user_agent=user_agent) as client:
            document = await client.get_filing_document(filing)
        self.assertTrue(route.called)
        self.assertEqual(document.filing, filing)
        self.assertEqual(document.content_type, "text/html")
        self.assertIn("Business", document.content)
        self.assertIn("Revenue", document.content)
        self.assertIn("125", document.content)
        self.assertEqual(
            document.source.sha256, hashlib.sha256(html.encode()).hexdigest()
        )
        self.assertEqual(
            route.calls[0].request.headers["User-Agent"], user_agent
        )

    @respx.mock
    async def test_get_text_hashes_official_sec_index_response(self):
        url = (
            "https://www.sec.gov/data-research/sec-markets-data/"
            "insider-transactions-data-sets"
        )
        html = "<html><body><a href='period.zip'>download</a></body></html>"
        route = respx.get(url).mock(
            return_value=httpx.Response(
                200,
                text=html,
                headers={"content-type": "text/html; charset=utf-8"},
            )
        )
        user_agent = "QuantMind SEC index test@example.org"
        async with SecEdgarClient(
            user_agent=user_agent, max_bytes=10_000
        ) as client:
            content, source = await client.get_text(url)
        self.assertTrue(route.called)
        self.assertEqual(content, html)
        self.assertEqual(source.url, url)
        self.assertEqual(
            source.sha256, hashlib.sha256(html.encode()).hexdigest()
        )
        self.assertEqual(
            route.calls[0].request.headers["User-Agent"], user_agent
        )

    @respx.mock
    async def test_get_text_rejects_redirect_outside_sec(self):
        url = "https://www.sec.gov/data-research/sec-markets-data/index"
        route = respx.get(url).mock(
            return_value=httpx.Response(
                302,
                headers={"location": "https://example.com/redirected"},
            )
        )
        async with SecEdgarClient(
            user_agent="QuantMind SEC index test@example.org"
        ) as client:
            with self.assertRaisesRegex(
                ValueError, "redirected outside sec.gov"
            ):
                await client.get_text(url)
        self.assertTrue(route.called)
        self.assertEqual(len(respx.calls), 1)

    async def test_get_text_rejects_non_sec_url_before_request(self):
        async with SecEdgarClient(
            user_agent="QuantMind SEC index test@example.org"
        ) as client:
            with self.assertRaisesRegex(ValueError, "HTTPS sec.gov URL"):
                await client.get_text("https://example.com/index.html")

    async def test_primary_document_path_rejects_traversal(self):
        filing = SecFiling(
            cik="1",
            accession_number="0001",
            form="10-K",
            filing_date=date(2024, 1, 1),
            report_date=None,
            primary_document="../outside.htm",
        )
        with self.assertRaises(ValueError):
            _ = filing.document_url

    @respx.mock
    async def test_document_size_limit_is_enforced(self):
        filing = SecFiling(
            cik="1",
            accession_number="0001",
            form="10-K",
            filing_date=date(2024, 1, 1),
            report_date=None,
            primary_document="report.htm",
        )
        respx.get(filing.document_url).mock(
            return_value=httpx.Response(
                200,
                text="<html><body>Too large</body></html>",
                headers={"content-type": "text/html"},
            )
        )
        async with SecEdgarClient(
            user_agent="QuantMind test test@example.org"
        ) as client:
            with self.assertRaisesRegex(ValueError, "exceeds max_bytes"):
                await client.get_filing_document(filing, max_bytes=8)

    @respx.mock
    async def test_external_redirect_is_rejected_without_following_it(self):
        filing = SecFiling(
            cik="1",
            accession_number="0001",
            form="10-K",
            filing_date=date(2024, 1, 1),
            report_date=None,
            primary_document="report.htm",
        )
        route = respx.get(filing.document_url).mock(
            return_value=httpx.Response(
                302,
                headers={"location": "https://example.com/redirected.htm"},
            )
        )
        async with SecEdgarClient(
            user_agent="QuantMind test test@example.org"
        ) as client:
            with self.assertRaisesRegex(ValueError, "redirect target"):
                await client.get_filing_document(filing)
        self.assertTrue(route.called)
        self.assertEqual(len(respx.calls), 1)

    @respx.mock
    async def test_unsupported_document_content_type_rejected(self):
        filing = SecFiling(
            cik="1",
            accession_number="0001",
            form="10-K",
            filing_date=date(2024, 1, 1),
            report_date=None,
            primary_document="report.pdf",
        )
        respx.get(filing.document_url).mock(
            return_value=httpx.Response(
                200,
                content=b"%PDF",
                headers={"content-type": "application/pdf"},
            )
        )
        async with SecEdgarClient(
            user_agent="QuantMind test test@example.org"
        ) as client:
            with self.assertRaisesRegex(ValueError, "Unsupported SEC filing"):
                await client.get_filing_document(filing)


if __name__ == "__main__":
    unittest.main()
