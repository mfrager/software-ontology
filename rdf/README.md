# RDF/OWL ontology

One directory per module. Each module directory contains:

- `ontology.ttl` - ontology header and imports
- `classes.ttl` - OWL classes
- `object-properties.ttl` - OWL object properties
- `datatype-properties.ttl` - OWL datatype properties
- `generated-properties.ttl` - mixed RDF properties
- `individuals.ttl` - named individuals
- `*.shapes.ttl` - SHACL shapes for each group

`ontology.ttl` in this directory imports all module ontologies.
