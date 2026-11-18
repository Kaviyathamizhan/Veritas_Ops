# 05 --- Backend Schema and Data Model

## VeritasOps

**Version:** 1.0\
**Status:** Logical schema; physical storage choices may evolve.

## 1. Design principles

-   Preserve provenance end to end.
-   Use stable identifiers.
-   Separate source documents, chunks, relationships, evaluation
    records, and experiment results.
-   Do not invent relationships.
-   Keep the evaluation gold set separate from indexed corpus data.
-   Use JSONL and Qdrant initially; do not introduce a relational
    database without a requirement.

## 2. SourceDocument

Fields: - `document_id`: stable unique identifier, e.g. repository +
source type + source ID. - `repository`: owner/repository. -
`source_type`: issue, pull_request, commit, documentation, release. -
`source_id`: issue/PR number, commit SHA, path, or release tag. -
`title`: optional title. - `text`: normalized source content. - `url`:
canonical source URL. - `created_at`: optional timestamp. -
`updated_at`: optional timestamp. - `metadata`: source-specific
structured metadata.

## 3. DocumentChunk

Fields: - `chunk_id`: stable unique chunk identifier. - `document_id`:
parent SourceDocument ID. - `chunk_index`: position within parent. -
`text`: chunk content. - `section`: optional heading/comment section. -
`token_count`: estimated token count. - `metadata`: inherited and
chunk-specific metadata.

Relationship: one SourceDocument has zero or more DocumentChunks.

## 4. DocumentRelationship

Fields: - `source_document_id` - `target_document_id` -
`relationship_type` - `metadata` - `provenance`

Examples: issue referenced by PR, PR associated with commit, commit
included in release, documentation references another artifact. Store
only relationships supported by actual repository evidence or
authoritative API metadata.

## 5. EvaluationQuestion

Fields: - `question_id` - `question` - `question_type`: lookup,
semantic, multi_hop, unanswerable. - `answerable`: boolean. -
`gold_evidence_ids`: list of source/chunk identifiers. -
`reference_answer`: manually reviewed answer where applicable. -
`notes`: rationale, ambiguity, or annotation notes.

## 6. ExperimentResult

Fields: - `experiment_id` - `question_id` - `corpus_version` -
`configuration` - `retrieved_chunk_ids` - `generated_answer` -
`citations` - `verification_result` - `abstained` - `latency_ms` -
`input_tokens` - `output_tokens` - `estimated_cost` - `created_at`

## 7. Agent runtime state

Use a typed state object containing: - original question - current
query - question type - required evidence - retrieval attempt count -
candidate IDs - reranked evidence - missing evidence - evidence
assessment - draft answer - claims - verification results - final status

Do not persist full conversation history by default. Persist checkpoints
only if required for debugging or resumability, and avoid storing
secrets.

## 8. Qdrant payload

Each vector point should carry enough metadata to resolve its chunk and
source: - chunk_id - document_id - repository - source_type -
source_id - url - optional title/date/section

The chunk text may be stored in the payload or retrieved from a separate
document store. Choose one approach and keep it consistent.

## 9. BM25 index

Index the same logical chunks as Qdrant and return the same `chunk_id`
values. This is required for fusion and deduplication.

## 10. Storage plan

  Data                      Initial storage
  ------------------------- -------------------------------------
  Raw API responses         JSONL
  Normalized documents      JSONL
  Chunks                    JSONL
  Embeddings and payloads   Qdrant
  BM25 index                Local persisted index
  Gold evaluation set       JSONL
  Experiment outputs        JSONL/CSV
  Secrets                   Environment/deployment secret store

## 11. Validation rules

-   Reject or quarantine records lacking stable identity or source
    provenance.
-   Validate source type against an enum.
-   Normalize timestamps to a consistent timezone-aware format.
-   Ensure every chunk references an existing parent document.
-   Ensure every citation references an existing indexed source.
-   Ensure experiment records identify corpus and model/configuration
    versions.
