"""Tests for namespace-aware Inline XBRL transformations."""

import unittest
from decimal import Decimal

from quantmind.preprocess.sec_inline_xbrl_transform import (
    transform_inline_xbrl_value,
)

IXT = "http://www.xbrl.org/inlineXBRL/transformation/2022-02-16"
SEC = "https://www.sec.gov/inlineXBRL/transformation/2015-08-31"


class InlineXbrlParserTransformIntegrationTests(unittest.TestCase):
    def test_parser_resolves_format_qnames_and_records_transform_status(self):
        from quantmind.preprocess.sec_inline_xbrl import parse_inline_xbrl

        source = """\
<html
 xmlns:ix="http://www.xbrl.org/2013/inlineXBRL"
 xmlns:ixt="http://www.xbrl.org/inlineXBRL/transformation/2022-02-16"
 xmlns:ixt-sec="https://www.sec.gov/inlineXBRL/transformation/2015-08-31">
 <ix:nonFraction id="fact-revenue" name="ex:Revenue"
  contextRef="FY" unitRef="USD" format="ixt:num-dot-decimal"
  scale="3">1,234.56</ix:nonFraction>
 <ix:nonNumeric id="fact-quarter" name="ex:QuarterEnd"
  contextRef="FY" format="ixt-sec:datequarterend">
  Fourth Quarter 2024
 </ix:nonNumeric>
 <ix:nonNumeric id="fact-unknown" name="ex:Unsupported"
  contextRef="FY" format="other:num-dot-decimal">
  1,000
 </ix:nonNumeric>
</html>
"""
        result = parse_inline_xbrl(source)
        facts = {fact.id: fact for fact in result.facts}

        revenue = facts["fact-revenue"]
        self.assertEqual(
            revenue.format_namespace,
            "http://www.xbrl.org/inlineXBRL/transformation/2022-02-16",
        )
        self.assertEqual(revenue.transformation_status, "transformed")
        self.assertEqual(revenue.transformed_value, "1234560")
        self.assertEqual(revenue.decimal_value, Decimal("1234560"))

        quarter = facts["fact-quarter"]
        self.assertEqual(
            quarter.format_namespace,
            "https://www.sec.gov/inlineXBRL/transformation/2015-08-31",
        )
        self.assertEqual(quarter.transformed_value, "2024-12-31")
        self.assertEqual(quarter.transformation_status, "transformed")

        unsupported = facts["fact-unknown"]
        self.assertEqual(
            unsupported.transformation_status, "unsupported_namespace"
        )
        self.assertIsNone(unsupported.transformed_value)
        self.assertEqual(unsupported.raw_value.strip(), "1,000")
        self.assertTrue(result.warnings)


