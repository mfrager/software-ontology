## 26. Testing and verification (`test:`)

**Purpose:** Represent verification as scoped evidence. Every artifact and composition should link to what was actually tested.

### 26.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `test:Test` | `core:KnowledgeObject` | Any test artifact or definition. |
| `test:TestSpecification` | `core:Specification` | Definition of a test. |
| `test:TestCase` | `test:Test` | Individual test. |
| `test:TestSuite` | `core:KnowledgeObject` | Collection of tests. |
| `test:TestFixture` | `core:KnowledgeObject` | Setup or fixture. |
| `test:TestData` | `core:KnowledgeObject` | Data used by a test. |
| `test:TestEnvironment` | `core:KnowledgeObject` | Environment of execution. |
| `test:TestRun` | `core:KnowledgeObject` | Execution of a test suite or case. |
| `test:TestResult` | `core:KnowledgeObject` | Result of one execution. |
| `test:Assertion` | `core:Constraint` | A property being checked. |
| `test:TestOracle` | `core:KnowledgeObject` | Mechanism that decides expected result. |
| `test:TestCoverage` | `core:KnowledgeObject` | What was exercised. |
| `test:VerificationMethod` | `skos:Concept` | Testing or proof technique. |
| `test:VerificationEvidence` | `provenance:Evidence` | Evidence supporting a claim; canonical location of `se:Evidence`. |
| `test:EvidenceRecord` | `test:VerificationEvidence` | Legacy name; use `VerificationEvidence`. |
| `test:TestedConfiguration` | `core:KnowledgeObject` | Artifact version and configuration under test. |
| `test:PropertyBasedTest` | `test:TestCase` | Property-based test. |
| `test:MutationTest` | `test:TestCase` | Mutation test. |
| `test:FuzzTest` | `test:TestCase` | Fuzz test. |
| `test:IntegrationTest` | `test:TestCase` | Integration test. |
| `test:ContractTest` | `test:TestCase` | Contract test. |
| `test:EndToEndTest` | `test:TestCase` | End-to-end test. |
| `test:VisualRegressionTest` | `test:TestCase` | Visual regression test. |
| `test:PerformanceTest` | `test:TestCase` | Performance test. |
| `test:SecurityTest` | `test:TestCase` | Security test. |
| `test:AccessibilityTest` | `test:TestCase` | Accessibility test. |
| `test:ConcurrencyTest` | `test:TestCase` | Concurrency test. |
| `test:MigrationTest` | `test:TestCase` | Migration test. |
| `test:RecoveryTest` | `test:TestCase` | Recovery test. |
| `test:VisualSnapshot` | `core:KnowledgeObject` | Captured rendering. |
| `test:ReferenceImage` | `core:KnowledgeObject` | Approved reference image. |
| `test:RenderedPage` | `core:KnowledgeObject` | Rendered output. |
| `test:VisualDifference` | `core:KnowledgeObject` | Difference between snapshot and reference. |
| `test:LayoutViolation` | `quality:QualityViolation` | Layout rule failure. |
| `test:TypographyViolation` | `quality:QualityViolation` | Typography rule failure. |
| `test:ColorViolation` | `quality:QualityViolation` | Color rule failure. |
| `test:ResponsiveTest` | `test:TestCase` | Responsive behavior test. |
| `test:InteractionReplay` | `core:KnowledgeObject` | Recorded and replayed interaction. |
| `test:ResultStatus` | `skos:Concept` | Passed, failed, skipped, error, flaky. |

