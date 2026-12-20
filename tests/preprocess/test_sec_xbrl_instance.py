"""Tests for native XBRL 2.1 instance XML extraction."""

import io
import unittest
import zipfile

from quantmind.preprocess.sec_xbrl_instance import (
    extract_xbrl_instance_members,
    parse_xbrl_instance,
)

INSTANCE = """\
<?xml version="1.0" encoding="UTF-8"?>
<xbrli:xbrl
 xmlns:xbrli="http://www.xbrl.org/2003/instance"
 xmlns:link="http://www.xbrl.org/2003/linkbase"
 xmlns:xlink="http://www.w3.org/1999/xlink"
 xmlns:xbrldi="http://xbrl.org/2006/xbrldi"
 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
 xmlns:ex="urn:example:issuer"
 xmlns:iso4217="http://www.xbrl.org/2003/iso4217"
 xml:lang="en">
 <link:schemaRef xlink:type="simple" xlink:href="issuer.xsd"/>
 <link:linkbaseRef xlink:type="simple" xlink:href="issuer_pre.xml"/>
 <link:roleRef roleURI="urn:role:footnotes"
  xlink:type="simple" xlink:href="issuer.xsd#footnotes"/>
 <xbrli:context id="FY2024">
  <xbrli:entity>
   <xbrli:identifier scheme="https://www.sec.gov/CIK">0000320193</xbrli:identifier>
   <xbrli:segment>
    <xbrldi:explicitMember dimension="ex:ProductAxis">ex:Widgets</xbrldi:explicitMember>
    <ex:BusinessUnit code="INTL">International</ex:BusinessUnit>
   </xbrli:segment>
  </xbrli:entity>
  <xbrli:period>
   <xbrli:startDate>2024-01-01</xbrli:startDate>
   <xbrli:endDate>2024-12-31</xbrli:endDate>
  </xbrli:period>
  <xbrli:scenario>
   <xbrldi:typedMember dimension="ex:RegionAxis">
    <ex:Region>Europe</ex:Region>
   </xbrldi:typedMember>
  </xbrli:scenario>
 </xbrli:context>
 <xbrli:context id="INSTANT">
  <xbrli:entity>
   <xbrli:identifier scheme="https://www.sec.gov/CIK">0000320193</xbrli:identifier>
  </xbrli:entity>
  <xbrli:period><xbrli:instant>2024-12-31</xbrli:instant></xbrli:period>
 </xbrli:context>
 <xbrli:unit id="USD">
  <xbrli:measure>iso4217:USD</xbrli:measure>
 </xbrli:unit>
 <xbrli:unit id="USDPerShare">
  <xbrli:divide>
   <xbrli:unitNumerator><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unitNumerator>
   <xbrli:unitDenominator><xbrli:measure>xbrli:shares</xbrli:measure></xbrli:unitDenominator>
  </xbrli:divide>
 </xbrli:unit>
 <ex:Revenue id="fact-revenue" contextRef="FY2024" unitRef="USD"
  decimals="-3">123456</ex:Revenue>
 <ex:Description id="fact-description" contextRef="FY2024">
  Consolidated <ex:emphasis>annual</ex:emphasis> report.
 </ex:Description>
 <ex:ExactFraction id="fact-fraction" contextRef="FY2024" unitRef="USD">
  <xbrli:numerator>3</xbrli:numerator>
  <xbrli:denominator>4</xbrli:denominator>
 </ex:ExactFraction>
 <ex:RepeatingFraction id="fact-ratio" contextRef="FY2024" unitRef="USD">
  <xbrli:numerator>1</xbrli:numerator>
  <xbrli:denominator>3</xbrli:denominator>
 </ex:RepeatingFraction>
 <ex:NilFact id="fact-nil" contextRef="INSTANT" xsi:nil="true"/>
 <ex:Executive id="tuple-executive">
  <ex:ExecutiveName id="fact-name" contextRef="FY2024">A. Example</ex:ExecutiveName>
  <ex:Compensation id="tuple-compensation">
   <ex:Salary id="fact-salary" contextRef="FY2024" unitRef="USD">1000</ex:Salary>
  </ex:Compensation>
  <ex:Title id="fact-title" contextRef="FY2024">CEO</ex:Title>
 </ex:Executive>
 <link:footnoteLink xlink:type="extended" xlink:role="urn:role:footnotes">
  <link:loc xlink:type="locator" xlink:label="revenue" xlink:href="#fact-revenue"/>
  <link:loc xlink:type="locator" xlink:label="tuple" xlink:href="#tuple-executive"/>
  <link:footnote xlink:type="resource" xlink:label="note"
   xlink:role="urn:role:explanatory" xml:lang="en">
   Revenue reflects recognized <b>net sales</b>.
  </link:footnote>
  <link:footnote xlink:type="resource" xlink:label="note"
   xlink:role="urn:role:explanatory" xml:lang="fr">Ventes nettes.</link:footnote>
  <link:footnoteArc xlink:type="arc" xlink:from="revenue" xlink:to="note"
   xlink:arcrole="http://www.xbrl.org/2003/arcrole/fact-footnote" order="1"/>
  <link:footnoteArc xlink:type="arc" xlink:from="tuple" xlink:to="note"/>
  <link:footnoteArc xlink:type="arc" xlink:from="missing" xlink:to="none"/>
 </link:footnoteLink>
</xbrli:xbrl>
"""


