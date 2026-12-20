"""Tests for XBRL Taxonomy Package catalog and metadata extraction."""

import io
import unittest
import zipfile

from quantmind.preprocess.sec_taxonomy_package import (
    get_taxonomy_package_document,
    parse_taxonomy_package,
    resolve_taxonomy_package_uri,
)

CATALOG = """\
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog" prefer="public">
 <rewriteURI uriStartString="http://fasb.org/us-gaap/2026"
  rewritePrefix="taxonomy/us-gaap/"/>
 <rewriteSystem systemIdStartString="https://fasb.org/us-gaap/2026"
  rewritePrefix="taxonomy/us-gaap/"/>
 <uri name="https://example.test/entry.xsd" uri="taxonomy/entry.xsd"/>
 <system systemId="https://example.test/entry.xsd"
  uri="taxonomy/entry.xsd"/>
</catalog>
"""

METADATA = """\
<tp:taxonomyPackage xmlns:tp="http://xbrl.org/2016/taxonomy-package"
 xmlns:xml="http://www.w3.org/XML/1998/namespace" xml:lang="en">
 <tp:identifier>https://example.test/package/2026</tp:identifier>
 <tp:name>Example Taxonomy Package</tp:name>
 <tp:description>Annual reporting taxonomy</tp:description>
 <tp:version>2026</tp:version>
 <tp:publisher>Example Standards Body</tp:publisher>
 <tp:publisherURL>https://example.test</tp:publisherURL>
 <tp:publisherCountry>US</tp:publisherCountry>
 <tp:publicationDate>2026-01-15</tp:publicationDate>
 <tp:entryPoints>
  <tp:entryPoint>
   <tp:name>US GAAP entry point</tp:name>
   <tp:description>US GAAP taxonomy entry</tp:description>
   <tp:entryPointDocument href="taxonomy/us-gaap/us-gaap-2026.xsd"/>
   <tp:entryPointDocument href="taxonomy/us-gaap/us-gaap-2026-cal.xsd"/>
  </tp:entryPoint>
 </tp:entryPoints>
</tp:taxonomyPackage>
"""


def build_package(*, unsafe_member: bool = False) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("META-INF/catalog.xml", CATALOG)
        archive.writestr("META-INF/taxonomyPackage.xml", METADATA)
        archive.writestr(
            "taxonomy/us-gaap/us-gaap-2026.xsd",
            '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"/>',
        )
        archive.writestr(
            "taxonomy/us-gaap/us-gaap-2026-cal.xsd",
            '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"/>',
        )
        archive.writestr("taxonomy/entry.xsd", "<schema/>")
        archive.writestr("notes/readme.txt", "Package readme")
        if unsafe_member:
            archive.writestr("../outside.xml", "<schema/>")
    return output.getvalue()


class TaxonomyPackageTests(unittest.TestCase):
    def test_extracts_metadata_entry_points_and_catalog_remappings(self):
        package = parse_taxonomy_package(build_package())
        self.assertEqual(package.identifier, "https://example.test/package/2026")
        self.assertEqual(package.name, "Example Taxonomy Package")
        self.assertEqual(package.version, "2026")
        self.assertEqual(package.publisher, "Example Standards Body")
        self.assertEqual(package.publisher_url, "https://example.test")
        self.assertEqual(package.publisher_country, "US")
        self.assertEqual(package.publication_date, "2026-01-15")
        self.assertEqual(len(package.entry_points), 1)
        self.assertEqual(
            package.entry_points[0].documents,
            (
                "taxonomy/us-gaap/us-gaap-2026.xsd",
                "taxonomy/us-gaap/us-gaap-2026-cal.xsd",
            ),
        )

        uri_path = resolve_taxonomy_package_uri(
            "http://fasb.org/us-gaap/2026/us-gaap-2026.xsd",
            package,
        )
        self.assertEqual(
            uri_path,
            "taxonomy/us-gaap/us-gaap-2026.xsd",
        )
        system_path = resolve_taxonomy_package_uri(
            "https://fasb.org/us-gaap/2026/us-gaap-2026-cal.xsd",
            package,
            kind="system",
        )
        self.assertEqual(
            system_path,
            "taxonomy/us-gaap/us-gaap-2026-cal.xsd",
        )
        exact_path = resolve_taxonomy_package_uri(
            "https://example.test/entry.xsd",
            package,
        )
        self.assertEqual(exact_path, "taxonomy/entry.xsd")
        document = get_taxonomy_package_document(package, uri_path or "")
        self.assertIsNotNone(document)
        self.assertEqual(len(document.sha256), 64)
        self.assertEqual(document.content, b'<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"/>')

    def test_prefers_the_longest_matching_rewrite_prefix(self):
        archive = io.BytesIO()
        catalog = """\
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">
 <rewriteURI uriStartString="http://example.test/"
  rewritePrefix="base/"/>
 <rewriteURI uriStartString="http://example.test/2026/"
  rewritePrefix="versioned/"/>
</catalog>
"""
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as output:
            output.writestr("META-INF/catalog.xml", catalog)
            output.writestr("META-INF/taxonomyPackage.xml", METADATA)
            output.writestr("base/revenue.xsd", "<schema/>")
            output.writestr("versioned/revenue.xsd", "<schema/>")
        package = parse_taxonomy_package(archive.getvalue())
        self.assertEqual(
            resolve_taxonomy_package_uri(
                "http://example.test/2026/revenue.xsd",
                package,
            ),
            "versioned/revenue.xsd",
        )

    def test_rejects_missing_catalog_and_dtd_payloads(self):
        missing = io.BytesIO()
        with zipfile.ZipFile(missing, "w") as archive:
            archive.writestr("META-INF/taxonomyPackage.xml", METADATA)
        with self.assertRaisesRegex(ValueError, "missing META-INF/catalog.xml"):
            parse_taxonomy_package(missing.getvalue())

        dtd_archive = io.BytesIO()
        dtd_catalog = """\
<!DOCTYPE catalog [<!ENTITY x SYSTEM "file:///etc/passwd">]>
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">&x;</catalog>
"""
        with zipfile.ZipFile(dtd_archive, "w") as archive:
            archive.writestr("META-INF/catalog.xml", dtd_catalog)
        with self.assertRaisesRegex(ValueError, "DTD or entity"):
            parse_taxonomy_package(dtd_archive.getvalue())

    def test_applies_archive_entry_and_uncompressed_size_budgets(self):
        raw = build_package()
        with self.assertRaisesRegex(ValueError, "entry-count"):
            parse_taxonomy_package(raw, max_entries=2)
        with self.assertRaisesRegex(ValueError, "uncompressed-byte"):
            parse_taxonomy_package(raw, max_uncompressed_bytes=100)

    def test_skips_unsafe_members_and_validates_entry_point_paths(self):
        package = parse_taxonomy_package(build_package(unsafe_member=True))
        self.assertFalse(any(item.path == "../outside.xml" for item in package.documents))
        self.assertTrue(any("unsafe taxonomy package member" in item for item in package.warnings))
        self.assertIsNone(
            get_taxonomy_package_document(package, "../taxonomy/us-gaap/us-gaap-2026.xsd")
        )


if __name__ == "__main__":
    unittest.main()
