## 14. Data architecture (`data:`)

**Purpose:** Model business data semantically, then map it to physical stores, schemas, migrations, temporal behavior, and security controls.

### 14.1 Conceptual modeling classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `data:DomainModel` | `core:Specification` | Business domain representation. |
| `data:Entity` | `core:Concept` | Business entity type. |
| `data:EntityType` | `core:Concept` | Classification of entity kind. |
| `data:Attribute` | `core:KnowledgeObject` | Entity property. |
| `data:Relationship` | `core:KnowledgeObject` | Semantic relation between entities. |
| `data:Association` | `data:Relationship` | Many-to-many or qualified association. |
| `data:AssociationAttribute` | `data:Attribute` | Attribute carried by an association. |
| `data:Aggregate` | `core:KnowledgeObject` | Consistency boundary of entities and value objects. |
| `data:AggregateRoot` | `data:Entity` | Entity that owns an aggregate boundary. |
| `data:ValueObject` | `core:KnowledgeObject` | Immutable value defined by its attributes. |
| `data:DomainEvent` | `core:KnowledgeObject` | Domain occurrence; maps to `event:EventType`. |
| `data:EntityIdentifier` | `core:KnowledgeObject` | Identifier of an entity. |
| `data:NaturalKey` | `data:EntityIdentifier` | Business-meaning key. |
| `data:SurrogateKey` | `data:EntityIdentifier` | Generated key. |
| `data:CompositeKey` | `data:EntityIdentifier` | Key made of several attributes. |
| `data:TemporalAttribute` | `data:Attribute` | Attribute valid over time. |
| `data:DerivedAttribute` | `data:Attribute` | Computed from other data. |
| `data:CalculatedAttribute` | `data:DerivedAttribute` | Calculated value. |
| `data:DataType` | `core:KnowledgeObject` | Data type. |
| `data:Enumeration` | `data:DataType` | Finite set of allowed values. |
| `data:Lifecycle` | `core:KnowledgeObject` | Entity lifecycle. |
| `data:State` | `core:KnowledgeObject` | Lifecycle state. |
| `data:Transition` | `core:KnowledgeObject` | Allowed state transition. |
| `data:DataContract` | `contract:DataContract` | Data shape and semantics; alias of contract class. |

### 14.2 Relational modeling classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `data:Database` | `core:Artifact` | Database system or instance definition. |
| `data:DatabaseSchema` | `core:Artifact` | Logical or physical schema. |
| `data:Table` | `core:KnowledgeObject` | Database table. |
| `data:Column` | `core:KnowledgeObject` | Database column. |
| `data:PrimaryKey` | `data:Constraint` | Primary key. |
| `data:ForeignKey` | `data:Constraint` | Foreign key. |
| `data:UniqueConstraint` | `data:Constraint` | Uniqueness constraint. |
| `data:CheckConstraint` | `data:Constraint` | Check constraint. |
| `data:NotNullConstraint` | `data:Constraint` | Non-null constraint. |
| `data:Constraint` | `core:Constraint` | Database constraint base class. |
| `data:Index` | `core:KnowledgeObject` | Index definition. |
| `data:CompositeIndex` | `data:Index` | Multi-column index. |
| `data:PartialIndex` | `data:Index` | Index over a subset of rows. |
| `data:ExpressionIndex` | `data:Index` | Index on an expression. |
| `data:Sequence` | `core:KnowledgeObject` | Sequence generator. |
| `data:View` | `core:KnowledgeObject` | Database view. |
| `data:MaterializedView` | `data:View` | Materialized view. |
| `data:Trigger` | `core:KnowledgeObject` | Database trigger. |
| `data:StoredProcedure` | `core:KnowledgeObject` | Stored procedure. |
| `data:Function` | `core:KnowledgeObject` | Database function. |
| `data:Partition` | `core:KnowledgeObject` | Data partition. |
| `data:PartitionStrategy` | `core:KnowledgeObject` | Partitioning strategy. |
| `data:Migration` | `core:Artifact` | Schema migration. |

