# Communication and notification delivery (`comm:`)

**Purpose:** Model message templates, email, SMS, push, sender identities, delivery receipts, preferences, and quiet hours.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `comm:MessageTemplate` | `core:Template` | Reusable message content. |
| `comm:EmailMessage` | `event:Notification` | Email message. |
| `comm:SmsMessage` | `event:Notification` | SMS message. |
| `comm:PushNotification` | `event:Notification` | Push notification. |
| `comm:SenderIdentity` | `core:KnowledgeObject` | Verified sender name and address. |
| `comm:DeliveryReceipt` | `core:KnowledgeObject` | Record of message delivery. |
| `comm:Bounce` | `core:KnowledgeObject` | Failed delivery notice. |
| `comm:NotificationPreference` | `core:KnowledgeObject` | User preference for channels and frequency. |
| `comm:Digest` | `event:Notification` | Grouped periodic notification. |
| `comm:QuietHours` | `time:Interval` | Time when non-urgent messages are held. |
| `comm:TemplateVariable` | `contract:SchemaProperty` | Variable inserted into a template. |
| `comm:ProviderConnection` | `core:KnowledgeObject` | Connection to an email or SMS provider. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `comm:usesTemplate` | Object | `event:NotificationRule`/`comm:EmailMessage`/`comm:SmsMessage`/`comm:PushNotification` → `comm:MessageTemplate` | Template used. |
| `comm:hasVariable` | Object | `comm:MessageTemplate` → `comm:TemplateVariable` | Template variable. |
| `comm:sentFrom` | Object | `comm:EmailMessage`/`comm:SmsMessage` → `comm:SenderIdentity` | Sender identity. |
| `comm:sentTo` | Object | `comm:EmailMessage`/`comm:SmsMessage`/`comm:PushNotification` → `auth:Principal`/`domain:BusinessActor` | Recipient. |
| `comm:hasDeliveryReceipt` | Object | `event:Notification` → `comm:DeliveryReceipt` | Delivery receipt. |
| `comm:deliveryStatus` | Datatype | `comm:DeliveryReceipt` → `xsd:string` | Delivered, failed, queued, or read. |
| `comm:hasBounce` | Object | `comm:EmailMessage` → `comm:Bounce` | Bounce record. |
| `comm:hasNotificationPreference` | Object | `auth:Principal` → `comm:NotificationPreference` | Preference. |
| `comm:preferredChannel` | Object | `comm:NotificationPreference` → `event:DeliveryChannel` | Preferred channel. |
| `comm:hasQuietHours` | Object | `comm:NotificationPreference` → `comm:QuietHours` | Quiet hours. |
| `comm:hasDigest` | Object | `event:NotificationRule` → `comm:Digest` | Digest definition. |
| `comm:usesProviderConnection` | Object | `comm:EmailMessage`/`comm:SmsMessage`/`comm:PushNotification` → `comm:ProviderConnection` | Provider connection. |
| `comm:templateSubject` | Datatype | `comm:MessageTemplate` → `xsd:string` | Message subject. |
| `comm:templateBody` | Datatype | `comm:MessageTemplate` → `xsd:string` | Message body. |
