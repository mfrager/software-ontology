# SKOS ConceptSchemes

`ontology-scheme.ttl` contains the root `scheme:OntologyScheme` concept scheme. It has top concepts for each top-level category in the ontology index, narrower concepts for each of the 66 modules, and narrower concepts for every ontology term.

`project-spec-scheme.ttl` contains `ps:ProjectSpecScheme` version 1.1.0, the tree schema for project design-specification data used by the `se-design` CLI. Each concept describes a dictionary, array, or value node. Array nodes point to their item shape with `ps:item`; dictionary nodes list child fields with `skos:narrower`. Module submodules and nested design element children use recursive `ps:item` references. See `design/spec_generator_overview.md` for the full design.
