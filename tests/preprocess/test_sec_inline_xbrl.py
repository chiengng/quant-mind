"""Offline tests for source-faithful Inline XBRL parsing."""

import unittest
from decimal import Decimal

from quantmind.preprocess.sec_inline_xbrl import parse_inline_xbrl

IXBRL_FIXTURE = """
<html
 xmlns:ix="http://www.xbrl.org/2013/inlineXBRL"
 xmlns:xbrli="http://www.xbrl.org/2003/instance"
 xmlns:xbrldi="http://xbrl.org/2006/xbrldi"
 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
 xmlns:us-gaap="http://fasb.org/us-gaap/2024"
 xmlns:example="urn:example"
 xmlns:iso4217="http://www.xbrl.org/2003/iso4217"
 xmlns:dei="http://xbrl.sec.gov/dei/2024"
 xmlns:ixt="http://www.xbrl.org/inlineXBRL/transformation/2020-02-12"
 xmlns:ixu="urn:unsupported-transformation">
 <ix:header>
  <ix:resources>
   <xbrli:context id="C-DURATION">
    <xbrli:entity>
     <xbrli:identifier scheme="https://www.sec.gov/CIK">0000123456</xbrli:identifier>
     <xbrli:segment>
      <xbrldi:explicitMember dimension="us-gaap:StatementBusinessSegmentsAxis">us-gaap:DomesticMember</xbrldi:explicitMember>
      <xbrldi:typedMember dimension="example:ProductAxis"><example:Product>Widgets</example:Product></xbrldi:typedMember>
     </xbrli:segment>
    </xbrli:entity>
    <xbrli:period>
     <xbrli:startDate>2024-01-01</xbrli:startDate>
     <xbrli:endDate>2024-12-31</xbrli:endDate>
    </xbrli:period>
   </xbrli:context>
   <xbrli:context id="C-INSTANT">
    <xbrli:entity><xbrli:identifier scheme="https://www.sec.gov/CIK">0000123456</xbrli:identifier></xbrli:entity>
    <xbrli:period><xbrli:instant>2024-12-31</xbrli:instant></xbrli:period>
   </xbrli:context>
   <xbrli:context id="C-FOREVER">
    <xbrli:entity>
     <xbrli:identifier scheme="https://www.sec.gov/CIK">0000123456</xbrli:identifier>
    </xbrli:entity>
    <xbrli:period><xbrli:forever/></xbrli:period>
   </xbrli:context>
   <xbrli:unit id="U-USD"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>
   <xbrli:unit id="U-PER-SHARE">
    <xbrli:divide>
     <xbrli:unitNumerator><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unitNumerator>
     <xbrli:unitDenominator><xbrli:measure>xbrli:shares</xbrli:measure></xbrli:unitDenominator>
    </xbrli:divide>
   </xbrli:unit>
  </ix:resources>
 </ix:header>
 <body>
  <p>Revenue: <ix:nonFraction id="fact-revenue" name="us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax" contextRef="C-DURATION" unitRef="U-USD" decimals="-6" scale="6" format="ixt:numdotdecimal">1,234.50</ix:nonFraction></p>
  <p>Registrant: <ix:nonNumeric id="fact-name" name="dei:EntityRegistrantName" contextRef="C-INSTANT" continuedAt="continuation-1">Acme <ix:exclude>printed-only note</ix:exclude></ix:nonNumeric></p>
  <ix:continuation id="continuation-1">Company</ix:continuation>
  <p>Ratio: <ix:fraction id="fact-ratio" name="example:RevenuePerShare" contextRef="C-INSTANT" unitRef="U-PER-SHARE"><ix:numerator>3</ix:numerator><ix:denominator>4</ix:denominator></ix:fraction></p>
  <ix:hidden>
   <ix:nonFraction id="fact-hidden" name="us-gaap:HiddenFact" contextRef="C-INSTANT" unitRef="U-USD">42</ix:nonFraction>
  </ix:hidden>
  <ix:nonFraction id="fact-nil" name="us-gaap:NilFact" contextRef="C-INSTANT" unitRef="U-USD" xsi:nil="true"></ix:nonFraction>
  <ix:nonFraction id="fact-custom-format" name="example:Unparsed" contextRef="C-INSTANT" unitRef="U-USD" format="ixu:fixedFalse">false</ix:nonFraction>
 </body>
</html>
"""


