"""Offline taxonomy schema/linkbase parser tests."""

import unittest

from quantmind.preprocess.sec_taxonomy import (
    extract_schema_refs,
    parse_taxonomy_linkbase,
    parse_taxonomy_schema,
    validate_sec_taxonomy_url,
)

SCHEMA_URL = (
    "https://www.sec.gov/Archives/edgar/data/320193/"
    "000032019324000001/acme.xsd"
)
LINKBASE_URL = (
    "https://www.sec.gov/Archives/edgar/data/320193/"
    "000032019324000001/acme_pre.xml"
)

SCHEMA = """\
<xs:schema
 xmlns:xs="http://www.w3.org/2001/XMLSchema"
 xmlns:link="http://www.xbrl.org/2003/linkbase"
 xmlns:xlink="http://www.w3.org/1999/xlink"
 xmlns:xbrli="http://www.xbrl.org/2003/instance"
 xmlns:xbrldt="http://xbrl.org/2005/xbrldt"
 targetNamespace="https://example.com/acme/2024">
 <xs:element id="Revenue" name="Revenue"
  type="xbrli:monetaryItemType" substitutionGroup="xbrli:item"
  xbrli:periodType="duration" xbrli:balance="credit"/>
 <xs:element id="ProductAxis" name="ProductAxis"
  type="xbrli:stringItemType" substitutionGroup="xbrldt:dimensionItem"
  xbrli:periodType="instant" abstract="true"/>
 <xs:annotation><xs:appinfo>
  <link:linkbaseRef xlink:type="simple" xlink:href="acme_pre.xml"/>
 </xs:appinfo></xs:annotation>
</xs:schema>
"""

LINKBASE = """\
<link:linkbase
 xmlns:link="http://www.xbrl.org/2003/linkbase"
 xmlns:xlink="http://www.w3.org/1999/xlink"
 xmlns:xbrldt="http://xbrl.org/2005/xbrldt">
 <link:presentationLink xlink:type="extended" xlink:role="urn:role:statement">
  <link:loc xlink:type="locator" xlink:label="rev"
   xlink:href="acme.xsd#Revenue"/>
  <link:loc xlink:type="locator" xlink:label="axis"
   xlink:href="acme.xsd#ProductAxis"/>
  <link:presentationArc xlink:type="arc" xlink:from="rev" xlink:to="axis"
   xlink:arcrole="http://www.xbrl.org/2003/arcrole/parent-child"
   order="1" preferredLabel="urn:label:terse"/>
 </link:presentationLink>
 <link:calculationLink xlink:type="extended" xlink:role="urn:role:calc">
  <link:loc xlink:label="rev" xlink:href="acme.xsd#Revenue"/>
  <link:loc xlink:label="axis" xlink:href="acme.xsd#ProductAxis"/>
  <link:calculationArc xlink:from="rev" xlink:to="axis"
   xlink:arcrole="http://www.xbrl.org/2003/arcrole/summation-item"
   order="2" weight="-1"/>
 </link:calculationLink>
 <link:definitionLink xlink:type="extended" xlink:role="urn:role:defs">
  <link:loc xlink:label="rev" xlink:href="acme.xsd#Revenue"/>
  <link:loc xlink:label="axis" xlink:href="acme.xsd#ProductAxis"/>
  <link:definitionArc xlink:from="rev" xlink:to="axis"
   xlink:arcrole="http://xbrl.org/int/dim/arcrole/all"
   xbrldt:closed="true" xbrldt:contextElement="segment"
   xbrldt:targetRole="urn:role:members" xbrldt:usable="false"/>
 </link:definitionLink>
 <link:labelLink xlink:type="extended" xlink:role="urn:role:labels">
  <link:loc xlink:label="rev" xlink:href="acme.xsd#Revenue"/>
  <link:label xlink:label="label-en"
   xlink:role="http://www.xbrl.org/2003/role/label"
   xml:lang="en">Revenue (product)</link:label>
  <link:labelArc xlink:from="rev" xlink:to="label-en"
   xlink:arcrole="http://www.xbrl.org/2003/arcrole/concept-label"/>
 </link:labelLink>
</link:linkbase>
"""