### 14.3 Data architecture classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `data:DataStore` | `core:KnowledgeObject` | Storage system or logical store. |
| `data:DataSource` | `core:KnowledgeObject` | Input data source. |
| `data:DataSink` | `core:KnowledgeObject` | Output data destination. |
| `data:ReadModel` | `core:KnowledgeObject` | Query-optimized model. |
| `data:WriteModel` | `core:KnowledgeObject` | Command-optimized model. |
| `data:Projection` | `core:KnowledgeObject` | Derived data representation. |
| `data:DataTransferObject` | `contract:DataContract` | Data exchange shape. |
| `data:DataPipeline` | `core:KnowledgeObject` | Ordered data movement and transformation. |
| `data:DataTransformation` | `core:KnowledgeObject` | Transformation rule or operation. |
| `data:DataMigration` | `data:Migration` | Data content migration. |
| `data:DataRetentionPolicy` | `core:Constraint` | Retention and deletion rule. |
| `data:DataArchive` | `core:KnowledgeObject` | Archived data store. |
| `data:DataSnapshot` | `core:KnowledgeObject` | Point-in-time copy. |
| `data:DataLineage` | `core:KnowledgeObject` | Lineage; see `lineage:` module. |
| `data:DataQualityRule` | `core:Constraint` | Data quality rule; see `lineage:`. |
| `data:DataValidationRule` | `core:Constraint` | Validation rule. |
| `data:TemporalRecord` | `core:KnowledgeObject` | Record with valid-time or transaction-time semantics. |
| `data:HistoryRecord` | `core:KnowledgeObject` | Historical version of a record. |

### 14.4 Entity and relationship properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `data:hasAttribute` | Object | `data:Entity` → `data:Attribute` | Entity attribute. |
| `data:hasRelationship` | Object | `data:Entity` → `data:Relationship` | Relationship. |
| `data:sourceEntity` | Object | `data:Relationship` → `data:Entity` | Source entity. |
| `data:targetEntity` | Object | `data:Relationship` → `data:Entity` | Target entity. |
| `data:cardinality` | Object | `data:Relationship` → `data:Cardinality` | Cardinality individual. |
| `data:optionality` | Datatype | `data:Relationship` → `xsd:boolean` | Optional relation. |
| `data:ownership` | Object | `data:Relationship` → `data:Entity` | Owning entity. |
| `data:lifecycleDependency` | Object | `data:Relationship` → `data:Lifecycle` | Lifecycle coupling. |
| `data:referentialBehavior` | Datatype | `data:Relationship` → `xsd:string` | Referential action. |
| `data:mutable` | Datatype | `data:Relationship` → `xsd:boolean` | Whether relation can change. |
| `data:tenantScoped` | Datatype | `data:Relationship`/`data:Entity`/`data:Table`/`data:Column` → `xsd:boolean` | Tenant-scoped flag. |
| `data:hasAssociationAttribute` | Object | `data:Association` → `data:AssociationAttribute` | Attribute on association. |
| `data:temporal` | Datatype | `data:Relationship`/`data:Attribute` → `xsd:boolean` | Temporal flag. |
| `data:representsEntity` | Object | `data:Table`/`data:View`/`data:MaterializedView` → `data:Entity` | Physical representation of entity. |
| `data:containsEntity` | Object | `data:DomainModel` → `data:Entity` | Domain model membership. |
| `data:containsRelationship` | Object | `data:DomainModel` → `data:Relationship` | Domain model membership. |
| `data:hasDataType` | Object | `data:Attribute`/`data:Column` → `data:DataType`/`data:Enumeration` | Type. |
| `data:hasIdentifier` | Object | `data:Entity` → `data:EntityIdentifier` | Identifier. |
| `data:identifies` | Object | `data:EntityIdentifier` → `data:Entity` | Target entity. |
| `data:derivedFromAttribute` | Object | `data:DerivedAttribute` → `data:Attribute` | Calculation input. |
| `data:hasLifecycle` | Object | `data:Entity` → `data:Lifecycle` | Lifecycle. |
| `data:hasState` | Object | `data:Lifecycle` → `data:State` | State. |
| `data:hasTransition` | Object | `data:Lifecycle` → `data:Transition` | Transition. |
| `data:fromState` | Object | `data:Transition` → `data:State` | Source state. |
| `data:toState` | Object | `data:Transition` → `data:State` | Destination state. |
| `data:transitionPrecondition` | Object | `data:Transition` → `core:Constraint` | Precondition. |
| `data:transitionRequiredPermission` | Object | `data:Transition` → `auth:Permission` | Required permission. |
| `data:transitionEmitsEvent` | Object | `data:Transition` → `event:EventType` | Emitted event. |
| `data:transitionSideEffect` | Datatype | `data:Transition` → `rdf:langString` | Side effect description. |
| `data:belongsToAggregate` | Object | `data:Entity`/`data:ValueObject` → `data:Aggregate` | Aggregate membership. |
| `data:hasAggregateRoot` | Object | `data:Aggregate` → `data:AggregateRoot` | Aggregate root. |