class XbrlInstanceParserTests(unittest.TestCase):
    def test_qname_values_use_the_namespace_scope_of_their_element(self):
        scoped_instance = INSTANCE.replace(
            '<xbrli:context id="FY2024">',
            '<xbrli:context id="FY2024" xmlns:ex="urn:shadow:issuer">',
        ).replace(
            '<xbrli:unit id="USD">',
            '<xbrli:unit id="USD" '
            'xmlns:iso4217="urn:shadow:currency">',
        )
        result = parse_xbrl_instance(scoped_instance)

        dimension = result.contexts[0].dimensions[0]
        self.assertEqual(
            dimension.axis_expanded, "{urn:shadow:issuer}ProductAxis"
        )
        self.assertEqual(
            dimension.member_expanded, "{urn:shadow:issuer}Widgets"
        )
        unit = next(item for item in result.units if item.id == "USD")
        self.assertEqual(
            unit.measures_expanded, ("{urn:shadow:currency}USD",)
        )

    def test_extracts_contexts_dimensions_units_and_dts_references(self):
        result = parse_xbrl_instance(INSTANCE)
        self.assertEqual(len(result.contexts), 2)
        self.assertEqual(
            dict(result.namespace_bindings)["ex"],
            "urn:example:issuer",
        )
        duration = result.contexts[0]
        self.assertEqual(duration.entity_scheme, "https://www.sec.gov/CIK")
        self.assertEqual(duration.entity_identifier, "0000320193")
        self.assertEqual(duration.period_start, "2024-01-01")
        self.assertEqual(duration.period_end, "2024-12-31")
        self.assertIsNone(duration.period_instant)
        self.assertEqual(len(duration.dimensions), 2)

        explicit = duration.dimensions[0]
        self.assertEqual(explicit.kind, "explicit")
        self.assertEqual(explicit.location, "segment")
        self.assertEqual(
            explicit.axis_expanded, "{urn:example:issuer}ProductAxis"
        )
        self.assertEqual(
            explicit.member_expanded, "{urn:example:issuer}Widgets"
        )

        typed = duration.dimensions[1]
        self.assertEqual(typed.kind, "typed")
        self.assertEqual(typed.location, "scenario")
        self.assertIn("Europe", typed.member_xml or "")
        self.assertTrue(duration.additional_content)
        self.assertIn("BusinessUnit", duration.segment_xml or "")

        instant = result.contexts[1]
        self.assertEqual(instant.period_instant, "2024-12-31")
        self.assertFalse(instant.period_forever)

        self.assertEqual(len(result.units), 2)
        simple = next(unit for unit in result.units if unit.id == "USD")
        self.assertEqual(simple.measures, ("iso4217:USD",))
        self.assertEqual(
            simple.measures_expanded,
            ("{http://www.xbrl.org/2003/iso4217}USD",),
        )
        compound = next(
            unit for unit in result.units if unit.id == "USDPerShare"
        )
        self.assertEqual(compound.numerator, ("iso4217:USD",))
        self.assertEqual(compound.denominator, ("xbrli:shares",))

        self.assertEqual(
            [item.kind for item in result.dts_references],
            ["schema", "linkbase", "role"],
        )
        self.assertEqual(result.dts_references[0].href, "issuer.xsd")
        self.assertEqual(
            result.dts_references[2].role_uri, "urn:role:footnotes"
        )

    def test_extracts_item_facts_fractions_nil_values_and_ordered_tuples(self):
        result = parse_xbrl_instance(INSTANCE)
        facts = {fact.id: fact for fact in result.facts}
        revenue = facts["fact-revenue"]
        self.assertEqual(revenue.concept_qname, "{urn:example:issuer}Revenue")
        self.assertEqual(revenue.raw_value, "123456")
        self.assertEqual(str(revenue.decimal_value), "123456")
        self.assertEqual(revenue.decimals, "-3")
        self.assertEqual(revenue.context_ref, "FY2024")
        self.assertEqual(revenue.unit_ref, "USD")

        description = facts["fact-description"]
        self.assertIn("Consolidated annual report.", description.raw_value)
        self.assertIn("emphasis", description.serialized_xml)
        self.assertEqual(description.language, "en")

        exact = facts["fact-fraction"]
        self.assertEqual(exact.raw_value, "3/4")
        self.assertEqual(str(exact.decimal_value), "0.75")
        repeating = facts["fact-ratio"]
        self.assertIsNone(repeating.decimal_value)
        self.assertEqual(repeating.raw_value, "1/3")
        self.assertTrue(facts["fact-nil"].is_nil)

        self.assertEqual(len(result.tuples), 2)
        executive = next(
            item for item in result.tuples if item.id == "tuple-executive"
        )
        compensation = next(
            item for item in result.tuples if item.id == "tuple-compensation"
        )
        self.assertEqual(
            executive.child_order,
            (
                ("item", facts["fact-name"].fact_key),
                ("tuple", compensation.tuple_key),
                ("item", facts["fact-title"].fact_key),
            ),
        )
        self.assertEqual(compensation.parent_tuple_key, executive.tuple_key)
        self.assertEqual(
            facts["fact-salary"].parent_tuple_key, compensation.tuple_key
        )

    def test_extracts_fact_and_tuple_footnote_links(self):
        result = parse_xbrl_instance(INSTANCE)
        self.assertEqual(len(result.footnotes), 2)
        english, french = result.footnotes
        self.assertEqual(english.language, "en")
        self.assertIn("net sales", english.value)
        self.assertEqual(french.language, "fr")
        self.assertEqual(len(result.footnote_locators), 2)
        self.assertEqual(
            [locator.target_kind for locator in result.footnote_locators],
            ["item_fact", "tuple"],
        )
        self.assertEqual(len(result.footnote_relationships), 3)
        fact_link = result.footnote_relationships[0]
        self.assertEqual(fact_link.from_fact_ids, ("fact-revenue",))
        self.assertEqual(
            fact_link.to_footnote_resource_ids,
            (english.resource_id, french.resource_id),
        )
        tuple_link = result.footnote_relationships[1]
        self.assertEqual(tuple_link.from_tuple_ids, ("tuple-executive",))
        unresolved = result.footnote_relationships[2]
        self.assertEqual(unresolved.unresolved_from_refs, ("missing",))
        self.assertEqual(unresolved.unresolved_to_refs, ("none",))
        self.assertTrue(
            any("unresolved endpoint" in item for item in result.warnings)
        )

    def test_preserves_extreme_numeric_lexical_values_without_conversion(self):
        source = """\
<xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance"
 xmlns:ex="urn:example">
 <xbrli:context id="c">
  <xbrli:entity><xbrli:identifier scheme="urn:entity">1</xbrli:identifier></xbrli:entity>
  <xbrli:period><xbrli:instant>2024-12-31</xbrli:instant></xbrli:period>
 </xbrli:context>
 <xbrli:unit id="u"><xbrli:measure>ex:units</xbrli:measure></xbrli:unit>
 <ex:Extreme id="extreme" contextRef="c" unitRef="u">1e999999</ex:Extreme>
</xbrli:xbrl>
"""
        result = parse_xbrl_instance(source)
        self.assertEqual(result.facts[0].raw_value, "1e999999")
        self.assertIsNone(result.facts[0].decimal_value)

    def test_retains_unresolved_context_and_unit_references_as_warnings(self):
        source = """\
<xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance"
 xmlns:ex="urn:example">
 <ex:Revenue id="rev" contextRef="missing-context" unitRef="missing-unit">10</ex:Revenue>
</xbrli:xbrl>
"""
        result = parse_xbrl_instance(source)
        self.assertTrue(
            any("unresolved context" in item for item in result.warnings)
        )
        self.assertTrue(
            any("unresolved unit" in item for item in result.warnings)
        )
        self.assertTrue(any("schemaRef" in item for item in result.warnings))

    def test_rejects_non_instance_and_dtd_documents(self):
        with self.assertRaisesRegex(ValueError, "not an XBRL instance"):
            parse_xbrl_instance("<root/>")
        dangerous = """\
<!DOCTYPE xbrl [<!ENTITY x SYSTEM "file:///etc/passwd">]>
<xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance">&x;</xbrli:xbrl>
"""
        with self.assertRaisesRegex(ValueError, "DTD"):
            parse_xbrl_instance(dangerous)


