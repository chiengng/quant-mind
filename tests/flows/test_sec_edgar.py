"""Mocked end-to-end SEC collection flow tests."""

import unittest
from datetime import date
from decimal import Decimal

import httpx
import respx

from quantmind.configs.sec_edgar import (
    SecFilingDocumentsCfg,
    SecFinancialsCfg,
    SecInlineXbrlCfg,
    SecTaxonomyCfg,
)
from quantmind.flows.sec_edgar import (
    collect_sec_filing_documents,
    collect_sec_financials,
    collect_sec_inline_xbrl,
    collect_sec_taxonomy,
)
from quantmind.preprocess.sec_edgar import (
    SEC_ARCHIVES_URL,
    SEC_FACTS_URL,
    SEC_SUBMISSIONS_FILE_URL,
    SEC_SUBMISSIONS_URL,
    SEC_TICKERS_URL,
)


class SecCollectionFlowTests(unittest.IsolatedAsyncioTestCase):
    @respx.mock
    async def test_collects_ticker_filings_and_company_facts(self):
        ticker_payload = {
            "0": {
                "cik_str": 320193,
                "ticker": "AAPL",
                "title": "Apple Inc.",
            }
        }
        submissions = {
            "filings": {
                "recent": {
                    "accessionNumber": ["0001"],
                    "filingDate": ["2024-02-01"],
                    "reportDate": ["2023-12-30"],
                    "form": ["10-K"],
                    "primaryDocument": ["aapl.htm"],
                    "primaryDocDescription": ["Annual report"],
                    "acceptanceDateTime": ["20240201120000"],
                }
            }
        }
        facts = {
            "facts": {
                "us-gaap": {
                    "Revenues": {
                        "label": "Revenue",
                        "units": {
                            "USD": [
                                {
                                    "val": 100,
                                    "start": "2023-01-01",
                                    "end": "2023-12-30",
                                    "accn": "0001",
                                    "form": "10-K",
                                    "filed": "2024-02-01",
                                }
                            ]
                        },
                    }
                }
            }
        }
        headers = {"User-Agent": "QuantMind test test@example.org"}
        respx.get(SEC_TICKERS_URL).mock(
            return_value=httpx.Response(200, json=ticker_payload)
        )
        respx.get(SEC_SUBMISSIONS_URL.format(cik="0000320193")).mock(
            return_value=httpx.Response(200, json=submissions)
        )
        respx.get(SEC_FACTS_URL.format(cik="0000320193")).mock(
            return_value=httpx.Response(200, json=facts)
        )
        cfg = SecFinancialsCfg(
            user_agent=headers["User-Agent"], start_date=date(2024, 1, 1)
        )
        result = await collect_sec_financials("AAPL", cfg=cfg)
        self.assertEqual(result.issuer.cik, "0000320193")
        self.assertEqual(len(result.filings), 1)
        self.assertEqual(result.normalized[0][0], "revenue")
        self.assertEqual(result.normalized[0][1].value, 100)
        self.assertEqual(len(result.sources), 2)
        self.assertEqual(len(respx.calls), 3)
        self.assertEqual(
            respx.calls[0].request.headers["User-Agent"], headers["User-Agent"]
        )

    @respx.mock
    async def test_historical_shard_with_end_date_only_is_loaded_and_filtered(
        self,
    ):
        ticker_payload = {
            "0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}
        }
        submissions = {
            "filings": {
                "recent": {
                    "accessionNumber": ["recent"],
                    "filingDate": ["2024-02-01"],
                    "reportDate": ["2023-12-31"],
                    "form": ["10-K"],
                    "primaryDocument": ["recent.htm"],
                },
                "files": [
                    {
                        "name": "CIK0000320193-submissions-001.json",
                        "filingFrom": "2020-01-01",
                        "filingTo": "2020-12-31",
                    }
                ],
            }
        }
        historical_shard = {
            "accessionNumber": ["historical"],
            "filingDate": ["2020-02-01"],
            "reportDate": ["2019-12-31"],
            "form": ["10-K"],
            "primaryDocument": ["historical.htm"],
        }
        facts = {
            "facts": {
                "us-gaap": {
                    "Revenues": {
                        "label": "Revenue",
                        "units": {
                            "USD": [
                                {
                                    "val": 90,
                                    "start": "2019-01-01",
                                    "end": "2019-12-31",
                                    "accn": "historical",
                                    "form": "10-K",
                                    "filed": "2020-02-01",
                                },
                                {
                                    "val": 100,
                                    "start": "2023-01-01",
                                    "end": "2023-12-31",
                                    "accn": "recent",
                                    "form": "10-K",
                                    "filed": "2024-02-01",
                                },
                            ]
                        },
                    }
                }
            }
        }
        respx.get(SEC_TICKERS_URL).mock(
            return_value=httpx.Response(200, json=ticker_payload)
        )
        respx.get(SEC_SUBMISSIONS_URL.format(cik="0000320193")).mock(
            return_value=httpx.Response(200, json=submissions)
        )
        shard_url = SEC_SUBMISSIONS_FILE_URL.format(
            name="CIK0000320193-submissions-001.json"
        )
        respx.get(shard_url).mock(
            return_value=httpx.Response(200, json=historical_shard)
        )
        respx.get(SEC_FACTS_URL.format(cik="0000320193")).mock(
            return_value=httpx.Response(200, json=facts)
        )
        cfg = SecFinancialsCfg(
            user_agent="QuantMind test test@example.org",
            end_date=date(2021, 1, 1),
        )

        result = await collect_sec_financials("AAPL", cfg=cfg)

        self.assertEqual(
            [filing.accession_number for filing in result.filings],
            ["historical"],
        )
        self.assertEqual(
            [fact.accession_number for fact in result.facts], ["historical"]
        )
        self.assertEqual(len(result.sources), 3)
        self.assertTrue(respx.get(shard_url).called)

    @respx.mock
    async def test_collects_bounded_primary_filing_document_without_facts(self):
        ticker_payload = {
            "0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}
        }
        submissions = {
            "filings": {
                "recent": {
                    "accessionNumber": [
                        "000032019324000001",
                        "000032019324000002",
                    ],
                    "filingDate": ["2024-02-01", "2024-03-01"],
                    "reportDate": ["2023-12-30", "2024-01-31"],
                    "form": ["10-K", "10-Q"],
                    "primaryDocument": ["annual.htm", "quarter.htm"],
                }
            }
        }
        html = (
            "<html><body><h1>Business</h1><p>Long description.</p>"
            "<table><tr><th>Revenue</th><th>Value</th></tr>"
            "<tr><td>Products</td><td>125</td></tr></table></body></html>"
        )
        respx.get(SEC_TICKERS_URL).mock(
            return_value=httpx.Response(200, json=ticker_payload)
        )
        respx.get(SEC_SUBMISSIONS_URL.format(cik="0000320193")).mock(
            return_value=httpx.Response(200, json=submissions)
        )
        document_url = SEC_ARCHIVES_URL.format(
            cik=320193, accession="000032019324000001", document="annual.htm"
        )
        document_route = respx.get(document_url).mock(
            return_value=httpx.Response(
                200,
                text=html,
                headers={"content-type": "text/html; charset=utf-8"},
            )
        )
        cfg = SecFilingDocumentsCfg(
            user_agent="QuantMind test test@example.org",
            start_date=date(2024, 1, 1),
            max_documents=1,
        )
        result = await collect_sec_filing_documents("AAPL", cfg=cfg)
        self.assertEqual(result.issuer.name, "Apple Inc.")
        self.assertEqual(len(result.documents), 1)
        self.assertTrue(document_route.called)
        self.assertIn("125", result.documents[0].content)
        self.assertEqual(len(result.sources), 1)
        self.assertEqual(len(respx.calls), 3)
        self.assertNotIn(
            SEC_FACTS_URL.format(cik="0000320193"),
            [str(call.request.url) for call in respx.calls],
        )
        self.assertTrue(result.documents[0].source.sha256)

    @respx.mock
    async def test_collects_inline_xbrl_resources_without_company_facts(self):
        ticker_payload = {
            "0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}
        }
        submissions = {
            "filings": {
                "recent": {
                    "accessionNumber": ["000032019324000001"],
                    "filingDate": ["2024-02-01"],
                    "reportDate": ["2023-12-30"],
                    "form": ["10-K"],
                    "primaryDocument": ["annual.htm"],
                }
            }
        }
        html = (
            '<html xmlns:ix="http://www.xbrl.org/2013/inlineXBRL" '
            'xmlns:xbrli="http://www.xbrl.org/2003/instance" '
            'xmlns:ixt="http://www.xbrl.org/inlineXBRL/transformation/2020-02-12" '
            'xmlns:us-gaap="http://fasb.org/us-gaap/2024" '
            'xmlns:iso4217="http://www.xbrl.org/2003/iso4217">'
            "<ix:header><ix:resources>"
            '<xbrli:context id="C1"><xbrli:entity>'
            '<xbrli:identifier scheme="https://www.sec.gov/CIK">320193</xbrli:identifier>'
            "</xbrli:entity><xbrli:period>"
            "<xbrli:instant>2023-12-30</xbrli:instant>"
            "</xbrli:period></xbrli:context>"
            '<xbrli:unit id="USD"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>'
            "</ix:resources></ix:header><body>"
            '<ix:nonFraction name="us-gaap:Assets" contextRef="C1" '
            'unitRef="USD" format="ixt:numdotdecimal">123.45</ix:nonFraction>'
            "</body></html>"
        )
        respx.get(SEC_TICKERS_URL).mock(
            return_value=httpx.Response(200, json=ticker_payload)
        )
        respx.get(SEC_SUBMISSIONS_URL.format(cik="0000320193")).mock(
            return_value=httpx.Response(200, json=submissions)
        )
        document_url = SEC_ARCHIVES_URL.format(
            cik=320193,
            accession="000032019324000001",
            document="annual.htm",
        )
        document_route = respx.get(document_url).mock(
            return_value=httpx.Response(
                200,
                text=html,
                headers={"content-type": "text/html; charset=utf-8"},
            )
        )
        cfg = SecInlineXbrlCfg(
            user_agent="QuantMind test test@example.org",
            start_date=date(2024, 1, 1),
            max_documents=1,
        )
        result = await collect_sec_inline_xbrl("AAPL", cfg=cfg)

        self.assertEqual(result.issuer.name, "Apple Inc.")
        self.assertEqual(len(result.documents), 1)
        self.assertTrue(document_route.called)
        self.assertEqual(len(result.documents[0].data.facts), 1)
        self.assertEqual(
            result.documents[0].data.facts[0].decimal_value, Decimal("123.45")
        )
        self.assertEqual(result.documents[0].data.contexts[0].id, "C1")
        self.assertEqual(result.documents[0].data.units[0].id, "USD")
        self.assertEqual(len(result.sources), 2)
        self.assertNotIn(
            SEC_FACTS_URL.format(cik="0000320193"),
            [str(call.request.url) for call in respx.calls],
        )
        self.assertTrue(result.documents[0].source.sha256)

    @respx.mock
    async def test_collects_local_taxonomy_schema_and_linkbase(self):
        ticker_payload = {
            "0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}
        }
        submissions = {
            "filings": {
                "recent": {
                    "accessionNumber": ["000032019324000001"],
                    "filingDate": ["2024-02-01"],
                    "reportDate": ["2023-12-30"],
                    "form": ["10-K"],
                    "primaryDocument": ["annual.htm"],
                }
            }
        }
        html = (
            '<html xmlns:link="http://www.xbrl.org/2003/linkbase" '
            'xmlns:xlink="http://www.w3.org/1999/xlink">'
            '<link:schemaRef xlink:type="simple" xlink:href="acme.xsd"/>'
            "</html>"
        )
        schema = """\
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
 xmlns:link="http://www.xbrl.org/2003/linkbase"
 xmlns:xlink="http://www.w3.org/1999/xlink"
 xmlns:xbrli="http://www.xbrl.org/2003/instance"
 targetNamespace="urn:acme">
 <xs:element id="Revenue" name="Revenue" type="xbrli:monetaryItemType"
  substitutionGroup="xbrli:item" xbrli:periodType="duration"/>
 <xs:element id="Cost" name="Cost" type="xbrli:monetaryItemType"
  substitutionGroup="xbrli:item" xbrli:periodType="duration"/>
 <xs:annotation><xs:appinfo>
  <link:linkbaseRef xlink:type="simple" xlink:href="acme_pre.xml"/>
  <link:roleType roleURI="urn:role:stmt" id="stmt">
   <link:definition>Primary financial statement</link:definition>
   <link:usedOn>link:presentationLink</link:usedOn>
  </link:roleType>
  <link:arcroleType arcroleURI="urn:arcrole:custom" id="custom"
   cyclesAllowed="none">
   <link:definition>Custom calculation relationship</link:definition>
   <link:usedOn>link:calculationArc</link:usedOn>
  </link:arcroleType>
 </xs:appinfo></xs:annotation>
</xs:schema>
"""
        linkbase = """\
<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase"
 xmlns:xlink="http://www.w3.org/1999/xlink"
 xmlns:ref="urn:example:reference">
 <link:presentationLink xlink:type="extended" xlink:role="urn:role:stmt">
  <link:loc xlink:label="revenue" xlink:href="acme.xsd#Revenue"/>
  <link:loc xlink:label="cost" xlink:href="acme.xsd#Cost"/>
  <link:presentationArc xlink:from="revenue" xlink:to="cost"
   xlink:arcrole="http://www.xbrl.org/2003/arcrole/parent-child"
   order="1"/>
 </link:presentationLink>
 <link:labelLink xlink:type="extended" xlink:role="urn:role:labels">
  <link:loc xlink:label="revenue" xlink:href="acme.xsd#Revenue"/>
  <link:label xlink:label="label-en"
   xlink:role="http://www.xbrl.org/2003/role/label"
   xml:lang="en">Revenue</link:label>
  <link:labelArc xlink:from="revenue" xlink:to="label-en"
   xlink:arcrole="http://www.xbrl.org/2003/arcrole/concept-label"/>
 </link:labelLink>
 <link:referenceLink xlink:type="extended"
  xlink:role="urn:role:references">
  <link:loc xlink:label="revenue" xlink:href="acme.xsd#Revenue"/>
  <link:reference xlink:label="ref1" xlink:role="urn:role:authoritative"
   xml:lang="en">
   <ref:Name>Accounting Standards Codification</ref:Name>
   <ref:Paragraph>606-10-25-1</ref:Paragraph>
  </link:reference>
  <link:referenceArc xlink:from="revenue" xlink:to="ref1"
   xlink:arcrole="http://www.xbrl.org/2003/arcrole/concept-reference"/>
 </link:referenceLink>
</link:linkbase>
"""
        respx.get(SEC_TICKERS_URL).mock(
            return_value=httpx.Response(200, json=ticker_payload)
        )
        respx.get(SEC_SUBMISSIONS_URL.format(cik="0000320193")).mock(
            return_value=httpx.Response(200, json=submissions)
        )
        document_url = SEC_ARCHIVES_URL.format(
            cik=320193,
            accession="000032019324000001",
            document="annual.htm",
        )
        schema_url = SEC_ARCHIVES_URL.format(
            cik=320193,
            accession="000032019324000001",
            document="acme.xsd",
        )
        linkbase_url = SEC_ARCHIVES_URL.format(
            cik=320193,
            accession="000032019324000001",
            document="acme_pre.xml",
        )
        document_route = respx.get(document_url).mock(
            return_value=httpx.Response(
                200, text=html, headers={"content-type": "text/html"}
            )
        )
        schema_route = respx.get(schema_url).mock(
            return_value=httpx.Response(
                200, text=schema, headers={"content-type": "application/xml"}
            )
        )
        linkbase_route = respx.get(linkbase_url).mock(
            return_value=httpx.Response(
                200,
                text=linkbase,
                headers={"content-type": "application/xml"},
            )
        )
        cfg = SecTaxonomyCfg(
            user_agent="QuantMind test test@example.org",
            start_date=date(2024, 1, 1),
            max_documents=1,
        )

        result = await collect_sec_taxonomy("AAPL", cfg=cfg)

        self.assertEqual(len(result.documents), 1)
        document = result.documents[0]
        self.assertTrue(document_route.called)
        self.assertTrue(schema_route.called)
        self.assertTrue(linkbase_route.called)
        self.assertEqual(len(document.data.concepts), 2)
        self.assertEqual(len(document.data.relationships), 1)
        self.assertEqual(document.data.relationships[0].network, "presentation")
        self.assertEqual(document.data.relationships[0].order, "1")
        self.assertEqual(document.data.labels[0].text, "Revenue")
        self.assertEqual(document.data.labels[0].link_role, "urn:role:labels")
        self.assertEqual(
            document.data.references[0].link_role, "urn:role:references"
        )
        self.assertEqual(
            document.data.references[0].arcrole,
            "http://www.xbrl.org/2003/arcrole/concept-reference",
        )
        self.assertEqual(
            document.data.relationship_networks[0].roots,
            ("{urn:acme}Revenue",),
        )
        self.assertEqual(len(document.data.role_definitions), 1)
        self.assertEqual(
            document.data.role_definitions[0].definition,
            "Primary financial statement",
        )
        self.assertEqual(len(document.data.arcrole_definitions), 1)
        self.assertEqual(
            document.data.arcrole_definitions[0].cycles_allowed, "none"
        )
        self.assertEqual(len(document.data.references), 1)
        self.assertEqual(
            document.data.references[0].parts[0],
            (
                "{urn:example:reference}Name",
                "Accounting Standards Codification",
            ),
        )
        self.assertEqual(len(document.taxonomy_sources), 2)
        self.assertTrue(document.source.sha256)
        self.assertTrue(
            all(source.sha256 for source in document.taxonomy_sources)
        )
        self.assertEqual(len(result.sources), 4)
        self.assertEqual(
            [call.request.headers["User-Agent"] for call in respx.calls],
            ["QuantMind test test@example.org"] * 5,
        )
        self.assertNotIn(
            SEC_FACTS_URL.format(cik="0000320193"),
            [str(call.request.url) for call in respx.calls],
        )

    @respx.mock
    async def test_external_schema_ref_is_skipped_without_a_request(self):
        ticker_payload = {
            "0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}
        }
        submissions = {
            "filings": {
                "recent": {
                    "accessionNumber": ["000032019324000001"],
                    "filingDate": ["2024-02-01"],
                    "reportDate": ["2023-12-30"],
                    "form": ["10-K"],
                    "primaryDocument": ["annual.htm"],
                }
            }
        }
        html = (
            '<html xmlns:link="http://www.xbrl.org/2003/linkbase" '
            'xmlns:xlink="http://www.w3.org/1999/xlink">'
            '<link:schemaRef xlink:href="https://example.com/evil.xsd"/>'
            "</html>"
        )
        respx.get(SEC_TICKERS_URL).mock(
            return_value=httpx.Response(200, json=ticker_payload)
        )
        respx.get(SEC_SUBMISSIONS_URL.format(cik="0000320193")).mock(
            return_value=httpx.Response(200, json=submissions)
        )
        document_url = SEC_ARCHIVES_URL.format(
            cik=320193,
            accession="000032019324000001",
            document="annual.htm",
        )
        respx.get(document_url).mock(
            return_value=httpx.Response(
                200, text=html, headers={"content-type": "text/html"}
            )
        )
        external_route = respx.get("https://example.com/evil.xsd").mock(
            return_value=httpx.Response(200, text="<schema/>")
        )
        cfg = SecTaxonomyCfg(
            user_agent="QuantMind test test@example.org",
            start_date=date(2024, 1, 1),
            max_documents=1,
        )

        result = await collect_sec_taxonomy("AAPL", cfg=cfg)

        self.assertFalse(external_route.called)
        self.assertEqual(len(result.documents[0].taxonomy_sources), 0)
        self.assertTrue(
            any(
                "Unresolved entry_schema" in warning
                for warning in result.warnings
            )
        )

    @respx.mock
    async def test_resolves_imported_standard_schemas_and_cross_schema_locators(
        self,
    ):
        ticker_payload = {
            "0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}
        }
        submissions = {
            "filings": {
                "recent": {
                    "accessionNumber": ["000032019324000001"],
                    "filingDate": ["2024-02-01"],
                    "reportDate": ["2023-12-30"],
                    "form": ["10-K"],
                    "primaryDocument": ["annual.htm"],
                }
            }
        }
        html = (
            '<html xmlns:link="http://www.xbrl.org/2003/linkbase" '
            'xmlns:xlink="http://www.w3.org/1999/xlink">'
            '<link:schemaRef xlink:href="acme.xsd"/>'
            "</html>"
        )
        local_schema = """\
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
 xmlns:link="http://www.xbrl.org/2003/linkbase"
 xmlns:xlink="http://www.w3.org/1999/xlink"
 targetNamespace="urn:acme">
 <xs:import namespace="http://fasb.org/us-gaap/2026"
  schemaLocation="https://xbrl.fasb.org/us-gaap/2026/elts/us-gaap-2026.xsd"/>
 <xs:element id="CustomRevenue" name="CustomRevenue" type="xs:string"/>
 <xs:annotation><xs:appinfo>
  <link:linkbaseRef xlink:href="acme_pre.xml"/>
 </xs:appinfo></xs:annotation>
</xs:schema>
"""
        gaap_schema = """\
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
 targetNamespace="http://fasb.org/us-gaap/2026">
 <xs:import namespace="http://xbrl.sec.gov/dei/2026"
  schemaLocation="https://xbrl.sec.gov/dei/2026/dei-2026.xsd"/>
 <xs:element id="Revenue" name="Revenue" type="xs:decimal"/>
</xs:schema>
"""
        dei_schema = """\
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
 targetNamespace="http://xbrl.sec.gov/dei/2026">
 <xs:element id="EntityRegistrantName" name="EntityRegistrantName"
  type="xs:string"/>
</xs:schema>
"""
        linkbase = """\
<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase"
 xmlns:xlink="http://www.w3.org/1999/xlink">
 <link:roleRef xlink:href="https://xbrl.sec.gov/dei/2026/dei-2026.xsd#role"/>
 <link:presentationLink xlink:type="extended" xlink:role="urn:role:stmt">
  <link:loc xlink:label="gaap"
   xlink:href="https://xbrl.fasb.org/us-gaap/2026/elts/us-gaap-2026.xsd#Revenue"/>
  <link:loc xlink:label="custom" xlink:href="acme.xsd#CustomRevenue"/>
  <link:loc xlink:label="blocked"
   xlink:href="https://example.com/evil.xsd#Nope"/>
  <link:presentationArc xlink:from="gaap" xlink:to="custom"
   xlink:arcrole="http://www.xbrl.org/2003/arcrole/parent-child"
   order="1"/>
 </link:presentationLink>
</link:linkbase>
"""
        respx.get(SEC_TICKERS_URL).mock(
            return_value=httpx.Response(200, json=ticker_payload)
        )
        respx.get(SEC_SUBMISSIONS_URL.format(cik="0000320193")).mock(
            return_value=httpx.Response(200, json=submissions)
        )
        document_url = SEC_ARCHIVES_URL.format(
            cik=320193,
            accession="000032019324000001",
            document="annual.htm",
        )
        schema_url = SEC_ARCHIVES_URL.format(
            cik=320193,
            accession="000032019324000001",
            document="acme.xsd",
        )
        linkbase_url = SEC_ARCHIVES_URL.format(
            cik=320193,
            accession="000032019324000001",
            document="acme_pre.xml",
        )
        gaap_url = "https://xbrl.fasb.org/us-gaap/2026/elts/us-gaap-2026.xsd"
        dei_url = "https://xbrl.sec.gov/dei/2026/dei-2026.xsd"

        respx.get(document_url).mock(
            return_value=httpx.Response(
                200, text=html, headers={"content-type": "text/html"}
            )
        )
        respx.get(schema_url).mock(
            return_value=httpx.Response(
                200,
                text=local_schema,
                headers={"content-type": "application/xml"},
            )
        )
        gaap_route = respx.get(gaap_url).mock(
            return_value=httpx.Response(
                200,
                text=gaap_schema,
                headers={"content-type": "application/xml"},
            )
        )
        dei_route = respx.get(dei_url).mock(
            return_value=httpx.Response(
                200,
                text=dei_schema,
                headers={"content-type": "application/xml"},
            )
        )
        respx.get(linkbase_url).mock(
            return_value=httpx.Response(
                200,
                text=linkbase,
                headers={"content-type": "application/xml"},
            )
        )
        blocked_route = respx.get("https://example.com/evil.xsd").mock(
            return_value=httpx.Response(200, text="<xs:schema/>")
        )
        cfg = SecTaxonomyCfg(
            user_agent="QuantMind test test@example.org",
            start_date=date(2024, 1, 1),
            max_documents=1,
        )

        result = await collect_sec_taxonomy("AAPL", cfg=cfg)

        data = result.documents[0].data
        self.assertTrue(gaap_route.called)
        self.assertTrue(dei_route.called)
        self.assertFalse(blocked_route.called)
        self.assertEqual(len(data.schema_urls), 3)
        self.assertEqual(len(data.entry_schema_urls), 1)
        self.assertEqual(len(data.linkbase_urls), 1)
        self.assertEqual(len(data.concepts), 3)
        self.assertEqual(len(data.relationships), 1)
        relationship = data.relationships[0]
        self.assertEqual(
            relationship.from_qname,
            "{http://fasb.org/us-gaap/2026}Revenue",
        )
        self.assertEqual(
            relationship.to_qname,
            "{urn:acme}CustomRevenue",
        )
        self.assertTrue(
            any(
                "example.com" in reference.href
                for reference in data.unresolved_references
            )
        )
        self.assertEqual(len(result.documents[0].taxonomy_sources), 4)
        self.assertTrue(
            all(
                call.request.headers["User-Agent"]
                == "QuantMind test test@example.org"
                for call in respx.calls
            )
        )


if __name__ == "__main__":
    unittest.main()
