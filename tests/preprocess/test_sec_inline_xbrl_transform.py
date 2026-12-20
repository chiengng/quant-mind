"""Tests for namespace-aware Inline XBRL transformations."""

import unittest
from decimal import Decimal

from quantmind.preprocess.sec_inline_xbrl_transform import (
    transform_inline_xbrl_value,
)

IXT = "http://www.xbrl.org/inlineXBRL/transformation/2022-02-16"
SEC = "https://www.sec.gov/inlineXBRL/transformation/2015-08-31"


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

        year = transform_inline_xbrl_value(
            "22.3456", "ixt-sec:duryear", SEC
        )
        self.assertEqual(year.transformed_value, "P22Y4M4D")
        month = transform_inline_xbrl_value(
            "22.3456", "ixt-sec:durmonth", SEC
        )
        self.assertEqual(month.transformed_value, "P22M10D")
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