class XbrlInstanceZipTests(unittest.TestCase):
    def test_extracts_only_safe_xml_members_from_xbrl_zip(self):
        archive_bytes = io.BytesIO()
        with zipfile.ZipFile(
            archive_bytes, "w", zipfile.ZIP_DEFLATED
        ) as archive:
            archive.writestr("reports/instance.xbrl", INSTANCE)
            archive.writestr("taxonomy/issuer.xsd", "<schema/>")
            archive.writestr("../escape.xml", "<xbrl/>")
            archive.writestr("image/logo.png", b"\x89PNG")
        members, warnings = extract_xbrl_instance_members(
            archive_bytes.getvalue()
        )
        self.assertEqual(
            [name for name, _ in members], ["reports/instance.xbrl"]
        )
        self.assertTrue(any("unsafe" in item for item in warnings))
        result = parse_xbrl_instance(members[0][1])
        self.assertEqual(len(result.facts), 8)

    def test_enforces_zip_member_count_and_uncompressed_byte_budgets(self):
        archive_bytes = io.BytesIO()
        with zipfile.ZipFile(
            archive_bytes, "w", zipfile.ZIP_DEFLATED
        ) as archive:
            archive.writestr("one.xml", INSTANCE)
            archive.writestr("two.xbrl", INSTANCE)
        raw = archive_bytes.getvalue()
        with self.assertRaisesRegex(ValueError, "entry-count"):
            extract_xbrl_instance_members(raw, max_entries=1)
        with self.assertRaisesRegex(ValueError, "uncompressed-byte"):
            extract_xbrl_instance_members(raw, max_uncompressed_bytes=100)


if __name__ == "__main__":
    unittest.main()
