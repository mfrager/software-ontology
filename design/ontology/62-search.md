# Search and retrieval (`search:`)

**Purpose:** Model search indexes, chunks, retrieval pipelines, ranking, relevance, and evaluation.

## Classes

| Term | Subclass of | Description |
| --- | --- | --- |
| `search:SearchIndex` | `core:KnowledgeObject` | Searchable index. |
| `search:IndexedField` | `core:KnowledgeObject` | Field in an index. |
| `search:SearchQuery` | `core:KnowledgeObject` | Query sent to an index or retrieval pipeline. |
| `search:QueryResult` | `core:KnowledgeObject` | Ranked result from a query. |
| `search:RankingRule` | `core:Specification` | Rule that scores or orders results. |
| `search:Facet` | `core:KnowledgeObject` | Faceted filter definition. |
| `search:SynonymSet` | `core:KnowledgeObject` | Set of equivalent terms. |
| `search:Chunk` | `core:KnowledgeObject` | Segment of content used for retrieval. |
| `search:ChunkingStrategy` | `core:Specification` | Rule for splitting content into chunks. |
| `search:RetrievalPipeline` | `core:Specification` | Ordered retrieval steps. |
| `search:Reranker` | `core:Artifact` | Model or rule that reorders results. |
| `search:RelevanceJudgment` | `core:KnowledgeObject` | Human or automatic judgment of relevance. |
| `search:GoldenQuerySet` | `test:TestSuite` | Evaluation query set. |

## Properties

| Term | Type | Domain → Range | Description |
| --- | --- | --- | --- |
| `search:indexesDocument` | Object | `search:SearchIndex` → `source:Source`/`documentation:DocumentationPage`/`core:KnowledgeObject` | Indexed content. |
| `search:hasIndexedField` | Object | `search:SearchIndex` → `search:IndexedField` | Indexed field. |
| `search:chunkedBy` | Object | `core:KnowledgeObject`/`search:SearchIndex` → `search:ChunkingStrategy` | Chunking strategy. |
| `search:hasChunk` | Object | `source:Source`/`core:KnowledgeObject` → `search:Chunk` | Chunk of content. |
| `search:retrievedBy` | Object | `search:Chunk`/`core:KnowledgeObject` → `search:RetrievalPipeline`/`search:SearchQuery` | Retrieved by. |
| `search:rerankedBy` | Object | `search:QueryResult`/`search:RetrievalPipeline` → `search:Reranker` | Reranker. |
| `search:judgedRelevant` | Object | `search:RelevanceJudgment` → `search:QueryResult`/`core:KnowledgeObject` | Judged item. |
| `search:relevanceScore` | Datatype | `search:RelevanceJudgment`/`search:QueryResult` → `xsd:decimal` | Score. |
| `search:hasRankingRule` | Object | `search:SearchIndex`/`search:RetrievalPipeline` → `search:RankingRule` | Ranking rule. |
| `search:hasFacet` | Object | `search:SearchIndex` → `search:Facet` | Facet. |
| `search:hasSynonymSet` | Object | `search:SearchIndex` → `search:SynonymSet` | Synonym set. |
| `search:hasGoldenQuerySet` | Object | `search:SearchIndex`/`search:RetrievalPipeline` → `search:GoldenQuerySet` | Golden queries. |
| `search:inPipeline` | Object | `search:SearchQuery`/`search:Chunk` → `search:RetrievalPipeline` | Pipeline membership. |
| `search:indexType` | Datatype | `search:SearchIndex` → `xsd:string` | Keyword, vector, or hybrid. |
