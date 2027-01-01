# Files and media (`file:`)

**Purpose:** Model uploaded files, blobs, media assets, storage locations, renditions, and malware scans.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `file:FileObject` | `core:Artifact` | A stored file or file record. |
| `file:Blob` | `core:KnowledgeObject` | Raw binary or object storage body. |
| `file:MediaAsset` | `file:FileObject` | Image, audio, video, or document asset. |
| `file:UploadSession` | `core:KnowledgeObject` | Resumable upload operation. |
| `file:StorageLocation` | `core:KnowledgeObject` | Storage bucket, path, or object key. |
| `file:MalwareScan` | `core:KnowledgeObject` | Security scan of a file. |
| `file:Rendition` | `core:KnowledgeObject` | Derived version of a media asset. |
| `file:Thumbnail` | `file:Rendition` | Small preview image. |
| `file:FileVersion` | `core:Version` | Version of a file. |
| `file:FilePermission` | `auth:Policy` | Access policy for a file or location. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `file:hasBlob` | Object | `file:FileObject` → `file:Blob` | Binary content. |
| `file:storedAt` | Object | `file:FileObject`/`file:Blob` → `file:StorageLocation` | Storage location. |
| `file:hasVersion` | Object | `file:FileObject` → `file:FileVersion` | File version. |
| `file:uploadedBy` | Object | `file:FileObject`/`file:UploadSession` → `auth:Principal` | Uploader. |
| `file:hasUploadSession` | Object | `auth:Principal`/`file:FileObject` → `file:UploadSession` | Upload session. |
| `file:hasMalwareScan` | Object | `file:FileObject` → `file:MalwareScan` | Malware scan. |
| `file:scanResult` | Datatype | `file:MalwareScan` → `xsd:string` | Clean, infected, or unknown. |
| `file:hasRendition` | Object | `file:MediaAsset` → `file:Rendition`/`file:Thumbnail` | Rendition. |
| `file:renditionOf` | Object | `file:Rendition` → `file:MediaAsset` | Source asset. |
| `file:hasFilePermission` | Object | `file:FileObject`/`file:StorageLocation` → `file:FilePermission` | Permission policy. |
| `file:contentHash` | Datatype | `file:FileObject`/`file:Blob` → `xsd:string` | Content hash. |
| `file:mimeType` | Datatype | `file:FileObject` → `xsd:string` | MIME type. |
| `file:fileSize` | Datatype | `file:FileObject`/`file:Blob` → `xsd:integer` | Size in bytes. |
| `file:fileName` | Datatype | `file:FileObject` → `xsd:string` | Original file name. |
