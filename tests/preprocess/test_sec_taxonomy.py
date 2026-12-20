"""Offline taxonomy schema/linkbase parser tests."""

import unittest

from quantmind.preprocess.sec_taxonomy import (
    TaxonomyConcept,
    TaxonomyRelationship,
    build_dimensional_relationship_sets,
    build_taxonomy_relationship_networks,
    extract_linkbase_refs,
    extract_schema_refs,
    extract_taxonomy_linkbase_references,
    extract_taxonomy_schema_references,
    parse_taxonomy_linkbase,
    parse_taxonomy_reference_linkbase,
    parse_taxonomy_schema,
    validate_sec_taxonomy_url,
    validate_taxonomy_url,
)

SCHEMA_URL = (
    "https://www.sec.gov/Archives/edgar/data/320193/000032019324000001/acme.xsd"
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
  <link:roleType roleURI="urn:role:statement" id="statement">
   <link:definition>Primary financial statement</link:definition>
   <link:usedOn>link:presentationLink</link:usedOn>
  </link:roleType>
  <link:arcroleType arcroleURI="urn:arcrole:average-item"
   id="average-item" cyclesAllowed="none">
   <link:definition>Weighted average item relationship</link:definition>
   <link:usedOn>link:calculationArc</link:usedOn>
  </link:arcroleType>
 </xs:appinfo></xs:annotation>
 <xs:element id="Cost" name="Cost"
  type="xbrli:monetaryItemType"/>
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
        self.assertEqual(extract_schema_refs(html), ("acme.xsd", "other.xsd"))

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
        self.assertEqual(dict(revenue.attributes)["name"], "Revenue")

        axis = concepts["ProductAxis"]
        self.assertTrue(axis.abstract)
        self.assertEqual(
            axis.substitution_group,
            "{http://xbrl.org/2005/xbrldt}dimensionItem",
        )
        self.assertEqual(result.linkbase_refs, ("acme_pre.xml",))
        self.assertEqual(dict(result.fragment_map)["Revenue"], revenue.qname)

    def test_extracts_role_and_arcrole_definitions(self):
        result = parse_taxonomy_schema(SCHEMA, source_url=SCHEMA_URL)
        self.assertEqual(len(result.role_definitions), 1)
        role = result.role_definitions[0]
        self.assertEqual(role.role_uri, "urn:role:statement")
        self.assertEqual(role.definition, "Primary financial statement")
        self.assertEqual(role.used_on, ("link:presentationLink",))
        self.assertEqual(role.element_id, "statement")
        self.assertEqual(dict(role.attributes)["roleURI"], "urn:role:statement")
        self.assertEqual(len(result.arcrole_definitions), 1)
        arcrole = result.arcrole_definitions[0]
        self.assertEqual(arcrole.arcrole_uri, "urn:arcrole:average-item")
        self.assertEqual(
            arcrole.definition, "Weighted average item relationship"
        )
        self.assertEqual(arcrole.cycles_allowed, "none")
        self.assertEqual(arcrole.used_on, ("link:calculationArc",))
        self.assertEqual(dict(arcrole.attributes)["cyclesAllowed"], "none")

    def test_extracts_reference_linkbase_parts(self):
        source = """\
<link:linkbase
 xmlns:link="http://www.xbrl.org/2003/linkbase"
 xmlns:xlink="http://www.w3.org/1999/xlink"
 xmlns:ref="urn:example:reference"
 xmlns:xml="http://www.w3.org/XML/1998/namespace">
 <link:referenceLink xlink:type="extended" xlink:role="urn:role:references">
  <link:loc xlink:label="revenue" xlink:href="acme.xsd#Revenue"/>
  <link:reference xlink:label="ref1" xlink:role="urn:role:authoritative"
   xml:lang="en">
   <ref:Name source="FASB">Accounting Standards Codification</ref:Name>
   <ref:Paragraph>606-10-25-1</ref:Paragraph>
  </link:reference>
  <link:referenceArc xlink:from="revenue" xlink:to="ref1"
   xlink:arcrole="http://www.xbrl.org/2003/arcrole/concept-reference"/>
 </link:referenceLink>
</link:linkbase>
"""
        schema = parse_taxonomy_schema(SCHEMA, source_url=SCHEMA_URL)
        refs = parse_taxonomy_reference_linkbase(
            source,
            source_url=LINKBASE_URL,
            schemas={SCHEMA_URL: dict(schema.fragment_map)},
        )
        self.assertEqual(len(refs), 1)
        reference = refs[0]
        self.assertEqual(
            reference.concept_qname,
            "{https://example.com/acme/2024}Revenue",
        )
        self.assertEqual(reference.role, "urn:role:authoritative")
        self.assertEqual(reference.language, "en")
        self.assertEqual(reference.link_role, "urn:role:references")
        self.assertEqual(
            reference.arcrole,
            "http://www.xbrl.org/2003/arcrole/concept-reference",
        )
        self.assertIn(
            (
                "{urn:example:reference}Name",
                (("source", "FASB"),),
            ),
            reference.part_attributes,
        )
        self.assertIn(
            (
                "{http://www.w3.org/1999/xlink}arcrole",
                "http://www.xbrl.org/2003/arcrole/concept-reference",
            ),
            reference.arc_attributes,
        )
        self.assertEqual(
            reference.parts,
            (
                (
                    "{urn:example:reference}Name",
                    "Accounting Standards Codification",
                ),
                ("{urn:example:reference}Paragraph", "606-10-25-1"),
            ),
        )

    def test_extracts_custom_namespace_generic_link_networks(self):
        generic = """\
<gen:genericLink xmlns:gen="urn:example:generic"
 xmlns:link="http://www.xbrl.org/2003/linkbase"
 xmlns:xlink="http://www.w3.org/1999/xlink"
 xlink:type="extended" xlink:role="urn:role:generic">
 <link:loc xlink:type="locator" xlink:label="revenue"
  xlink:href="acme.xsd#Revenue"/>
 <link:loc xlink:type="locator" xlink:label="cost"
  xlink:href="acme.xsd#Cost"/>
 <gen:arc xlink:type="arc" xlink:from="revenue" xlink:to="cost"
  xlink:arcrole="urn:arcrole:generic" order="3" customAttribute="preserved"/>
</gen:genericLink>
"""
        schema = parse_taxonomy_schema(SCHEMA, source_url=SCHEMA_URL)
        relationships, _ = parse_taxonomy_linkbase(
            generic,
            source_url=LINKBASE_URL,
            schemas={SCHEMA_URL: dict(schema.fragment_map)},
        )
        self.assertEqual(len(relationships), 1)
        relationship = relationships[0]
        self.assertEqual(relationship.network, "generic")
        self.assertEqual(relationship.arc_name, "arc")
        self.assertEqual(relationship.link_role, "urn:role:generic")
        self.assertEqual(relationship.arcrole, "urn:arcrole:generic")
        self.assertEqual(
            relationship.from_qname,
            "{https://example.com/acme/2024}Revenue",
        )
        self.assertEqual(
            relationship.to_qname, "{https://example.com/acme/2024}Cost"
        )
        self.assertEqual(
            dict(relationship.attributes)["customAttribute"], "preserved"
        )
        graph = build_taxonomy_relationship_networks(relationships)
        self.assertEqual(len(graph), 1)
        self.assertEqual(
            graph[0].roots,
            ("{https://example.com/acme/2024}Revenue",),
        )

    def test_builds_presentation_and_calculation_network_graphs(self):
        schema = parse_taxonomy_schema(SCHEMA, source_url=SCHEMA_URL)
        relationships, _ = parse_taxonomy_linkbase(
            LINKBASE,
            source_url=LINKBASE_URL,
            schemas={SCHEMA_URL: dict(schema.fragment_map)},
        )
        networks = build_taxonomy_relationship_networks(relationships)
        by_key = {
            (network.network, network.link_role): network
            for network in networks
        }
        presentation = by_key[("presentation", "urn:role:statement")]
        self.assertEqual(
            presentation.roots,
            ("{https://example.com/acme/2024}Revenue",),
        )
        self.assertTrue(presentation.complete)
        self.assertEqual(len(presentation.relationships), 1)
        self.assertEqual(presentation.relationships[0].order, "1")

        calculation = by_key[("calculation", "urn:role:calc")]
        self.assertEqual(
            calculation.roots,
            ("{https://example.com/acme/2024}Revenue",),
        )
        self.assertEqual(calculation.relationships[0].weight, "-1")

    def test_relationship_network_builder_applies_prohibition_and_detects_cycles(
        self,
    ):
        schema = parse_taxonomy_schema(SCHEMA, source_url=SCHEMA_URL)
        relationships, _ = parse_taxonomy_linkbase(
            LINKBASE,
            source_url=LINKBASE_URL,
            schemas={SCHEMA_URL: dict(schema.fragment_map)},
        )
        presentation = next(
            item for item in relationships if item.network == "presentation"
        )
        cycle_arc = TaxonomyRelationship(
            network=presentation.network,
            link_role=presentation.link_role,
            arcrole=presentation.arcrole,
            arc_name=presentation.arc_name,
            from_qname=presentation.to_qname,
            to_qname=presentation.from_qname,
            from_href=presentation.to_href,
            to_href=presentation.from_href,
            order="2",
            weight=None,
            preferred_label=None,
            use=None,
            priority=None,
            closed=None,
            context_element=None,
            target_role=None,
            usable=None,
            source_url=LINKBASE_URL,
        )
        cyclic = build_taxonomy_relationship_networks(
            (*relationships, cycle_arc)
        )
        presentation_network = next(
            item for item in cyclic if item.network == "presentation"
        )
        self.assertTrue(presentation_network.complete)
        self.assertEqual(len(presentation_network.cycles), 1)
        self.assertFalse(presentation_network.roots)

        prohibited = TaxonomyRelationship(
            **{
                **{
                    name: getattr(presentation, name)
                    for name in presentation.__dataclass_fields__
                },
                "use": "prohibited",
                "priority": "10",
            }
        )
        effective = build_taxonomy_relationship_networks(
            (presentation, prohibited)
        )
        self.assertEqual(effective, ())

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
        self.assertEqual(labels[0].link_role, "urn:role:labels")
        self.assertIn(
            (
                "{http://www.w3.org/1999/xlink}arcrole",
                "http://www.xbrl.org/2003/arcrole/concept-label",
            ),
            labels[0].arc_attributes,
        )
        self.assertEqual(
            labels[0].arcrole,
            "http://www.xbrl.org/2003/arcrole/concept-label",
        )
        self.assertIn(
            ("{http://www.w3.org/XML/1998/namespace}lang", "en"),
            labels[0].attributes,
        )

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

    def test_extracts_imports_includes_and_unlocated_imports(self):
        source = """\
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
 <xs:import namespace="urn:gaap" schemaLocation="https://xbrl.fasb.org/us-gaap/2026/elts/us-gaap-2026.xsd"/>
 <xs:include schemaLocation="parts/common.xsd"/>
 <xs:import namespace="urn:unknown"/>
</xs:schema>
"""
        references = extract_taxonomy_schema_references(
            source, source_url=SCHEMA_URL
        )
        self.assertEqual(
            [reference.kind for reference in references],
            [
                "schema_import",
                "schema_include",
                "schema_import_missing_location",
            ],
        )
        self.assertEqual(references[0].namespace, "urn:gaap")
        self.assertEqual(references[1].href, "parts/common.xsd")
        self.assertEqual(references[2].href, "")

    def test_standard_taxonomy_hosts_are_allowlisted_and_http_is_upgraded(self):
        fasb = validate_taxonomy_url(
            "http://xbrl.fasb.org/us-gaap/2026/elts/us-gaap-2026.xsd",
            SCHEMA_URL,
            SCHEMA_URL,
        )
        dei = validate_taxonomy_url(
            "https://xbrl.sec.gov/dei/2026/dei-2026.xsd",
            SCHEMA_URL,
            SCHEMA_URL,
        )
        xbrl = validate_taxonomy_url(
            "http://www.xbrl.org/2003/xbrl-instance-2003-12-31.xsd",
            SCHEMA_URL,
            SCHEMA_URL,
        )
        self.assertEqual(
            fasb,
            "https://xbrl.fasb.org/us-gaap/2026/elts/us-gaap-2026.xsd",
        )
        self.assertEqual(dei, "https://xbrl.sec.gov/dei/2026/dei-2026.xsd")
        self.assertEqual(
            xbrl,
            "https://www.xbrl.org/2003/xbrl-instance-2003-12-31.xsd",
        )
        for candidate in (
            "https://example.com/evil.xsd",
            "https://xbrl.fasb.org/private/evil.xsd",
            "https://xbrl.sec.gov/other/path/evil.zip",
            "https://xbrl.sec.gov/private/evil.xsd",
        ):
            with self.subTest(candidate=candidate):
                with self.assertRaises(ValueError):
                    validate_taxonomy_url(candidate, SCHEMA_URL, SCHEMA_URL)

    def test_discovers_instance_linkbase_refs_and_linkbase_locators(self):
        html = """
        <html>
          <link:schemaRef xlink:href="acme.xsd"/>
          <link:linkbaseRef xlink:href="extra.xml"/>
        </html>
        """
        self.assertEqual(extract_linkbase_refs(html), ("extra.xml",))
        source = """\
<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase"
 xmlns:xlink="http://www.w3.org/1999/xlink">
 <link:roleRef xlink:href="roles.xsd#role"/>
 <link:arcroleRef xlink:href="arcroles.xsd#arcrole"/>
 <link:presentationLink xlink:role="urn:role:pre">
  <link:loc xlink:label="item" xlink:href="acme.xsd#Revenue"/>
 </link:presentationLink>
</link:linkbase>
"""
        references = extract_taxonomy_linkbase_references(
            source, source_url=LINKBASE_URL
        )
        self.assertEqual(
            [reference.kind for reference in references],
            ["linkbase_roleRef", "linkbase_arcroleRef", "linkbase_loc"],
        )

    def test_builds_target_role_aware_dimensional_relationship_sets(self):
        revenue = "{urn:custom}Revenue"
        cube = "{urn:custom}StatementTable"
        axis = "{urn:custom}ProductAxis"
        domain = "{urn:custom}ProductDomain"
        member_a = "{urn:custom}HardwareMember"
        member_b = "{urn:custom}ServicesMember"
        default_member = "{urn:custom}AllProducts"

        def concept(name, qname, substitution=None):
            return TaxonomyConcept(
                name=name,
                qname=qname,
                element_id=None,
                type_qname=None,
                substitution_group=substitution,
                period_type="duration",
                balance=None,
                abstract=False,
                nillable=True,
                source_url=SCHEMA_URL,
            )

        def arc(arcrole, source, target, role, **attributes):
            return TaxonomyRelationship(
                network="definition",
                link_role=role,
                arcrole=arcrole,
                arc_name="definitionArc",
                from_qname=source,
                to_qname=target,
                from_href=None,
                to_href=None,
                order="1",
                weight=None,
                preferred_label=None,
                use=attributes.get("use"),
                priority=attributes.get("priority"),
                closed=attributes.get("closed"),
                context_element=attributes.get("context_element"),
                target_role=attributes.get("target_role"),
                usable=attributes.get("usable"),
                source_url=LINKBASE_URL,
            )

        relationships = (
            arc(
                "http://xbrl.org/int/dim/arcrole/all",
                revenue,
                cube,
                "urn:role:statement",
                target_role="urn:role:cube",
                closed="true",
                context_element="scenario",
            ),
            arc(
                "http://xbrl.org/int/dim/arcrole/hypercube-dimension",
                cube,
                axis,
                "urn:role:cube",
                target_role="urn:role:domain",
            ),
            arc(
                "http://xbrl.org/int/dim/arcrole/dimension-domain",
                axis,
                domain,
                "urn:role:domain",
                target_role="urn:role:members",
            ),
            arc(
                "http://xbrl.org/int/dim/arcrole/domain-member",
                domain,
                member_a,
                "urn:role:members",
            ),
            arc(
                "http://xbrl.org/int/dim/arcrole/domain-member",
                domain,
                default_member,
                "urn:role:members",
            ),
            arc(
                "http://xbrl.org/int/dim/arcrole/domain-member",
                member_a,
                member_b,
                "urn:role:members",
                usable="false",
            ),
            arc(
                "http://xbrl.org/int/dim/arcrole/dimension-default",
                axis,
                default_member,
                "urn:role:domain",
            ),
        )
        concepts = (
            concept("Revenue", revenue),
            concept(
                "StatementTable",
                cube,
                "{http://xbrl.org/2005/xbrldt}hypercubeItem",
            ),
            concept(
                "ProductAxis",
                axis,
                "{http://xbrl.org/2005/xbrldt}dimensionItem",
            ),
        )

        result = build_dimensional_relationship_sets(relationships, concepts)

        self.assertEqual(len(result), 1)
        dimensional_set = result[0]
        self.assertTrue(dimensional_set.complete)
        self.assertEqual(dimensional_set.primary_item_qname, revenue)
        self.assertEqual(dimensional_set.hypercube_qname, cube)
        self.assertTrue(dimensional_set.closed)
        self.assertEqual(dimensional_set.context_element, "scenario")
        self.assertEqual(len(dimensional_set.dimensions), 1)
        dimension = dimensional_set.dimensions[0]
        self.assertEqual(dimension.dimension_type, "explicit")
        self.assertEqual(dimension.domain_qname, domain)
        self.assertEqual(dimension.default_member_qname, default_member)
        self.assertEqual(
            [member.qname for member in dimension.members],
            [domain, member_a, member_b, default_member],
        )
        self.assertTrue(dimension.members[0].usable)
        self.assertTrue(dimension.members[1].usable)
        self.assertFalse(dimension.members[2].usable)
        self.assertTrue(dimension.members[3].usable)

    def test_typed_dimension_uses_typed_domain_reference_without_explicit_domain(
        self,
    ):
        typed_axis = "{urn:custom}ProductAxis"
        revenue = "{urn:custom}Revenue"
        cube = "{urn:custom}StatementTable"

        concepts = (
            TaxonomyConcept(
                name="ProductAxis",
                qname=typed_axis,
                element_id=None,
                type_qname="{http://www.w3.org/2001/XMLSchema}string",
                substitution_group="{http://xbrl.org/2005/xbrldt}dimensionItem",
                period_type="instant",
                balance=None,
                abstract=False,
                nillable=True,
                source_url=SCHEMA_URL,
                typed_domain_ref="product-domain.xsd#ProductDomain",
            ),
        )

        def arc(arcrole, source, target, role, **attributes):
            return TaxonomyRelationship(
                network="definition",
                link_role=role,
                arcrole=arcrole,
                arc_name="definitionArc",
                from_qname=source,
                to_qname=target,
                from_href=None,
                to_href=None,
                order="1",
                weight=None,
                preferred_label=None,
                use=None,
                priority=None,
                closed=attributes.get("closed"),
                context_element=attributes.get("context_element"),
                target_role=attributes.get("target_role"),
                usable=None,
                source_url=LINKBASE_URL,
            )

        relationships = (
            arc(
                "http://xbrl.org/int/dim/arcrole/all",
                revenue,
                cube,
                "urn:role:stmt",
                closed="true",
                context_element="segment",
                target_role="urn:role:cube",
            ),
            arc(
                "http://xbrl.org/int/dim/arcrole/hypercube-dimension",
                cube,
                typed_axis,
                "urn:role:cube",
            ),
        )
        result = build_dimensional_relationship_sets(relationships, concepts)
        self.assertEqual(len(result), 1)
        dimension = result[0].dimensions[0]
        self.assertEqual(dimension.dimension_type, "typed")
        self.assertEqual(
            dimension.typed_domain_ref,
            "product-domain.xsd#ProductDomain",
        )
        self.assertIsNone(dimension.domain_qname)
        self.assertEqual(dimension.members, ())
        self.assertTrue(dimension.complete)


if __name__ == "__main__":
    unittest.main()
