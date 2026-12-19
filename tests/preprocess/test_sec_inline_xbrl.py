"""Offline tests for source-faithful Inline XBRL parsing."""

from decimal import Decimal
import unittest

from quantmind.preprocess.sec_inline_xbrl import parse_inline_xbrl


IXBRL_FIXTURE = """
<html
 xmlns:ix="http://www.xbrl.org/2013/inlineXBRL"
 xmlns:xbrli="http://www.xbrl.org/2003/instance"
 xmlns:xbrldi="http://xbrl.org/2006/xbrldi"
 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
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
  <ix:nonFraction id="fact-custom-format" name="example:Unparsed" contextRef="C-INSTANT" unitRef="U-USD" format="ixt:fixedFalse">false</ix:nonFraction>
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
        self.assertEqual(len(duration.dimensions), 2)
        self.assertEqual(duration.dimensions[0].kind, "explicit")
        self.assertEqual(
            duration.dimensions[0].axis, "us-gaap:StatementBusinessSegmentsAxis"
        )
        self.assertEqual(
            duration.dimensions[0].member, "us-gaap:DomesticMember"
        )
        self.assertEqual(duration.dimensions[0].location, "segment")
        self.assertEqual(duration.dimensions[1].kind, "typed")
        self.assertEqual(duration.dimensions[1].member, "Widgets")

    def test_extracts_simple_and_compound_units(self):
        result = parse_inline_xbrl(IXBRL_FIXTURE)
        units = {unit.id: unit for unit in result.units}

        self.assertEqual(units["U-USD"].measures, ("iso4217:USD",))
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
        self.assertEqual(fact.format, "ixt:fixedFalse")
        self.assertEqual(fact.raw_value, "false")
        self.assertIsNone(fact.decimal_value)
        self.assertTrue(
            any("transformations" in warning for warning in result.warnings)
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
