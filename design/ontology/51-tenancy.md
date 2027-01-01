# Multi-tenancy (`tenancy:`)

**Purpose:** Model tenants, isolation, quotas, regional placement, cross-tenant access, and tenant lifecycle.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `tenancy:Tenant` | `core:KnowledgeObject` | Customer or organization boundary. |
| `tenancy:TenantPlan` | `core:KnowledgeObject` | Plan assigned to a tenant. |
| `tenancy:IsolationModel` | `skos:Concept` | Shared database, schema per tenant, database per tenant, or silo. |
| `tenancy:TenantRegion` | `geo:ResidencyZone` | Region where tenant data is stored. |
| `tenancy:TenantQuota` | `core:Constraint` | Limit on resources or records for a tenant. |
| `tenancy:TenantAdmin` | `auth:Principal` | Administrator of a tenant. |
| `tenancy:CrossTenantAccess` | `auth:Grant` | Explicit access from one tenant to another. |
| `tenancy:TenantMigration` | `core:KnowledgeObject` | Move of a tenant to another region or deployment. |
| `tenancy:NoisyNeighborPolicy` | `core:Constraint` | Policy that limits shared-resource interference. |
| `tenancy:TenantLifecycle` | `governance:LifecycleState`/`core:KnowledgeObject` | Tenant lifecycle. |
| `tenancy:TenantConfiguration` | `core:KnowledgeObject` | Tenant-specific configuration. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `tenancy:belongsToTenant` | Object | `core:KnowledgeObject`/`data:Entity`/`auth:Principal` → `tenancy:Tenant` | Tenant ownership. |
| `tenancy:isolatedBy` | Object | `tenancy:Tenant`/`data:DatabaseSchema`/`core:Artifact` → `tenancy:IsolationModel` | Isolation model. |
| `tenancy:usesTenantQuota` | Object | `tenancy:Tenant` → `tenancy:TenantQuota` | Tenant quota. |
| `tenancy:tenantAdminOf` | Object | `tenancy:TenantAdmin` → `tenancy:Tenant` | Administered tenant. |
| `tenancy:crossTenantGrant` | Object | `tenancy:CrossTenantAccess` → `tenancy:Tenant`/`auth:Resource` | Granted cross-tenant access. |
| `tenancy:migratesTenant` | Object | `tenancy:TenantMigration` → `tenancy:Tenant` | Migrated tenant. |
| `tenancy:fromTenantRegion` | Object | `tenancy:TenantMigration` → `tenancy:TenantRegion` | Source region. |
| `tenancy:toTenantRegion` | Object | `tenancy:TenantMigration` → `tenancy:TenantRegion` | Target region. |
| `tenancy:hasTenantPlan` | Object | `tenancy:Tenant` → `tenancy:TenantPlan` | Tenant plan. |
| `tenancy:hasTenantConfiguration` | Object | `tenancy:Tenant` → `tenancy:TenantConfiguration` | Configuration. |
| `tenancy:locatedInRegion` | Object | `tenancy:Tenant`/`tenancy:TenantConfiguration` → `tenancy:TenantRegion` | Data region. |
| `tenancy:hasNoisyNeighborPolicy` | Object | `tenancy:Tenant`/`core:Artifact` → `tenancy:NoisyNeighborPolicy` | Policy. |
| `tenancy:quotaLimit` | Datatype | `tenancy:TenantQuota` → `xsd:decimal` | Quota value. |
| `tenancy:quotaResource` | Object | `tenancy:TenantQuota` → `core:Capability`/`deploy:InfrastructureResource` | Limited resource. |
| `tenancy:hasCrossTenantAccess` | Object | `tenancy:Tenant` → `tenancy:CrossTenantAccess` | Cross-tenant grant. |
