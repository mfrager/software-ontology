## 46. Integrated example

The following shows the intended connected graph. It is illustrative and uses the canonical prefixes.

```turtle
@prefix core: <https://schema.example.org/se/core#> .
@prefix recipe: <https://schema.example.org/se/composition#> .
@prefix data: <https://schema.example.org/se/data#> .
@prefix auth: <https://schema.example.org/se/auth#> .
@prefix bi: <https://schema.example.org/se/bi#> .
@prefix ui: <https://schema.example.org/se/ui#> .
@prefix req: <https://schema.example.org/se/requirement#> .
@prefix test: <https://schema.example.org/se/test#> .
@prefix crm: <https://schema.example.org/crm#> .

crm:ContactManagement
    a recipe:CompositionRecipe ;
    recipe:requires crm:ContactDomainModel ;
    recipe:requires crm:ContactPersistenceModule ;
    recipe:requires crm:ContactAuthorizationPolicy ;
    recipe:requires crm:ContactCollectionTemplate ;
    recipe:requires crm:ContactDetailTemplate ;
    recipe:requires crm:ContactActivityTemplate ;
    recipe:requires crm:ContactReportingModel ;
    core:hasConstraint crm:TenantIsolationRequirement ;
    recipe:requiresVerification crm:ContactIntegrationSuite .

crm:ContactDomainModel
    a data:DomainModel ;
    data:containsEntity crm:Contact, crm:Account ;
    data:containsRelationship crm:ContactAccount .

crm:Contact
    a data:Entity ;
    data:hasAttribute crm:ContactName, crm:ContactEmail ;
    data:hasRelationship crm:ContactAccount .

crm:ContactAuthorizationPolicy
    a auth:Policy ;
    auth:appliesTo crm:Contact ;
    auth:requiresCondition crm:SameTenant .

crm:ContactCollectionTemplate
    a ui:CollectionView, ui:ViewTemplate ;
    ui:representsEntity crm:Contact ;
    ui:usesQuery crm:ContactSearchQuery ;
    ui:usesLayout ui:DataTableLayout ;
    ui:hasInteraction interaction:Search, interaction:Filter, interaction:BulkSelection .

crm:ContactDetailTemplate
    a ui:DetailView, ui:ViewTemplate ;
    ui:representsEntity crm:Contact ;
    ui:hasSection crm:ContactIdentitySection,
                   crm:ContactRelationshipsSection,
                   crm:ContactActivitySection .

crm:ContactActivityTemplate
    a ui:ActivityView ;
    ui:representsEntity crm:Contact ;
    ui:subscribesTo crm:ContactUpdated, crm:ContactActivityCreated .

crm:ContactReportingModel
    a bi:SemanticModel ;
    bi:containsMetric crm:ContactCount ;
    bi:containsDimension crm:ContactOwner, crm:ContactAccount .

crm:ContactIntegrationSuite
    a test:TestSuite ;
    test:testsArtifact crm:ContactManagement ;
    test:includesTest crm:ContactPersistenceTest,
                      crm:ContactAccessTest,
                      crm:ContactCollectionTest,
                      crm:ContactActivityTest .

crm:TenantIsolationRequirement
    a req:SecurityRequirement ;
    req:mandatory true ;
    req:priority req:Critical ;
    req:verificationMethod test:NegativeAuthorizationTest ;
    req:appliesTo crm:Opportunity .
```

The important property is traversal from the recipe to every required engineering artifact and verification obligation.

---

