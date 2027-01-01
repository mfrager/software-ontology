## 13. Source code (`code:`)

**Purpose:** Describe actual code and link it to design, contracts, data, and tests.

### 13.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `code:Repository` | `core:KnowledgeObject` | Version-controlled repository. |
| `code:Branch` | `core:KnowledgeObject` | Branch. |
| `code:Commit` | `core:KnowledgeObject` | Commit. |
| `code:Tag` | `core:KnowledgeObject` | Tag. |
| `code:PullRequest` | `core:KnowledgeObject` | Pull or merge request. |
| `code:Directory` | `core:KnowledgeObject` | Directory. |
| `code:SourceFile` | `core:Artifact` | Source file. |
| `code:Namespace` | `core:KnowledgeObject` | Code namespace. |
| `code:Package` | `core:KnowledgeObject` | Code package. |
| `code:Class` | `core:KnowledgeObject` | Class. |
| `code:Interface` | `core:KnowledgeObject` | Code interface. |
| `code:Function` | `core:KnowledgeObject` | Function. |
| `code:Method` | `code:Function` | Method. |
| `code:Variable` | `core:KnowledgeObject` | Variable. |
| `code:Constant` | `code:Variable` | Constant. |
| `code:Type` | `core:KnowledgeObject` | Code type. |
| `code:GenericType` | `code:Type` | Generic or parameterized type. |
| `code:Enum` | `code:Type` | Enumeration type. |
| `code:Annotation` | `core:KnowledgeObject` | Annotation. |
| `code:Decorator` | `core:KnowledgeObject` | Decorator. |
| `code:Import` | `core:KnowledgeObject` | Import statement. |
| `code:Export` | `core:KnowledgeObject` | Export declaration. |
| `code:DependencyReference` | `core:KnowledgeObject` | Reference to an external dependency. |
| `code:CodeBlock` | `core:KnowledgeObject` | Block of code. |
| `code:CodeFragment` | `core:KnowledgeObject` | Extracted code fragment. |
| `code:GeneratedCode` | `code:SourceFile`/`code:CodeFragment` | Generated code. |
| `code:CodeTemplate` | `core:Template` | Code-generation template. |
| `code:Symbol` | `core:KnowledgeObject` | Named code symbol; superclass for classes, functions, variables. |

### 13.2 Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `code:declares` | Object | `code:SourceFile`/`code:Package`/`code:Class` → `code:Symbol` | Declares symbol. |
| `code:imports` | Object | `code:SourceFile`/`code:Module` → `code:Import`/`code:Namespace`/`code:Symbol` | Imports. |
| `code:exports` | Object | `code:SourceFile`/`code:Module` → `code:Export`/`code:Symbol` | Exports. |
| `code:calls` | Object | `code:Function`/`code:Method` → `code:Function`/`code:Method` | Calls. |
| `code:inheritsFrom` | Object | `code:Class`/`code:Type` → `code:Class`/`code:Type` | Inheritance. |
| `code:implementsInterface` | Object | `code:Class` → `code:Interface`/`core:Interface` | Implements. |
| `code:overrides` | Object | `code:Method` → `code:Method` | Overrides. |
| `code:instantiates` | Object | `code:Class`/`code:Function` → `code:Class` | Instantiates. |
| `code:referencesSymbol` | Object | `core:KnowledgeObject` → `code:Symbol` | References code symbol. |
| `code:containsSymbol` | Object | `code:SourceFile`/`code:Package`/`code:Class` → `code:Symbol` | Contains symbol. |
| `code:generatedFrom` | Object | `code:GeneratedCode` → `code:CodeTemplate`/`core:Template`/`core:KnowledgeObject` | Origin of generated code. |
| `code:testedBy` | Object | `code:Symbol`/`core:Artifact` → `test:TestSuite`/`test:TestCase` | Tests covering code. |
| `code:readsFrom` | Object | `code:Symbol`/`code:Artifact` → `data:Table`/`data:Entity` | Data read. |
| `code:writesTo` | Object | `code:Symbol`/`code:Artifact` → `data:Table`/`data:Entity` | Data written. |
| `code:protectedBy` | Object | `code:Symbol`/`code:Artifact` → `auth:Policy` | Policy protecting code path. |
| `code:hasFilePath` | Datatype | `code:SourceFile` → `xsd:string` | File path. |
| `code:hasSymbolName` | Datatype | `code:Symbol` → `xsd:string` | Symbol name. |
| `code:qualifiedName` | Datatype | `code:Symbol` → `xsd:string` | Fully qualified name. |
| `code:signature` | Datatype | `code:Function`/`code:Method` → `xsd:string` | Signature. |
| `code:visibility` | Datatype | `code:Symbol` → `xsd:string` | Visibility (`public`, `private`, `protected`, `internal`). |
| `code:sourceRange` | Datatype | `code:Symbol` → `xsd:string` | Line or character range. |
| `code:codeHash` | Datatype | `code:SourceFile`/`code:CodeFragment` → `xsd:string` | Content hash. |
| `code:complexity` | Datatype | `code:Symbol` → `xsd:decimal` | Cyclomatic or other complexity. |
| `code:testCoverage` | Datatype | `code:Symbol` → `xsd:decimal` | Coverage percentage. |
| `code:generated` | Datatype | `code:SourceFile` → `xsd:boolean` | Generated flag. |
| `code:deprecated` | Datatype | `code:Symbol`/`code:SourceFile` → `xsd:boolean` | Deprecated flag. |
| `code:language` | Object | `code:SourceFile`/`code:Symbol` → `technology:ProgrammingLanguage` | Language. |

**Example code links:** `ContactRepository realizes ContactRepositoryInterface`, `implements ContactPersistenceCapability`, `readsFrom ContactTable`, `protectedBy TenantIsolationPolicy`, `testedBy ContactRepositoryTestSuite`.

---