### 26.2 Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `test:testsArtifact` | Object | `test:Test`/`test:TestSuite` → `core:Artifact`/`composition:Composition` | Artifact under test. |
| `test:testsRequirement` | Object | `test:Test`/`test:TestSuite` → `requirement:Requirement`/`requirement:AcceptanceCriterion` | Requirement covered. |
| `test:testsInvariant` | Object | `test:Test`/`test:TestSuite` → `core:Invariant` | Invariant covered. |
| `test:testsContract` | Object | `test:Test`/`test:TestSuite` → `core:Contract` | Contract covered. |
| `test:testsProperty` | Object | `test:TestCase` → `core:Invariant`/`quality:QualityAttribute`/`contract:SchemaProperty` | Property checked. |
| `test:testsInteraction` | Object | `test:TestCase` → `interaction:InteractionPattern`/`interaction:Transition` | Interaction behavior checked. |
| `test:testsPolicy` | Object | `test:TestCase` → `auth:Policy` | Authorization policy under test. |
| `test:containsTest` | Object | `test:TestSuite` → `test:TestCase`/`test:Test` | Test membership. |
| `test:includesTest` | Object | `test:TestSuite` → `test:TestCase` | Alias for `containsTest`. |
| `test:verifiedBy` | Object | `core:KnowledgeObject` → `test:VerificationEvidence` | Evidence; subproperty of `core:verifiedBy`. |
| `test:hasResult` | Object | `test:TestRun`/`test:TestCase` → `test:TestResult` | Result. |
| `test:resultOf` | Object | `test:TestResult` → `test:TestCase`/`test:TestRun` | Test that produced result. |
| `test:resultStatus` | Object | `test:TestResult` → `test:ResultStatus` | Status. |
| `test:hasExpectedResult` | Datatype | `test:TestCase` → `xsd:string` | Expected outcome. |
| `test:hasActualResult` | Datatype | `test:TestResult` → `xsd:string` | Actual outcome. |
| `test:passed` | Datatype | `test:TestResult` → `xsd:boolean` | Passed flag. |
| `test:failed` | Datatype | `test:TestResult` → `xsd:boolean` | Failed flag. |
| `test:skipped` | Datatype | `test:TestResult` → `xsd:boolean` | Skipped flag. |
| `test:coverage` | Object | `test:TestCoverage`/`test:TestRun` → `test:TestCoverage`/`xsd:decimal` | Coverage measure. |
| `test:coverageTarget` | Object | `test:TestCoverage` → `code:Symbol`/`core:KnowledgeObject` | Covered target. |
| `test:coverageValue` | Datatype | `test:TestCoverage` → `xsd:decimal` | Coverage value. |
| `test:executionDuration` | Datatype | `test:TestRun`/`test:TestResult` → `xsd:duration` | Duration. |
| `test:environment` | Object | `test:TestRun` → `test:TestEnvironment` | Execution environment. |
| `test:artifactVersion` | Object | `test:VerificationEvidence`/`test:TestedConfiguration` → `core:Version` | Exact tested version. |
| `test:evidence` | Object | `test:TestResult`/`test:TestRun` → `test:VerificationEvidence` | Evidence produced. |
| `test:evidenceFor` | Object | `test:VerificationEvidence` → `core:KnowledgeObject` | Claim or artifact supported. |
| `test:testedConfiguration` | Object | `test:VerificationEvidence` → `test:TestedConfiguration` | Tested configuration. |
| `test:inputCondition` | Datatype | `test:VerificationEvidence` → `rdf:langString` | Input conditions. |
| `test:expectedBehavior` | Datatype | `test:VerificationEvidence` → `rdf:langString` | Expected behavior. |
| `test:actualOutcome` | Datatype | `test:VerificationEvidence` → `rdf:langString` | Actual outcome. |
| `test:timestamp` | Datatype | `test:TestRun`/`test:VerificationEvidence` → `xsd:dateTime` | Execution time. |
| `test:testImplementationVersion` | Object | `test:TestRun`/`test:VerificationEvidence` → `core:Version` | Version of test implementation. |
| `test:knownLimitation` | Datatype | `test:VerificationEvidence`/`test:TestSuite` → `rdf:langString` | Known limits of the evidence. |
| `test:usesData` | Object | `test:TestCase` → `test:TestData` | Test data. |
| `test:usesFixture` | Object | `test:TestCase` → `test:TestFixture` | Fixture. |
| `test:oracle` | Object | `test:TestCase` → `test:TestOracle` | Oracle. |
| `test:hasAssertion` | Object | `test:TestCase` → `test:Assertion` | Assertion. |
| `test:verifiesTest` | Object | `test:TestCase` → `test:TestSpecification` | Spec realized. |
| `test:snapshotOf` | Object | `test:VisualSnapshot` → `test:RenderedPage`/`ui:View` | Captured view. |
| `test:comparedToReference` | Object | `test:VisualSnapshot` → `test:ReferenceImage` | Reference. |
| `test:hasVisualDifference` | Object | `test:VisualSnapshot` → `test:VisualDifference` | Difference. |
| `test:hasViolation` | Object | `test:VisualRegressionTest`/`test:VisualDifference` → `test:LayoutViolation`/`test:TypographyViolation`/`test:ColorViolation` | Visual rule failure. |
| `test:replaysInteraction` | Object | `test:InteractionReplay` → `interaction:InteractionPattern`/`ui:View` | Replayed interaction. |

