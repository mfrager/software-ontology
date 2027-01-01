## 27. Deployment and infrastructure (`deploy:`)

**Purpose:** Separate reusable component definitions from environment-specific deployment configuration.

### 27.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `deploy:Deployment` | `core:KnowledgeObject` | Deployment action or record. |
| `deploy:DeploymentPlan` | `core:Specification` | Planned deployment. |
| `deploy:DeploymentTarget` | `core:KnowledgeObject` | Target of deployment. |
| `deploy:Environment` | `core:KnowledgeObject` | Execution environment. |
| `deploy:EnvironmentVariable` | `core:Parameter` | Environment variable. |
| `deploy:ConfigurationProfile` | `core:KnowledgeObject` | Environment-specific configuration. |
| `deploy:InfrastructureResource` | `core:Artifact` | Infrastructure resource. |
| `deploy:Container` | `deploy:InfrastructureResource` | Running container. |
| `deploy:ContainerImage` | `deploy:ReleaseArtifact` | Container image. |
| `deploy:ServiceDeployment` | `deploy:Deployment` | Deployment of a service. |
| `deploy:Cluster` | `deploy:InfrastructureResource` | Node cluster. |
| `deploy:Node` | `deploy:InfrastructureResource` | Host node. |
| `deploy:Network` | `deploy:InfrastructureResource` | Network. |
| `deploy:LoadBalancer` | `deploy:InfrastructureResource` | Load balancer. |
| `deploy:Gateway` | `deploy:InfrastructureResource` | API or network gateway. |
| `deploy:Secret` | `core:KnowledgeObject` | Secret value reference, never the literal credential in a template. |
| `deploy:Certificate` | `core:KnowledgeObject` | Certificate. |
| `deploy:StorageVolume` | `deploy:InfrastructureResource` | Storage volume. |
| `deploy:DatabaseInstance` | `deploy:InfrastructureResource` | Database instance. |
| `deploy:CacheInstance` | `deploy:InfrastructureResource` | Cache instance. |
| `deploy:MessageBrokerInstance` | `deploy:InfrastructureResource` | Message broker instance. |
| `deploy:ScalingPolicy` | `core:Constraint` | Scaling rule. |
| `deploy:HealthCheck` | `core:KnowledgeObject` | Health check definition. |
| `deploy:ReadinessProbe` | `deploy:HealthCheck` | Readiness probe. |
| `deploy:LivenessProbe` | `deploy:HealthCheck` | Liveness probe. |
| `deploy:BackupPolicy` | `core:Constraint` | Backup rule. |
| `deploy:DisasterRecoveryPlan` | `core:Specification` | Recovery plan. |
| `deploy:RollbackPlan` | `core:Specification` | Rollback plan. |
| `deploy:Release` | `core:KnowledgeObject` | Release record. |
| `deploy:ReleaseArtifact` | `artifact:BinaryArtifact` | Released binary or package. |
| `deploy:DeploymentEvent` | `core:KnowledgeObject` | Event during deployment. |
| `deploy:BuildDefinition` | `core:Specification` | Build instructions. |
| `deploy:DeploymentConstraint` | `core:Constraint` | Deployment constraint. |

### 27.2 Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `deploy:deploysArtifact` | Object | `deploy:Deployment` → `core:Artifact`/`deploy:ReleaseArtifact` | Deployed artifact. |
| `deploy:deploysTo` | Object | `deploy:Deployment` → `deploy:Environment`/`deploy:DeploymentTarget` | Target. |
| `deploy:hasEnvironment` | Object | `deploy:Deployment`/`deploy:DeploymentPlan` → `deploy:Environment` | Environment. |
| `deploy:hasConfigurationProfile` | Object | `deploy:Deployment`/`core:Artifact` → `deploy:ConfigurationProfile` | Configuration. |
| `deploy:hasEnvironmentVariable` | Object | `deploy:ConfigurationProfile` → `deploy:EnvironmentVariable` | Variable. |
| `deploy:referencesSecret` | Object | `deploy:ConfigurationProfile`/`deploy:Deployment` → `deploy:Secret` | Secret reference. |
| `deploy:hasResource` | Object | `deploy:Environment`/`deploy:Deployment`/`deploy:Cluster` → `deploy:InfrastructureResource` | Resource. |
| `deploy:runsContainerImage` | Object | `deploy:Container`/`deploy:ServiceDeployment` → `deploy:ContainerImage` | Image. |
| `deploy:usesHealthCheck` | Object | `deploy:ServiceDeployment`/`deploy:Container` → `deploy:HealthCheck` | Health check. |
| `deploy:hasScalingPolicy` | Object | `deploy:ServiceDeployment` → `deploy:ScalingPolicy` | Scaling policy. |
| `deploy:hasBackupPolicy` | Object | `deploy:DatabaseInstance`/`deploy:StorageVolume` → `deploy:BackupPolicy` | Backup policy. |
| `deploy:hasRecoveryPlan` | Object | `architecture:System`/`deploy:Environment` → `deploy:DisasterRecoveryPlan` | Recovery plan. |
| `deploy:hasRollbackPlan` | Object | `deploy:Release`/`deploy:Deployment` → `deploy:RollbackPlan` | Rollback plan. |
| `deploy:containsRelease` | Object | `deploy:Release` → `deploy:ReleaseArtifact` | Release content. |
| `deploy:triggersDeploymentEvent` | Object | `deploy:Deployment` → `deploy:DeploymentEvent` | Event. |
| `deploy:replicas` | Datatype | `deploy:ServiceDeployment` → `xsd:integer` | Replica count. |
| `deploy:cpuRequest` | Datatype | `deploy:ServiceDeployment` → `xsd:string` | CPU request. |
| `deploy:memoryRequest` | Datatype | `deploy:ServiceDeployment` → `xsd:string` | Memory request. |
| `deploy:cpuLimit` | Datatype | `deploy:ServiceDeployment` → `xsd:string` | CPU limit. |
| `deploy:memoryLimit` | Datatype | `deploy:ServiceDeployment` → `xsd:string` | Memory limit. |
| `deploy:storageCapacity` | Datatype | `deploy:StorageVolume` → `xsd:string` | Capacity. |
| `deploy:networkPolicy` | Object | `deploy:Network`/`deploy:ServiceDeployment` → `security:SecurityPolicy`/`core:Constraint` | Network policy. |
| `deploy:availabilityZone` | Datatype | `deploy:Node`/`deploy:DeploymentTarget` → `xsd:string` | Zone. |
| `deploy:region` | Datatype | `deploy:Node`/`deploy:DeploymentTarget`/`deploy:Environment` → `xsd:string` | Region. |
| `deploy:environmentType` | Datatype | `deploy:Environment` → `xsd:string` | Development, test, staging, or production. |
| `deploy:scalingMinimum` | Datatype | `deploy:ScalingPolicy` → `xsd:integer` | Minimum instances. |
| `deploy:scalingMaximum` | Datatype | `deploy:ScalingPolicy` → `xsd:integer` | Maximum instances. |
| `deploy:healthCheckPath` | Datatype | `deploy:HealthCheck` → `xsd:string` | Probe path. |
| `deploy:startupOrder` | Datatype | `deploy:DeploymentPlan`/`deploy:ServiceDeployment` → `xsd:integer` | Startup order. |

