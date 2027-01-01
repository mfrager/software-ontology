# Time (`time:`)

**Purpose:** Provide shared time concepts for validity, schedules, SLAs, calendars, and recurrence. This module replaces loose string date and duration fields.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `time:Instant` | `core:KnowledgeObject` | Point in time. |
| `time:Interval` | `core:KnowledgeObject` | Period with start and end. |
| `time:Duration` | `core:KnowledgeObject` | Length of time. |
| `time:RecurrenceRule` | `core:Specification` | Rule for repeated events. |
| `time:BusinessCalendar` | `core:KnowledgeObject` | Calendar of working days and hours. |
| `time:WorkingHours` | `core:KnowledgeObject` | Working-hour definition. |
| `time:Holiday` | `core:KnowledgeObject` | Non-working day. |
| `time:SLAWindow` | `time:Interval` | Time window used by a service-level agreement. |
| `time:TimeZoneRule` | `core:KnowledgeObject` | Time-zone and daylight-saving rule. |
| `time:TemporalValidity` | `core:KnowledgeObject` | Validity period for a fact or object. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `time:startTime` | Datatype | `time:Interval` → `xsd:dateTime` | Start. |
| `time:endTime` | Datatype | `time:Interval` → `xsd:dateTime` | End. |
| `time:durationValue` | Datatype | `time:Duration` → `xsd:duration` | Duration. |
| `time:hasRecurrenceRule` | Object | `time:Interval`/`event:WorkflowTrigger`/`bi:ReportSchedule` → `time:RecurrenceRule` | Recurrence. |
| `time:recurrenceExpression` | Datatype | `time:RecurrenceRule` → `xsd:string` | Recurrence expression. |
| `time:hasBusinessCalendar` | Object | `time:SLAWindow`/`core:BusinessRule` → `time:BusinessCalendar` | Business calendar. |
| `time:hasWorkingHours` | Object | `time:BusinessCalendar` → `time:WorkingHours` | Working hours. |
| `time:hasHoliday` | Object | `time:BusinessCalendar` → `time:Holiday` | Holiday. |
| `time:usesTimeZoneRule` | Object | `time:BusinessCalendar`/`i18n:Locale` → `time:TimeZoneRule` | Time-zone rule. |
| `time:validDuring` | Object | `core:KnowledgeObject` → `time:TemporalValidity`/`time:Interval` | Validity period. |
| `time:applicableAt` | Object | `core:KnowledgeObject` → `time:Instant` | Point of applicability. |
| `time:withinWindow` | Object | `core:KnowledgeObject`/`auth:AccessContext` → `time:SLAWindow` | Containing window. |
