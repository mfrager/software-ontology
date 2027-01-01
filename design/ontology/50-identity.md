# Identity and authentication (`identity:`)

**Purpose:** Model identity providers, accounts, credentials, sessions, tokens, and authentication events.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `identity:IdentityProvider` | `core:Artifact` | System that creates and verifies identities. |
| `identity:Subject` | `auth:Principal` | Unique identity subject. |
| `identity:UserAccount` | `identity:Subject` | Human user account. |
| `identity:ServiceAccount` | `identity:Subject` | Non-human service account. |
| `identity:Credential` | `core:KnowledgeObject` | Secret or proof used to authenticate. |
| `identity:Session` | `core:KnowledgeObject` | Authenticated session. |
| `identity:AccessToken` | `core:KnowledgeObject` | Token that grants access to an API or resource. |
| `identity:RefreshToken` | `core:KnowledgeObject` | Token used to obtain new access tokens. |
| `identity:AuthFactor` | `core:KnowledgeObject` | Knowledge, possession, or biometric factor. |
| `identity:MFAEnrollment` | `core:KnowledgeObject` | Enrollment of a second factor. |
| `identity:Federation` | `core:KnowledgeObject` | Trust relationship between identity providers. |
| `identity:SSOConnection` | `identity:Federation` | Single sign-on connection. |
| `identity:RecoveryMethod` | `core:KnowledgeObject` | Method to recover account access. |
| `identity:IdentityLink` | `core:KnowledgeObject` | Link between local and external identities. |
| `identity:PasswordPolicy` | `core:Constraint` | Password strength and expiry rules. |
| `identity:AuthenticationEvent` | `core:KnowledgeObject` | Record of an authentication attempt or success. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `identity:authenticatesAs` | Object | `identity:Credential`/`identity:Session` → `identity:Subject` | Authenticated subject. |
| `identity:federatesWith` | Object | `identity:IdentityProvider`/`identity:Subject` → `identity:IdentityProvider`/`identity:Federation` | Federation partner. |
| `identity:hasSession` | Object | `identity:Subject` → `identity:Session` | Active session. |
| `identity:issuedToken` | Object | `identity:Session`/`identity:IdentityProvider` → `identity:AccessToken`/`identity:RefreshToken` | Issued token. |
| `identity:enrolledFactor` | Object | `identity:Subject`/`identity:UserAccount` → `identity:AuthFactor`/`identity:MFAEnrollment` | Enrolled factor. |
| `identity:linkedIdentity` | Object | `identity:IdentityLink` → `identity:Subject` | Linked subject. |
| `identity:authenticatedBy` | Object | `identity:AuthenticationEvent`/`identity:Session` → `identity:IdentityProvider`/`identity:AuthFactor` | Authenticator. |
| `identity:hasCredential` | Object | `identity:Subject` → `identity:Credential` | Credential. |
| `identity:usesPasswordPolicy` | Object | `identity:UserAccount`/`identity:IdentityProvider` → `identity:PasswordPolicy` | Password policy. |
| `identity:hasRecoveryMethod` | Object | `identity:UserAccount` → `identity:RecoveryMethod` | Recovery method. |
| `identity:hasSSOConnection` | Object | `identity:IdentityProvider`/`domain:BusinessDomain` → `identity:SSOConnection` | SSO connection. |
| `identity:sessionExpiresAt` | Datatype | `identity:Session`/`identity:AccessToken` → `xsd:dateTime` | Expiry time. |
| `identity:authEventTime` | Datatype | `identity:AuthenticationEvent` → `xsd:dateTime` | Event time. |
| `identity:authResult` | Datatype | `identity:AuthenticationEvent` → `xsd:string` | Success or failure. |