class InlineXbrlTransformTests(unittest.TestCase):
    def test_numeric_formats_apply_sign_and_scale_exactly(self):
        dot = transform_inline_xbrl_value(
            "1,234.56", "ixt:num-dot-decimal", IXT, scale=3, sign="-"
        )
        self.assertEqual(dot.status, "transformed")
        self.assertEqual(dot.decimal_value, Decimal("-1234560"))
        self.assertEqual(dot.transformed_value, "-1234560")

        comma = transform_inline_xbrl_value(
            "1.234,56", "ixt:num-comma-decimal", IXT
        )
        self.assertEqual(comma.decimal_value, Decimal("1234.56"))

        currency = transform_inline_xbrl_value(
            "$ 1,234.50 USD", "ixt:num-unit-decimal", IXT
        )
        self.assertEqual(currency.decimal_value, Decimal("1234.50"))

        negative = transform_inline_xbrl_value(
            "-1,234.56", "ixt:num-dot-decimal", IXT
        )
        self.assertEqual(negative.decimal_value, Decimal("-1234.56"))

    def test_fixed_boolean_and_word_transforms(self):
        fixed = transform_inline_xbrl_value("N/A", "ixt:fixed-zero", IXT)
        self.assertEqual(fixed.transformed_value, "0")
        self.assertEqual(fixed.decimal_value, Decimal(0))

        checked = transform_inline_xbrl_value(
            "☒", "ixt-sec:boolballotbox", SEC
        )
        self.assertEqual(checked.transformed_value, "true")
        unchecked = transform_inline_xbrl_value(
            "☐", "ixt-sec:yesnoballotbox", SEC
        )
        self.assertEqual(unchecked.transformed_value, "No")

        words = transform_inline_xbrl_value(
            "nineteen hundred forty-four", "ixt-sec:numwordsen", SEC
        )
        self.assertEqual(words.transformed_value, "1944")
        self.assertEqual(words.decimal_value, Decimal(1944))

    def test_dates_and_duration_transforms(self):
        quarter = transform_inline_xbrl_value(
            "Fourth Quarter 2024", "ixt-sec:datequarterend", SEC
        )
        self.assertEqual(quarter.transformed_value, "2024-12-31")

        day_first = transform_inline_xbrl_value(
            "31/12/2024", "ixt:date-day-month-year", IXT
        )
        self.assertEqual(day_first.transformed_value, "2024-12-31")
        named_date = transform_inline_xbrl_value(
            "31 December 2024", "ixt:date-day-monthname-year-en", IXT
        )
        self.assertEqual(named_date.transformed_value, "2024-12-31")
        month_year = transform_inline_xbrl_value(
            "December 2024", "ixt:date-monthname-year-en", IXT
        )
        self.assertEqual(month_year.transformed_value, "2024-12")

        year = transform_inline_xbrl_value(
            "22.3456", "ixt-sec:duryear", SEC
        )
        self.assertEqual(year.transformed_value, "P22Y4M4D")
        month = transform_inline_xbrl_value(
            "22.3456", "ixt-sec:durmonth", SEC
        )
        self.assertEqual(month.transformed_value, "P22M10D")
        days = transform_inline_xbrl_value(
            "2.4", "ixt-sec:durday", SEC
        )
        self.assertEqual(days.transformed_value, "P3D")
        hour = transform_inline_xbrl_value(
            "1.5", "ixt-sec:durhour", SEC
        )
        self.assertEqual(hour.transformed_value, "PT1.5H")

        duration_words = transform_inline_xbrl_value(
            "four years and eleven months", "ixt-sec:durwordsen", SEC
        )
        self.assertEqual(duration_words.transformed_value, "P4Y11M")

    def test_sec_lookup_transforms(self):
        state = transform_inline_xbrl_value(
            "Ontario", "ixt-sec:stateprovnameen", SEC
        )
        self.assertEqual(state.transformed_value, "ON")
        country = transform_inline_xbrl_value(
            "Cayman Islands", "ixt-sec:countrynameen", SEC
        )
        self.assertEqual(country.transformed_value, "KY")
        edgar_country = transform_inline_xbrl_value(
            "Cayman Islands", "ixt-sec:edgarprovcountryen", SEC
        )
        self.assertEqual(edgar_country.transformed_value, "E9")
        province = transform_inline_xbrl_value(
            "Ontario", "ixt-sec:edgarprovcountryen", SEC
        )
        self.assertEqual(province.transformed_value, "A6")
        exchange = transform_inline_xbrl_value(
            "The New York Stock Exchange", "ixt-sec:exchnameen", SEC
        )
        self.assertEqual(exchange.transformed_value, "NYSE")
        filer = transform_inline_xbrl_value(
            "Large accelerated filer",
            "ixt-sec:entityfilercategoryen",
            SEC,
        )
        self.assertEqual(filer.transformed_value, "LAF")

    def test_boolean_transforms_reject_mismatched_values(self):
        true_value = transform_inline_xbrl_value(
            "true", "ixt:boolean-true", IXT
        )
        self.assertEqual(true_value.transformed_value, "true")
        invalid = transform_inline_xbrl_value(
            "false", "ixt:boolean-true", IXT
        )
        self.assertEqual(invalid.status, "invalid_input")

    def test_unknown_formats_and_namespaces_are_never_guessed(self):
        unsupported_namespace = transform_inline_xbrl_value(
            "1,000", "custom:num-dot-decimal", "https://example.test/ixt"
        )
        self.assertEqual(unsupported_namespace.status, "unsupported_namespace")
        unknown_format = transform_inline_xbrl_value(
            "1,000", "ixt:made-up", IXT
        )
        self.assertEqual(unknown_format.status, "unknown_format")
        invalid = transform_inline_xbrl_value(
            "12,34.56", "ixt:num-dot-decimal", IXT
        )
        self.assertEqual(invalid.status, "invalid_input")
        unresolved = transform_inline_xbrl_value(
            "123", "ixt:num-dot-decimal", None
        )
        self.assertEqual(unresolved.status, "unresolved_namespace")

    def test_unformatted_values_remain_source_faithful(self):
        result = transform_inline_xbrl_value("001.2300", None, None)
        self.assertEqual(result.status, "unformatted")
        self.assertIsNone(result.transformed_value)
        self.assertEqual(result.decimal_value, Decimal("1.2300"))


if __name__ == "__main__":
    unittest.main()
