## 18. APIs and integration (`api:`)

**Purpose:** Describe synchronous and asynchronous service contracts and align them with OpenAPI and AsyncAPI.

### 18.1 Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `api:API` | `contract:Contract` | Complete interface surface. |
| `api:APIService` | `core:Artifact` | Service exposing an API. |
| `api:APIResource` | `core:KnowledgeObject` | Resource exposed by an API. |
| `api:Endpoint` | `core:KnowledgeObject` | Addressable endpoint. |
| `api:Operation` | `contract:Contract` | Operation with request, response, and behavior. |
| `api:HTTPMethod` | `skos:Concept` | GET, POST, PUT, PATCH, DELETE, and others. |
| `api:Request` | `contract:DataContract` | Request shape. |
| `api:Response` | `contract:DataContract` | Response shape. |
| `api:Parameter` | `core:Parameter` | API parameter. |
| `api:Header` | `core:Parameter` | Header parameter. |
| `api:PathParameter` | `api:Parameter` | Path parameter. |
| `api:QueryParameter` | `api:Parameter` | Query parameter. |
| `api:Payload` | `contract:DataContract` | Body or message payload. |
| `api:Schema` | `contract:Schema` | API schema. |
| `api:SchemaProperty` | `contract:SchemaProperty` | API schema property. |
| `api:AuthenticationScheme` | `core:KnowledgeObject` | Authentication mechanism. |
| `api:APIError` | `contract:ErrorContract` | API error definition. |
| `api:ErrorCode` | `core:KnowledgeObject` | Error code. |
| `api:RateLimitPolicy` | `core:Constraint` | Rate limit. |
| `api:VersionPolicy` | `core:Constraint` | Versioning policy. |
| `api:Webhook` | `api:Callback` | Outbound callback. |
| `api:Callback` | `core:KnowledgeObject` | Callback definition. |
| `api:MessageChannel` | `core:KnowledgeObject` | Asynchronous channel. |
| `api:Message` | `contract:DataContract` | Message shape. |
| `api:MessageSchema` | `contract:Schema` | Message schema. |
| `api:ExternalIntegration` | `core:KnowledgeObject` | Integration with external system. |
| `api:IntegrationAdapter` | `artifact:AdapterArtifact` | Adapter for integration. |
| `api:OpenAPIDescription` | `core:KnowledgeObject` | Linked OpenAPI document. |
| `api:AsyncAPIDescription` | `core:KnowledgeObject` | Linked AsyncAPI document. |
| `api:SchemaCompatibility` | `core:KnowledgeObject` | Compatibility classification of schema change. |

### 18.2 Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `api:hasEndpoint` | Object | `api:API`/`api:APIService` → `api:Endpoint` | Endpoint membership. |
| `api:hasOperation` | Object | `api:Endpoint`/`api:APIResource` → `api:Operation` | Operation. |
| `api:hasResource` | Object | `api:API` → `api:APIResource` | Resource. |
| `api:hasRequest` | Object | `api:Operation` → `api:Request`/`contract:DataContract` | Request. |
| `api:hasResponse` | Object | `api:Operation` → `api:Response`/`contract:DataContract` | Response. |
| `api:hasPayload` | Object | `api:Message`/`api:Operation` → `api:Payload` | Payload. |
| `api:hasParameter` | Object | `api:Operation`/`api:Endpoint` → `api:Parameter` | Parameter. |
| `api:hasHeader` | Object | `api:Operation` → `api:Header` | Header. |
| `api:hasError` | Object | `api:Operation`/`api:API` → `api:APIError` | Error. |
| `api:hasErrorCode` | Object | `api:APIError` → `api:ErrorCode` | Code. |
| `api:hasRateLimit` | Object | `api:API`/`api:Operation` → `api:RateLimitPolicy` | Rate limit. |
| `api:hasVersionPolicy` | Object | `api:API` → `api:VersionPolicy` | Version policy. |
| `api:usesAuthentication` | Object | `api:API`/`api:Operation` → `api:AuthenticationScheme` | Authentication. |
| `api:usesAuthorization` | Object | `api:API`/`api:Operation` → `auth:Policy` | Authorization. |
| `api:producesMessage` | Object | `api:APIService`/`event:EventProducer` → `api:Message` | Message produced. |
| `api:consumesMessage` | Object | `api:APIService`/`event:EventConsumer` → `api:Message` | Message consumed. |
| `api:hasWebhook` | Object | `api:API` → `api:Webhook` | Webhook. |
| `api:callsExternal` | Object | `api:Operation`/`api:APIService` → `api:ExternalIntegration` | External call. |
| `api:describedByOpenAPI` | Object | `api:API`/`api:Operation` → `api:OpenAPIDescription` | OpenAPI link. |
| `api:describedByAsyncAPI` | Object | `api:API`/`event:EventType` → `api:AsyncAPIDescription` | AsyncAPI link. |
| `api:hasSchemaCompatibility` | Object | `api:Operation`/`api:MessageSchema` → `api:SchemaCompatibility` | Compatibility result. |
| `api:path` | Datatype | `api:Endpoint` → `xsd:string` | URL path. |
| `api:method` | Object | `api:Endpoint` → `api:HTTPMethod` | HTTP method. |
| `api:httpMethod` | Datatype | `api:Endpoint` → `xsd:string` | HTTP method as text, such as GET or POST. |
| `api:operationId` | Datatype | `api:Operation` → `xsd:string` | Operation identifier. |
| `api:statusCode` | Datatype | `api:Response` → `xsd:integer` | HTTP status. |
| `api:timeout` | Datatype | `api:Operation` → `xsd:duration` | Timeout. |
| `api:retryPolicy` | Object | `api:Operation`/`api:ExternalIntegration` → `event:RetryPolicy` | Retry policy. |
| `api:idempotency` | Object | `api:Operation` → `xsd:string`/`core:KnowledgeObject` | Idempotency key or contract. |
| `api:pagination` | Datatype | `api:Operation` → `rdf:langString` | Pagination behavior. |
| `api:deprecation` | Object | `api:API`/`api:Operation` → `core:Version`/`core:KnowledgeObject` | Deprecation notice. |

Schema evolution individuals: `api:BackwardCompatible`, `api:ForwardCompatible`, `api:FullyCompatible`, `api:BreakingChange`, `api:DeprecatedField`, `api:AddedOptionalField`, `api:RemovedField`, `api:RenamedField`.

---