A verification claim is scoped to the exact artifact version and configuration tested. Module verification is not composition verification: a module can pass its own tests and fail when composed. Every composition needs its own integration and system-level evidence.

Test generation links: requirement → acceptance criteria; acceptance criteria → test specification; component contract → contract test; database invariant → integrity test; authorization policy → access-control test; UI interaction → state transition test; design rule → visual verification; real-time behavior → event delivery test.

---



## Testing expansion

### Additional classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `test:TestDouble` | `core:Artifact` | Stand-in for a real dependency in a test. |
| `test:Stub` | `test:TestDouble` | Double that returns fixed responses. |
| `test:Mock` | `test:TestDouble` | Double that verifies interactions. |
| `test:Fake` | `test:TestDouble` | Lightweight working implementation. |
| `test:Spy` | `test:TestDouble` | Double that records calls. |
| `test:CoverageKind` | `skos:Concept` | Line, branch, mutation, MC/DC, or path coverage. |
| `test:FlakyTestRecord` | `core:KnowledgeObject` | Record of a test with inconsistent results. |
| `test:QuarantineRule` | `core:Constraint` | Rule isolating a flaky test. |
| `test:TestSelectionRule` | `core:Specification` | Rule for choosing which tests to run. |
| `test:TestImpactAnalysis` | `core:KnowledgeObject` | Analysis of which tests are affected by a change. |
| `test:SimulationRun` | `test:TestRun` | Execution in a simulator or model environment. |
| `test:PropertyGenerator` | `core:Artifact` | Generator of inputs for property-based tests. |

### Additional properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `test:usesTestDouble` | Object | `test:TestCase` → `test:TestDouble` | Test double. |
| `test:doubleFor` | Object | `test:TestDouble` → `core:Interface`/`core:Artifact` | Real dependency replaced. |
| `test:doubleKind` | Object | `test:TestDouble` → `skos:Concept` | Stub, mock, fake, or spy. |
| `test:hasCoverageKind` | Object | `test:TestCoverage`/`test:TestRun` → `test:CoverageKind` | Coverage kind. |
| `test:hasFlakyRecord` | Object | `test:TestCase` → `test:FlakyTestRecord` | Flaky record. |
| `test:flakyRate` | Datatype | `test:FlakyTestRecord` → `xsd:decimal` | Observed flaky rate. |
| `test:quarantinedBy` | Object | `test:TestCase`/`test:FlakyTestRecord` → `test:QuarantineRule` | Quarantine rule. |
| `test:hasSelectionRule` | Object | `test:TestSuite`/`test:TestRun` → `test:TestSelectionRule` | Selection rule. |
| `test:selectsTest` | Object | `test:TestSelectionRule` → `test:TestCase` | Selected test. |
| `test:impactAnalyzes` | Object | `test:TestImpactAnalysis` → `core:Artifact`/`governance:ChangeImpact` | Analyzed change. |
| `test:impactedTest` | Object | `test:TestImpactAnalysis` → `test:TestCase`/`test:TestSuite` | Impacted test. |
| `test:simulationOf` | Object | `test:SimulationRun` → `core:Artifact`/`architecture:System` | Simulated target. |
| `test:generatedByProperty` | Object | `test:PropertyBasedTest`/`test:TestData` → `test:PropertyGenerator` | Input generator. |

Coverage kind individuals: `test:LineCoverage`, `test:BranchCoverage`, `test:MutationCoverage`, `test:MCDCCoverage`, `test:PathCoverage`.