### 14.5 Physical schema properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `data:hasTable` | Object | `data:DatabaseSchema` → `data:Table` | Table membership. |
| `data:hasColumn` | Object | `data:Table` → `data:Column` | Column membership. |
| `data:hasIndex` | Object | `data:Table` → `data:Index` | Index. |
| `data:hasConstraint` | Object | `data:Table`/`data:Column` → `data:Constraint` | Constraint. |
| `data:hasMigration` | Object | `data:DatabaseSchema` → `data:Migration` | Migration. |
| `data:columnName` | Datatype | `data:Column` → `xsd:string` | Column name. |
| `data:columnType` | Datatype | `data:Column` → `xsd:string` | Column data type. |
| `data:attributeType` | Datatype | `data:Attribute` → `xsd:string` | Attribute data type. |
| `data:nullable` | Datatype | `data:Column` → `xsd:boolean` | Nullable flag. |
| `data:defaultValue` | Datatype | `data:Column`/`data:Attribute` → `xsd:string` | Default value; distinct from `core:defaultValue` for parameters. |
| `data:generatedValue` | Datatype | `data:Column` → `xsd:string` | Generated or computed expression. |
| `data:keyOrder` | Datatype | `data:PrimaryKey`/`data:CompositeKey` → `xsd:integer` | Key column order. |
| `data:foreignKeyTarget` | Object | `data:ForeignKey` → `data:Table`/`data:Column` | Target. |
| `data:onDeleteAction` | Datatype | `data:ForeignKey` → `xsd:string` | Delete behavior. |
| `data:onUpdateAction` | Datatype | `data:ForeignKey` → `xsd:string` | Update behavior. |
| `data:indexMethod` | Datatype | `data:Index` → `xsd:string` | Index method. |
| `data:indexPredicate` | Datatype | `data:PartialIndex` → `xsd:string` | Partial index predicate. |
| `data:partitionKey` | Object | `data:Table`/`data:PartitionStrategy` → `data:Column`/`data:Attribute` | Partition key. |
| `data:softDelete` | Datatype | `data:Table`/`data:Entity` → `xsd:boolean` | Soft-delete support. |
| `data:versionColumn` | Object | `data:Table` → `data:Column` | Optimistic concurrency column. |
| `data:temporalStrategy` | Datatype | `data:Table`/`data:Entity` → `xsd:string` | Temporal strategy. |
| `data:migrationFrom` | Object | `data:Migration` → `data:DatabaseSchema`/`core:Version` | Source schema or version. |
| `data:migrationTo` | Object | `data:Migration` → `data:DatabaseSchema`/`core:Version` | Target schema or version. |
| `data:migrationCompatible` | Datatype | `data:Migration` → `xsd:boolean` | Compatibility flag. |

### 14.6 Cardinality and state individuals

`data:OneToOne`, `data:OneToMany`, `data:ManyToOne`, `data:ManyToMany`, `data:ZeroOrOne`, `data:ZeroOrMany`, `data:One`, `data:OneOrMany`.

### 14.7 Additional modeling features

Explicitly represent: tenant boundaries, ownership, data classification, PII designation, encryption requirements, data residency, retention and deletion, temporal validity, optimistic concurrency, soft deletion, audit history, row-level security, transaction isolation, referential integrity, cascading behavior, and migration compatibility.

**Properties:** `data:dataClassification` (→ `skos:Concept`), `data:containsPII` (`xsd:boolean`), `data:encryptionAtRestRequired` (`xsd:boolean`), `data:encryptionInTransitRequired` (`xsd:boolean`), `data:dataResidency` (→ `xsd:string`/`i18n:Locale` region), `data:retentionPeriod` (→ `xsd:duration`), `data:rowLevelSecurityPolicy` (→ `auth:Policy`), `data:transactionIsolation` (`xsd:string`), `data:auditEnabled` (`xsd:boolean`), `data:owner` (→ `prov:Agent`).

