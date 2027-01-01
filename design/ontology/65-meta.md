# Meta-ontology and alignment (`meta:`)

**Purpose:** Let the library describe its own modules, terms, mappings, deprecations, proposals, releases, and validation shapes as graph data.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `meta:OntologyModule` | `core:KnowledgeObject` | One ontology module. |
| `meta:TermDefinition` | `core:KnowledgeObject` | Definition record for a class, property, or individual. |
| `meta:TermStatus` | `skos:Concept` | Proposed, active, deprecated, or retired. |
| `meta:MappingRule` | `core:Specification` | Rule that maps a term to another vocabulary or schema. |
| `meta:AlignmentAssertion` | `core:KnowledgeObject` | Claim that two terms are equivalent, broader, narrower, or related. |
| `meta:ExternalVocabulary` | `core:KnowledgeObject` | External ontology or vocabulary. |
| `meta:ImportDeclaration` | `core:KnowledgeObject` | Declared import of another module. |
| `meta:DeprecatedTerm` | `meta:TermDefinition` | Term marked for deprecation. |
| `meta:TermProposal` | `core:KnowledgeObject` | Proposed new term or change. |
| `meta:EditorialNote` | `core:KnowledgeObject` | Note for ontology editors. |
| `meta:SchemaRelease` | `governance:LibraryRelease` | Release of ontology modules. |
| `meta:ValidationShape` | `core:KnowledgeObject` | SHACL shape described as data. |
| `meta:SemanticMapping` | `core:KnowledgeObject` | Mapping between source and target terms. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `meta:definesTerm` | Object | `meta:OntologyModule` → `meta:TermDefinition` | Defined term. |
| `meta:termOwnerModule` | Object | `meta:TermDefinition`/`meta:TermProposal` → `meta:OntologyModule` | Owner module. |
| `meta:termStatus` | Object | `meta:TermDefinition` → `meta:TermStatus` | Term status. |
| `meta:termIRI` | Datatype | `meta:TermDefinition` → `xsd:anyURI` | Term IRI. |
| `meta:termKind` | Datatype | `meta:TermDefinition` → `xsd:string` | Class, object property, datatype property, or individual. |
| `meta:replacedByTerm` | Object | `meta:DeprecatedTerm` → `meta:TermDefinition` | Replacement term. |
| `meta:deprecatedInRelease` | Object | `meta:DeprecatedTerm` → `meta:SchemaRelease` | Deprecation release. |
| `meta:mapsToTerm` | Object | `meta:MappingRule`/`meta:SemanticMapping` → `meta:TermDefinition`/`meta:ExternalVocabulary` | Target term. |
| `meta:mappingSource` | Object | `meta:MappingRule` → `meta:TermDefinition`/`core:KnowledgeObject` | Source term. |
| `meta:mappingExpression` | Datatype | `meta:MappingRule` → `xsd:string` | Mapping rule expression. |
| `meta:hasAlignment` | Object | `meta:TermDefinition`/`meta:OntologyModule` → `meta:AlignmentAssertion` | Alignment assertion. |
| `meta:alignmentType` | Object | `meta:AlignmentAssertion` → `skos:Concept` | Exact match, close match, broader, narrower, or related. |
| `meta:alignsWithVocabulary` | Object | `meta:OntologyModule`/`meta:AlignmentAssertion` → `meta:ExternalVocabulary` | External vocabulary. |
| `meta:hasImport` | Object | `meta:OntologyModule` → `meta:ImportDeclaration` | Import. |
| `meta:importsModule` | Object | `meta:ImportDeclaration` → `meta:OntologyModule` | Imported module. |
| `meta:proposesTerm` | Object | `meta:TermProposal` → `meta:TermDefinition`/`core:KnowledgeObject` | Proposed term. |
| `meta:hasEditorialNote` | Object | `meta:TermDefinition`/`meta:OntologyModule` → `meta:EditorialNote` | Note. |
| `meta:hasValidationShape` | Object | `meta:OntologyModule`/`meta:TermDefinition` → `meta:ValidationShape` | Shape for the term. |
| `meta:includesModule` | Object | `meta:SchemaRelease` → `meta:OntologyModule` | Module in release. |
| `meta:releaseVersion` | Object | `meta:SchemaRelease` → `core:Version` | Release version. |