class TaxonomyParserTests(unittest.TestCase):
    def test_discovers_unique_schema_refs_from_inline_html(self):
        html = """
        <html><body>
          <link:schemaRef xlink:href="acme.xsd"/>
          <link:schemaRef xlink:href="acme.xsd"/>
          <link:schemaRef xlink:href="other.xsd"/>
        </body></html>
        """
        self.assertEqual(
            extract_schema_refs(html), ("acme.xsd", "other.xsd")
        )

    def test_extracts_concept_definitions_and_linkbase_references(self):
        result = parse_taxonomy_schema(SCHEMA, source_url=SCHEMA_URL)
        concepts = {concept.name: concept for concept in result.concepts}

        revenue = concepts["Revenue"]
        self.assertEqual(
            revenue.qname, "{https://example.com/acme/2024}Revenue"
        )
        self.assertEqual(
            revenue.type_qname,
            "{http://www.xbrl.org/2003/instance}monetaryItemType",
        )
        self.assertEqual(
            revenue.substitution_group,
            "{http://www.xbrl.org/2003/instance}item",
        )
        self.assertEqual(revenue.period_type, "duration")
        self.assertEqual(revenue.balance, "credit")
        self.assertFalse(revenue.abstract)

        axis = concepts["ProductAxis"]
        self.assertTrue(axis.abstract)
        self.assertEqual(
            axis.substitution_group,
            "{http://xbrl.org/2005/xbrldt}dimensionItem",
        )
        self.assertEqual(result.linkbase_refs, ("acme_pre.xml",))
        self.assertEqual(dict(result.fragment_map)["Revenue"], revenue.qname)

    def test_extracts_relationship_networks_and_concept_labels(self):
        schema = parse_taxonomy_schema(SCHEMA, source_url=SCHEMA_URL)
        indexes = {SCHEMA_URL: dict(schema.fragment_map)}
        relationships, labels = parse_taxonomy_linkbase(
            LINKBASE, source_url=LINKBASE_URL, schemas=indexes
        )

        by_network = {item.network: item for item in relationships}
        self.assertEqual(
            set(by_network), {"presentation", "calculation", "definition"}
        )

        presentation = by_network["presentation"]
        self.assertEqual(
            presentation.from_qname,
            "{https://example.com/acme/2024}Revenue",
        )
        self.assertEqual(
            presentation.to_qname,
            "{https://example.com/acme/2024}ProductAxis",
        )
        self.assertEqual(presentation.order, "1")
        self.assertEqual(presentation.preferred_label, "urn:label:terse")

        calculation = by_network["calculation"]
        self.assertEqual(calculation.weight, "-1")
        self.assertEqual(calculation.order, "2")

        definition = by_network["definition"]
        self.assertEqual(definition.closed, "true")
        self.assertEqual(definition.context_element, "segment")
        self.assertEqual(definition.target_role, "urn:role:members")
        self.assertEqual(definition.usable, "false")

        self.assertEqual(len(labels), 1)
        self.assertEqual(
            labels[0].concept_qname,
            "{https://example.com/acme/2024}Revenue",
        )
        self.assertEqual(labels[0].language, "en")
        self.assertEqual(labels[0].text, "Revenue (product)")

    def test_schema_parses_embedded_linkbase_relationships(self):
        embedded = SCHEMA.replace(
            '<link:linkbaseRef xlink:type="simple" xlink:href="acme_pre.xml"/>',
            LINKBASE,
        )
        result = parse_taxonomy_schema(embedded, source_url=SCHEMA_URL)
        self.assertTrue(result.embedded_relationships)
        self.assertTrue(result.embedded_labels)

    def test_rejects_dtd_and_entity_declarations(self):
        source = '<!DOCTYPE x [<!ENTITY x "unsafe">]><x/>'
        with self.assertRaisesRegex(ValueError, "DTD and entity"):
            parse_taxonomy_schema(source, source_url=SCHEMA_URL)

    def test_only_same_directory_sec_https_taxonomy_urls_are_allowed(self):
        good = validate_sec_taxonomy_url("acme.xsd", SCHEMA_URL)
        self.assertEqual(
            good,
            "https://www.sec.gov/Archives/edgar/data/320193/"
            "000032019324000001/acme.xsd",
        )
        for candidate in (
            "https://example.com/acme.xsd",
            "http://www.sec.gov/Archives/edgar/data/320193/000032019324000001/acme.xsd",
            "../other/acme.xsd",
            "%2e%2e/other/acme.xsd",
            "acme.xsd?next=https://example.com",
        ):
            with self.subTest(candidate=candidate):
                with self.assertRaises(ValueError):
                    validate_sec_taxonomy_url(candidate, SCHEMA_URL)


if __name__ == "__main__":
    unittest.main()