Keep credentials out of templates. Use `deploy:Secret` references only.

---



## Deployment and operations expansion

### Additional classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `deploy:Backup` | `core:KnowledgeObject` | Backup job or backup set. |
| `deploy:RestorePoint` | `core:KnowledgeObject` | Point from which data or a system can be restored. |
| `deploy:RecoveryObjective` | `core:KnowledgeObject` | Recovery time objective (RTO) or recovery point objective (RPO). |
| `deploy:Replication` | `core:KnowledgeObject` | Replication between stores or sites. |
| `deploy:FailoverPlan` | `core:Specification` | Planned failover to a secondary target. |
| `deploy:MaintenanceWindow` | `core:KnowledgeObject` | Approved time window for maintenance. |
| `deploy:PromotionPath` | `core:KnowledgeObject` | Ordered environments for artifact promotion. |
| `deploy:DeploymentPipeline` | `core:Specification` | Delivery pipeline from build to environment. |

### Additional properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `deploy:hasBackup` | Object | `deploy:DatabaseInstance`/`deploy:StorageVolume` → `deploy:Backup` | Backup. |
| `deploy:producesRestorePoint` | Object | `deploy:Backup` → `deploy:RestorePoint` | Restore point. |
| `deploy:restoresFrom` | Object | `deploy:DatabaseInstance`/`deploy:StorageVolume` → `deploy:RestorePoint` | Restore source. |
| `deploy:hasRecoveryObjective` | Object | `core:Artifact`/`deploy:Environment`/`runtime:RuntimeService` → `deploy:RecoveryObjective` | RTO or RPO. |
| `deploy:objectiveType` | Datatype | `deploy:RecoveryObjective` → `xsd:string` | `RTO` or `RPO`. |
| `deploy:objectiveValue` | Datatype | `deploy:RecoveryObjective` → `xsd:duration` | Target duration. |
| `deploy:replicatesTo` | Object | `deploy:Replication` → `deploy:DeploymentTarget`/`deploy:Environment`/`data:DataStore` | Replication target. |
| `deploy:replicationSource` | Object | `deploy:Replication` → `deploy:DeploymentTarget`/`data:DataStore` | Replication source. |
| `deploy:hasFailoverPlan` | Object | `deploy:Environment`/`runtime:RuntimeService` → `deploy:FailoverPlan` | Failover plan. |
| `deploy:failoverTo` | Object | `deploy:FailoverPlan` → `deploy:DeploymentTarget`/`deploy:Environment` | Failover target. |
| `deploy:hasMaintenanceWindow` | Object | `deploy:Deployment`/`deploy:Environment`/`runtime:RuntimeService` → `deploy:MaintenanceWindow` | Maintenance window. |
| `deploy:maintenanceStart` | Datatype | `deploy:MaintenanceWindow` → `xsd:dateTime` | Start time. |
| `deploy:maintenanceEnd` | Datatype | `deploy:MaintenanceWindow` → `xsd:dateTime` | End time. |
| `deploy:hasPromotionPath` | Object | `deploy:DeploymentPipeline`/`deploy:Release` → `deploy:PromotionPath` | Promotion path. |
| `deploy:promotionStage` | Object | `deploy:PromotionPath` → `deploy:Environment` | Ordered environment. |
