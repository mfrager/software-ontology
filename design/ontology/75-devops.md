# DevOps and delivery engineering (`devops:`)

**Purpose:** Model build, CI/CD pipelines, quality gates, infrastructure as code, GitOps, configuration as code, change requests, release trains, and drift detection. Deployment targets and runtime resources stay in `deploy:` and `runtime:`.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `devops:Pipeline` | `core:Specification` | Automated build, test, and delivery pipeline. |
| `devops:PipelineRun` | `test:TestRun`/`core:KnowledgeObject` | Execution of a pipeline. |
| `devops:PipelineStage` | `core:KnowledgeObject` | Ordered group of jobs in a pipeline. |
| `devops:PipelineJob` | `core:KnowledgeObject` | Unit of work in a stage. |
| `devops:PipelineStep` | `core:KnowledgeObject` | Command or action in a job. |
| `devops:PipelineTrigger` | `core:KnowledgeObject` | Trigger that starts a pipeline. |
| `devops:PipelineVariable` | `core:Parameter` | Pipeline input or environment value. |
| `devops:QualityGate` | `core:Constraint` | Condition that must pass before progress. |
| `devops:Build` | `core:KnowledgeObject` | Build operation or result. |
| `devops:SpecBuild` | `devops:Build` | Build of a design specification from project ontology instances. |
| `devops:BuildArtifact` | `deploy:ReleaseArtifact` | Artifact produced by a build. |
| `devops:BuildEnvironment` | `deploy:Environment` | Environment where a build runs. |
| `devops:BuildCache` | `core:KnowledgeObject` | Cached build inputs or outputs. |
| `devops:BuildRunner` | `core:Artifact` | Agent or runner that executes jobs. |
| `devops:SourceCheckout` | `core:KnowledgeObject` | Checkout of source revision for a run. |
| `devops:TestStage` | `devops:PipelineStage` | Stage that runs tests. |
| `devops:DeploymentStage` | `devops:PipelineStage` | Stage that deploys or promotes. |
| `devops:EnvironmentPromotion` | `core:KnowledgeObject` | Promotion of an artifact between environments. |
| `devops:IaCModule` | `core:Template` | Reusable infrastructure-as-code module. |
| `devops:IaCTemplate` | `core:Template` | Infrastructure template for a stack. |
| `devops:IaCState` | `core:KnowledgeObject` | Recorded state of managed infrastructure. |
| `devops:IaCPlan` | `core:Specification` | Planned infrastructure changes. |
| `devops:IaCStack` | `core:Artifact` | Deployed set of managed resources. |
| `devops:GitOpsSync` | `core:KnowledgeObject` | Synchronization of desired state from Git. |
| `devops:ConfigAsCode` | `core:Specification` | System or deployment configuration stored as code. |
| `devops:SecretReference` | `core:KnowledgeObject` | Reference to a secret, not the secret value. |
| `devops:ReleaseTrain` | `core:KnowledgeObject` | Scheduled set of releases. |
| `devops:ChangeRequest` | `core:KnowledgeObject` | Request to change code, configuration, or infrastructure. |
| `devops:RollbackAction` | `core:KnowledgeObject` | Action that reverses a deployment or change. |
| `devops:DriftDetection` | `core:KnowledgeObject` | Check for difference between desired and actual state. |
| `devops:DriftFinding` | `core:KnowledgeObject` | Difference found by drift detection. |
| `devops:PipelinePolicy` | `core:Constraint` | Rule applied to pipeline runs. |
| `devops:ArtifactPromotion` | `core:KnowledgeObject` | Promotion record for a build artifact. |
| `devops:CommitStatus` | `core:KnowledgeObject` | Status of a check on a commit or pull request. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `devops:hasStage` | Object | `devops:Pipeline` → `devops:PipelineStage` | Pipeline stage. |
| `devops:hasJob` | Object | `devops:PipelineStage` → `devops:PipelineJob` | Stage job. |
| `devops:hasStep` | Object | `devops:PipelineJob` → `devops:PipelineStep` | Job step. |
| `devops:hasTrigger` | Object | `devops:Pipeline` → `devops:PipelineTrigger` | Pipeline trigger. |
| `devops:triggeredByCommit` | Object | `devops:PipelineTrigger`/`devops:PipelineRun` → `code:Commit` | Source commit. |
| `devops:triggeredByPullRequest` | Object | `devops:PipelineTrigger`/`devops:PipelineRun` → `code:PullRequest` | Pull request. |
| `devops:triggeredBySchedule` | Datatype | `devops:PipelineTrigger` → `xsd:string` | Schedule expression. |
| `devops:hasVariable` | Object | `devops:Pipeline`/`devops:PipelineRun` → `devops:PipelineVariable` | Variable. |
| `devops:hasQualityGate` | Object | `devops:Pipeline`/`devops:PipelineStage` → `devops:QualityGate` | Quality gate. |
| `devops:gateCondition` | Object | `devops:QualityGate` → `core:Constraint`/`test:TestSuite` | Gate condition. |
| `devops:runsPipeline` | Object | `devops:PipelineRun` → `devops:Pipeline` | Pipeline run. |
| `devops:producedArtifact` | Object | `devops:Build`/`devops:PipelineRun` → `devops:BuildArtifact` | Produced artifact. |
| `devops:usesBuildEnvironment` | Object | `devops:Build`/`devops:PipelineRun` → `devops:BuildEnvironment` | Build environment. |
| `devops:usesBuildCache` | Object | `devops:Build`/`devops:PipelineJob` → `devops:BuildCache` | Build cache. |
| `devops:runsOnRunner` | Object | `devops:PipelineJob`/`devops:Build` → `devops:BuildRunner` | Runner. |
| `devops:checksOutSource` | Object | `devops:PipelineRun`/`devops:Build` → `devops:SourceCheckout`/`code:Repository` | Source checkout. |
| `devops:hasTestStage` | Object | `devops:Pipeline` → `devops:TestStage` | Test stage. |
| `devops:hasDeploymentStage` | Object | `devops:Pipeline` → `devops:DeploymentStage` | Deployment stage. |
| `devops:promotesArtifact` | Object | `devops:EnvironmentPromotion`/`devops:ArtifactPromotion` → `devops:BuildArtifact`/`deploy:ReleaseArtifact` | Promoted artifact. |
| `devops:fromEnvironment` | Object | `devops:EnvironmentPromotion` → `deploy:Environment` | Source environment. |
| `devops:toEnvironment` | Object | `devops:EnvironmentPromotion` → `deploy:Environment` | Target environment. |
| `devops:usesIaCModule` | Object | `devops:IaCTemplate`/`devops:IaCStack` → `devops:IaCModule` | IaC module. |
| `devops:hasIaCPlan` | Object | `devops:IaCStack`/`devops:PipelineRun` → `devops:IaCPlan` | IaC plan. |
| `devops:hasIaCState` | Object | `devops:IaCStack` → `devops:IaCState` | IaC state. |
| `devops:planAppliesTo` | Object | `devops:IaCPlan` → `deploy:InfrastructureResource`/`deploy:Environment`/`devops:IaCStack` | Planned change target. |
| `devops:managedByStack` | Object | `deploy:InfrastructureResource` → `devops:IaCStack` | Managing stack. |
| `devops:syncsRepository` | Object | `devops:GitOpsSync` → `code:Repository`/`deploy:DeploymentTarget` | Synced repository or target. |
| `devops:usesConfigAsCode` | Object | `devops:Pipeline`/`deploy:Deployment`/`runtime:RuntimeService` → `devops:ConfigAsCode` | Configuration as code. |
| `devops:referencesSecret` | Object | `devops:PipelineJob`/`devops:ConfigAsCode`/`deploy:Deployment` → `devops:SecretReference`/`deploy:Secret` | Secret reference. |
| `devops:hasReleaseTrain` | Object | `delivery:Project`/`governance:Library` → `devops:ReleaseTrain` | Release train. |
| `devops:containsRelease` | Object | `devops:ReleaseTrain` → `deploy:Release`/`devops:BuildArtifact` | Released artifact. |
| `devops:hasChangeRequest` | Object | `core:Artifact`/`delivery:WorkItem`/`governance:ChangeProposal` → `devops:ChangeRequest` | Change request. |
| `devops:changeTargets` | Object | `devops:ChangeRequest` → `core:Artifact`/`deploy:Environment`/`devops:IaCStack` | Change target. |
| `devops:hasRollbackAction` | Object | `devops:ChangeRequest`/`deploy:Deployment`/`deploy:Release` → `devops:RollbackAction` | Rollback action. |
| `devops:hasDriftDetection` | Object | `devops:IaCStack`/`deploy:Environment`/`runtime:RuntimeService` → `devops:DriftDetection` | Drift check. |
| `devops:detectedDrift` | Object | `devops:DriftDetection` → `devops:DriftFinding` | Drift finding. |
| `devops:driftResource` | Object | `devops:DriftFinding` → `deploy:InfrastructureResource`/`core:Artifact` | Drifted resource. |
| `devops:hasPipelinePolicy` | Object | `devops:Pipeline` → `devops:PipelinePolicy` | Pipeline policy. |
| `devops:hasCommitStatus` | Object | `code:Commit`/`code:PullRequest` → `devops:CommitStatus` | Commit status. |
| `devops:pipelineRunStatus` | Datatype | `devops:PipelineRun` → `xsd:string` | Queued, running, passed, failed, or canceled. |
| `devops:stageOrder` | Datatype | `devops:PipelineStage` → `xsd:integer` | Stage order. |
| `devops:hasSpecBuild` | Object | `delivery:Project` → `devops:SpecBuild` | Specification build configuration. |
| `devops:buildToolchain` | Datatype | `devops:SpecBuild` → `xsd:string` | Toolchain used to build the specification. |
| `devops:buildCommand` | Datatype | `devops:SpecBuild` → `xsd:string` | Build command; repeatable for an ordered list. |
| `devops:buildOutputPath` | Datatype | `devops:SpecBuild` → `xsd:string` | Build output path relative to the project directory. |
| `devops:jobNeedsJob` | Object | `devops:PipelineJob` → `devops:PipelineJob` | Job dependency. |