Data classification individuals: `data:Public`, `data:Internal`, `data:Confidential`, `data:Restricted`, `data:PersonalData`.

### 14.8 Temporal data concepts

| Term | Type | Meaning |
| --- | --- | --- |
| `data:validTime` | Property | Time period when a fact is true in the business. |
| `data:transactionTime` | Property | Time when the fact was recorded in the system. |
| `data:effectiveDate` | Property | Start of validity. |
| `data:expirationDate` | Property | End of validity. |
| `data:snapshotTime` | Property | Time represented by a snapshot. |
| `data:historicalState` | Class/property | Past state of an entity. |
| `data:changeEvent` | Class | Event recording a data change. |

Example: a user's team membership can change over time. A report asking who owned a sales team last quarter needs temporal membership, not only current membership.

---



## Data expansion

### Additional classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `data:SchemaRegistry` | `core:KnowledgeObject` | Registry of data schemas and subjects. |
| `data:SchemaSubject` | `core:KnowledgeObject` | Named subject in a schema registry. |
| `data:CompatibilityMode` | `skos:Concept` | Schema compatibility policy. |
| `data:SchemaCompatibilityRule` | `core:Constraint` | Compatibility rule for schema evolution. |
| `data:DataProduct` | `core:Artifact` | Owned, documented, and discoverable data asset. |
| `data:DataDomainOwner` | `prov:Agent` | Owner of a data domain or product. |
| `data:DataMeshContract` | `contract:DataContract` | Contract between data producer and consumer. |
| `data:VirtualView` | `data:View` | Virtual view over federated data. |
| `data:FederatedQuery` | `bi:QueryDefinition` | Query across multiple data sources. |
| `data:CDCStream` | `core:KnowledgeObject` | Change-data-capture stream. |
| `data:BatchJob` | `core:Artifact` | Scheduled batch data job. |
| `data:SchemaMapping` | `core:KnowledgeObject` | Mapping between two schemas. |
| `data:DataDomain` | `domain:BusinessDomain` | Data domain owned by a team. |

### Additional properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `data:hasSchemaRegistry` | Object | `data:DatabaseSchema`/`core:Artifact` → `data:SchemaRegistry` | Registry. |
| `data:registersSubject` | Object | `data:SchemaRegistry` → `data:SchemaSubject` | Registered subject. |
| `data:subjectSchema` | Object | `data:SchemaSubject` → `contract:Schema` | Schema under subject. |
| `data:subjectCompatibility` | Object | `data:SchemaSubject` → `data:CompatibilityMode` | Compatibility mode. |
| `data:hasCompatibilityRule` | Object | `data:SchemaSubject` → `data:SchemaCompatibilityRule` | Rule. |
| `data:ownedByDataDomain` | Object | `data:DataProduct`/`data:Entity` → `data:DataDomain`/`data:DataDomainOwner` | Ownership. |
| `data:producesDataProduct` | Object | `core:Artifact`/`data:DataPipeline` → `data:DataProduct` | Production. |
| `data:consumesDataProduct` | Object | `core:Artifact`/`ui:View`/`bi:Report` → `data:DataProduct` | Consumption. |
| `data:federatesSource` | Object | `data:FederatedQuery` → `data:DataSource`/`data:DataStore` | Federated source. |
| `data:usesCDC` | Object | `data:DataPipeline`/`data:DataProduct` → `data:CDCStream` | Change capture stream. |
| `data:hasBatchJob` | Object | `data:DataPipeline` → `data:BatchJob` | Batch job. |
| `data:mappingSource` | Object | `data:SchemaMapping` → `contract:Schema`/`data:Table` | Source schema. |
| `data:mappingTarget` | Object | `data:SchemaMapping` → `contract:Schema`/`data:Table` | Target schema. |
| `data:mappingExpression` | Datatype | `data:SchemaMapping` → `xsd:string` | Mapping expression. |
| `data:contractParty` | Object | `data:DataMeshContract` → `prov:Agent`/`core:Artifact` | Producer or consumer. |
| `data:contractSLA` | Object | `data:DataMeshContract` → `observe:SLO`/`test:TestSpecification` | Data contract service level. |