class InlineXbrlParsingTests(unittest.TestCase):
    def test_extracts_context_periods_and_explicit_typed_dimensions(self):
        result = parse_inline_xbrl(IXBRL_FIXTURE)
        contexts = {context.id: context for context in result.contexts}
        duration = contexts["C-DURATION"]
        instant = contexts["C-INSTANT"]

        self.assertEqual(duration.entity_identifier, "0000123456")
        self.assertEqual(duration.period_start, "2024-01-01")
        self.assertEqual(duration.period_end, "2024-12-31")
        self.assertIsNone(duration.period_instant)
        self.assertEqual(instant.period_instant, "2024-12-31")
        self.assertTrue(contexts["C-FOREVER"].period_forever)
        self.assertEqual(len(duration.dimensions), 2)
        self.assertEqual(duration.dimensions[0].kind, "explicit")
        self.assertEqual(
            duration.dimensions[0].axis, "us-gaap:StatementBusinessSegmentsAxis"
        )
        self.assertEqual(
            duration.dimensions[0].member, "us-gaap:DomesticMember"
        )
        self.assertEqual(duration.dimensions[0].location, "segment")
        self.assertEqual(
            duration.dimensions[0].axis_expanded,
            "{http://fasb.org/us-gaap/2024}StatementBusinessSegmentsAxis",
        )
        self.assertEqual(
            duration.dimensions[0].member_expanded,
            "{http://fasb.org/us-gaap/2024}DomesticMember",
        )
        self.assertEqual(duration.dimensions[1].kind, "typed")
        self.assertEqual(duration.dimensions[1].member, "Widgets")

    def test_extracts_simple_and_compound_units(self):
        result = parse_inline_xbrl(IXBRL_FIXTURE)
        units = {unit.id: unit for unit in result.units}

        self.assertEqual(units["U-USD"].measures, ("iso4217:USD",))
        self.assertEqual(
            units["U-USD"].measures_expanded,
            ("{http://www.xbrl.org/2003/iso4217}USD",),
        )
        self.assertEqual(units["U-PER-SHARE"].numerator, ("iso4217:USD",))
        self.assertEqual(units["U-PER-SHARE"].denominator, ("xbrli:shares",))

    def test_extracts_facts_continuations_hidden_nil_and_decimal_scale(self):
        result = parse_inline_xbrl(IXBRL_FIXTURE)
        facts = {fact.id: fact for fact in result.facts}

        revenue = facts["fact-revenue"]
        self.assertEqual(
            revenue.name,
            "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
        )
        self.assertEqual(
            revenue.concept_qname,
            "{http://fasb.org/us-gaap/2024}RevenueFromContractWithCustomerExcludingAssessedTax",
        )
        self.assertEqual(revenue.raw_value, "1,234.50")
        self.assertEqual(revenue.decimal_value, Decimal("1234500000.00"))
        self.assertEqual(revenue.decimals, "-6")
        self.assertEqual(revenue.scale, 6)
        self.assertEqual(revenue.context_ref, "C-DURATION")
        self.assertEqual(revenue.unit_ref, "U-USD")

        registrant = facts["fact-name"]
        self.assertEqual(registrant.raw_value, "Acme Company")
        self.assertEqual(registrant.fact_type, "nonnumeric")
        self.assertEqual(registrant.continued_at, "continuation-1")

        self.assertTrue(facts["fact-hidden"].hidden)
        self.assertTrue(facts["fact-nil"].is_nil)
        self.assertIsNone(facts["fact-nil"].decimal_value)

    def test_fraction_is_preserved_and_parsed_without_rounding_guess(self):
        result = parse_inline_xbrl(IXBRL_FIXTURE)
        ratio = next(fact for fact in result.facts if fact.id == "fact-ratio")
        self.assertEqual(ratio.raw_value, "3/4")
        self.assertEqual(ratio.decimal_value, Decimal("0.75"))
        self.assertEqual(ratio.unit_ref, "U-PER-SHARE")

    def test_unsupported_transform_is_retained_without_decimal_coercion(self):
        result = parse_inline_xbrl(IXBRL_FIXTURE)
        fact = next(
            item for item in result.facts if item.id == "fact-custom-format"
        )
        self.assertEqual(fact.format, "ixu:fixedFalse")
        self.assertEqual(fact.raw_value, "false")
        self.assertIsNone(fact.decimal_value)
        self.assertTrue(
            any("transformations" in warning for warning in result.warnings)
        )

    def test_extracts_legacy_xbrl_footnote_links_and_fact_targets(self):
        source = """
        <html xmlns:ix="http://www.xbrl.org/2013/inlineXBRL"
          xmlns:link="http://www.xbrl.org/2003/linkbase"
          xmlns:xlink="http://www.w3.org/1999/xlink">
          <ix:nonFraction id="fact-a" name="ex:Revenue"
            contextRef="ctx" unitRef="usd">123</ix:nonFraction>
          <ix:nonFraction id="fact-b" name="ex:Assets"
            contextRef="ctx" unitRef="usd">456</ix:nonFraction>
          <ix:tuple id="tuple-record" name="ex:Executive" tupleID="tuple-1"/>
          <link:footnoteLink xlink:type="extended"
            xlink:role="urn:role:footnotes" xlink:title="Explanatory notes">
            <link:loc xlink:type="locator" xlink:label="facts"
              xlink:href="#fact-a"/>
            <link:loc xlink:type="locator" xlink:label="facts"
              xlink:href="#fact-b"/>
            <link:loc xlink:type="locator" xlink:label="tuple"
              xlink:href="#tuple-record"/>
            <link:footnote xlink:type="resource" xlink:label="note"
              xlink:role="urn:role:footnote" xml:lang="en">
              Revenue includes <b>deferred</b> amounts.
            </link:footnote>
            <link:footnote xlink:type="resource" xlink:label="note"
              xlink:role="urn:role:footnote" xml:lang="fr">
              Les revenus incluent des montants différés.
            </link:footnote>
            <link:footnoteArc xlink:type="arc" xlink:from="facts"
              xlink:to="note"
              xlink:arcrole="http://www.xbrl.org/2003/arcrole/fact-footnote"
              order="1"/>
            <link:footnoteArc xlink:type="arc" xlink:from="missing"
              xlink:to="missing-note"/>
            <link:footnoteArc xlink:type="arc" xlink:from="tuple"
              xlink:to="note"/>
          </link:footnoteLink>
        </html>
        """
        result = parse_inline_xbrl(source)

        self.assertEqual(len(result.legacy_footnotes), 2)
        self.assertEqual(len(result.legacy_footnote_locators), 3)
        (
            first_locator,
            second_locator,
            tuple_locator,
        ) = result.legacy_footnote_locators
        self.assertEqual(first_locator.href, "#fact-a")
        self.assertEqual(first_locator.target_id, "fact-a")
        self.assertEqual(first_locator.target_kind, "item_fact")
        self.assertEqual(second_locator.target_id, "fact-b")
        self.assertEqual(second_locator.target_kind, "item_fact")
        self.assertEqual(tuple_locator.target_id, "tuple-record")
        self.assertEqual(tuple_locator.target_kind, "tuple")
        self.assertEqual(first_locator.link_role, "urn:role:footnotes")
        self.assertEqual(first_locator.label, "facts")
        english, french = result.legacy_footnotes
        self.assertEqual(english.label, "note")
        self.assertEqual(english.value, "Revenue includes deferred amounts.")
        self.assertEqual(english.language, "en")
        self.assertEqual(french.language, "fr")
        self.assertEqual(english.link_role, "urn:role:footnotes")
        self.assertEqual(
            dict(english.attributes)["xlink:role"], "urn:role:footnote"
        )

        self.assertEqual(len(result.legacy_footnote_relationships), 3)
        relationship = result.legacy_footnote_relationships[0]
        self.assertEqual(relationship.from_fact_ids, ("fact-a", "fact-b"))
        self.assertEqual(
            relationship.to_footnote_resource_ids,
            (english.resource_id, french.resource_id),
        )
        self.assertEqual(
            relationship.arcrole,
            "http://www.xbrl.org/2003/arcrole/fact-footnote",
        )
        self.assertEqual(relationship.link_role, "urn:role:footnotes")
        unresolved = result.legacy_footnote_relationships[1]
        self.assertEqual(unresolved.unresolved_from_refs, ("missing",))
        self.assertEqual(unresolved.unresolved_to_refs, ("missing-note",))
        tuple_relationship = result.legacy_footnote_relationships[2]
        self.assertEqual(tuple_relationship.from_tuple_ids, ("tuple-record",))
        self.assertFalse(tuple_relationship.unresolved_from_refs)
        self.assertTrue(
            any(
                "legacy footnoteArc" in warning
                for warning in result.warnings
            )
        )

    def test_extracts_footnotes_relationships_and_tuple_memberships(self):
        source = """
        <html xmlns:ix="http://www.xbrl.org/2013/inlineXBRL">
          <ix:header>
            <ix:resources>
              <ix:footnote id="note-1"
                footnoteRole="https://example.test/role/explanation"
                xml:lang="en" continuedAt="note-cont">
                Additional detail <ix:exclude>printed-only text</ix:exclude>
              </ix:footnote>
              <ix:footnote id="note-2" xml:lang="fr">Autre détail</ix:footnote>
              <ix:continuation id="note-cont">continued text</ix:continuation>
              <ix:relationship fromRefs="fact-a" toRefs="note-1" />
              <ix:relationship
                fromRefs="fact-a fact-b"
                toRefs="fact-b"
                arcrole="https://example.test/arcrole/fact-explanatoryFact"
                linkRole="https://example.test/role/link"
                order="2.0"
              />
              <ix:relationship fromRefs="missing-fact" toRefs="missing-note" />
            </ix:resources>
          </ix:header>
          <ix:nonFraction
            id="fact-a"
            name="ex:Revenue"
            footnoteRefs="note-2"
            target="report-main"
          >123</ix:nonFraction>
          <ix:nonNumeric id="fact-b" name="ex:Description">Disclosure</ix:nonNumeric>
          <ix:tuple
            id="tuple-1"
            name="ex:Executive"
            tupleID="executive-group"
          />
          <ix:nonNumeric
            id="tuple-fact"
            name="ex:ExecutiveName"
            tupleRef="executive-group"
            order="1"
          >A. Example</ix:nonNumeric>
        </html>
        """
        result = parse_inline_xbrl(source)

        self.assertEqual(len(result.footnotes), 2)
        english = result.footnotes[0]
        self.assertIn("Additional detail", english.value)
        self.assertIn("continued text", english.value)
        self.assertNotIn("printed-only text", english.value)
        self.assertEqual(
            english.role, "https://example.test/role/explanation"
        )
        self.assertEqual(english.language, "en")
        self.assertEqual(result.footnotes[1].language, "fr")

        facts = {fact.id: fact for fact in result.facts}
        self.assertEqual(facts["fact-a"].target, "report-main")
        self.assertEqual(facts["fact-a"].footnote_refs, ("note-2",))
        self.assertEqual(facts["tuple-fact"].tuple_order, "1")

        self.assertEqual(len(result.relationships), 3)
        footnote_link = result.relationships[0]
        self.assertEqual(footnote_link.from_fact_ids, ("fact-a",))
        self.assertEqual(footnote_link.to_footnote_ids, ("note-1",))
        fact_link = result.relationships[1]
        self.assertEqual(
            fact_link.arcrole,
            "https://example.test/arcrole/fact-explanatoryFact",
        )
        self.assertEqual(fact_link.from_fact_ids, ("fact-a", "fact-b"))
        self.assertEqual(fact_link.to_fact_ids, ("fact-b",))
        unresolved = result.relationships[2]
        self.assertEqual(unresolved.unresolved_from_refs, ("missing-fact",))
        self.assertEqual(unresolved.unresolved_to_refs, ("missing-note",))

        self.assertEqual(len(result.tuples), 1)
        self.assertEqual(result.tuples[0].tuple_id, "executive-group")
        self.assertEqual(result.tuples[0].member_fact_ids, ("tuple-fact",))
        self.assertTrue(
            any("unresolved endpoint" in warning for warning in result.warnings)
        )
        self.assertFalse(
            any("legacy footnoteRefs" in warning for warning in result.warnings)
        )

    def test_reports_missing_and_cyclic_continuation_chains(self):
        source = """
        <html xmlns:ix="http://www.xbrl.org/2013/inlineXBRL">
          <ix:nonNumeric id="missing" name="ex:Text" continuedAt="not-found">
            value
          </ix:nonNumeric>
          <ix:nonNumeric id="cycle" name="ex:Cycle" continuedAt="loop-a">
            loop
          </ix:nonNumeric>
          <ix:continuation id="loop-a" continuedAt="loop-b">A</ix:continuation>
          <ix:continuation id="loop-b" continuedAt="loop-a">B</ix:continuation>
        </html>
        """
        result = parse_inline_xbrl(source)
        self.assertTrue(
            any("could not be resolved" in item for item in result.warnings)
        )
        self.assertTrue(
            any("contain cycles" in item for item in result.warnings)
        )

    def test_missing_resources_and_empty_documents_return_warnings(self):
        empty = parse_inline_xbrl("<html><body>No XBRL here</body></html>")
        self.assertEqual(empty.facts, ())
        self.assertTrue(
            any("No Inline XBRL facts" in warning for warning in empty.warnings)
        )
        blank = parse_inline_xbrl("")
        self.assertTrue(blank.warnings)


if __name__ == "__main__":
    unittest.main()
