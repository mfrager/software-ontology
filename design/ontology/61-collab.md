# Collaboration (`collab:`)

**Purpose:** Model comments, threads, mentions, reactions, sharing, presence, subscriptions, and activity feeds.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `collab:Comment` | `core:KnowledgeObject` | User comment on an object. |
| `collab:Thread` | `core:KnowledgeObject` | Ordered comment thread. |
| `collab:Mention` | `core:KnowledgeObject` | Reference to a user in content. |
| `collab:Reaction` | `core:KnowledgeObject` | Emoji or signal response to content. |
| `collab:ShareLink` | `core:KnowledgeObject` | Shareable URL with optional access rules. |
| `collab:Presence` | `core:KnowledgeObject` | Presence state of a user in a view. |
| `collab:Subscription` | `core:KnowledgeObject` | Follow subscription for an object or feed. |
| `collab:ActivityFeed` | `ui:View` | Feed of activity records. |
| `collab:Cursor` | `core:KnowledgeObject` | Live pointer position of a collaborator. |
| `collab:SharePermission` | `auth:Policy` | Access rule for a share link. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `collab:commentOn` | Object | `collab:Comment` → `core:KnowledgeObject` | Commented object. |
| `collab:authoredBy` | Object | `collab:Comment` → `auth:Principal` | Author. |
| `collab:inThread` | Object | `collab:Comment` → `collab:Thread` | Thread membership. |
| `collab:hasComment` | Object | `collab:Thread`/`core:KnowledgeObject` → `collab:Comment` | Comment. |
| `collab:mentions` | Object | `collab:Comment`/`collab:Mention` → `auth:Principal` | Mentioned principal. |
| `collab:hasReaction` | Object | `collab:Comment`/`core:KnowledgeObject` → `collab:Reaction` | Reaction. |
| `collab:reactsTo` | Object | `collab:Reaction` → `core:KnowledgeObject` | Reacted object. |
| `collab:sharedVia` | Object | `core:KnowledgeObject` → `collab:ShareLink` | Share link. |
| `collab:sharePermission` | Object | `collab:ShareLink` → `collab:SharePermission` | Share permission. |
| `collab:hasPresence` | Object | `ui:View`/`collab:ActivityFeed` → `collab:Presence` | Presence state. |
| `collab:presenceUser` | Object | `collab:Presence` → `auth:Principal` | Present user. |
| `collab:presenceState` | Datatype | `collab:Presence` → `xsd:string` | Online, away, busy, or offline. |
| `collab:follows` | Object | `collab:Subscription` → `core:KnowledgeObject` | Followed object. |
| `collab:subscribedBy` | Object | `collab:Subscription` → `auth:Principal` | Subscriber. |
| `collab:hasFeed` | Object | `ui:View`/`collab:Subscription` → `collab:ActivityFeed` | Activity feed. |
| `collab:hasCursor` | Object | `collab:Presence`/`ui:View` → `collab:Cursor` | Live cursor. |
