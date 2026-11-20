import re
from typing import Iterator, List, Set
from src.processing.schemas import DocumentRelationship, SourceDocument, SourceType


# Regex patterns for authentic GitHub cross-references
FIXES_PATTERN = re.compile(r"(?:fixes|fixed|closes|closed|resolves|resolved)\s+#(\d+)", re.IGNORECASE)
PR_REF_PATTERN = re.compile(r"(?:pull request|pr)\s+#(\d+)", re.IGNORECASE)
RELEASE_PR_PATTERN = re.compile(r"\(#(\d+)\)")


def extract_relationships_from_document(doc: SourceDocument) -> List[DocumentRelationship]:
    """Extract explicit, authentic cross-document relationships from a normalized document."""
    relationships: List[DocumentRelationship] = []
    repo = doc.repository
    seen_targets: Set[str] = set()

    # 1. Pull Requests fixing Issues
    if doc.source_type == SourceType.PULL_REQUEST.value:
        for match in FIXES_PATTERN.finditer(doc.text):
            issue_num = match.group(1)
            target_id = f"{repo}:issue:{issue_num}"
            if target_id not in seen_targets:
                seen_targets.add(target_id)
                relationships.append(
                    DocumentRelationship(
                        source_document_id=doc.document_id,
                        target_document_id=target_id,
                        relationship_type="fixes",
                        provenance_text=match.group(0),
                        metadata={"issue_number": int(issue_num)}
                    )
                )

    # 2. Releases including Pull Requests
    elif doc.source_type == SourceType.RELEASE.value:
        for match in RELEASE_PR_PATTERN.finditer(doc.text):
            pr_num = match.group(1)
            target_id = f"{repo}:pull_request:{pr_num}"
            if target_id not in seen_targets:
                seen_targets.add(target_id)
                relationships.append(
                    DocumentRelationship(
                        source_document_id=doc.document_id,
                        target_document_id=target_id,
                        relationship_type="included_in_release",
                        provenance_text=match.group(0),
                        metadata={"pull_request_number": int(pr_num), "release_tag": doc.source_id}
                    )
                )

    # 3. Commits referencing Issues or PRs
    elif doc.source_type == SourceType.COMMIT.value:
        for match in FIXES_PATTERN.finditer(doc.text):
            issue_num = match.group(1)
            target_id = f"{repo}:issue:{issue_num}"
            if target_id not in seen_targets:
                seen_targets.add(target_id)
                relationships.append(
                    DocumentRelationship(
                        source_document_id=doc.document_id,
                        target_document_id=target_id,
                        relationship_type="fixes",
                        provenance_text=match.group(0),
                        metadata={"issue_number": int(issue_num)}
                    )
                )
        for match in RELEASE_PR_PATTERN.finditer(doc.text):
            pr_num = match.group(1)
            target_id = f"{repo}:pull_request:{pr_num}"
            if target_id not in seen_targets:
                seen_targets.add(target_id)
                relationships.append(
                    DocumentRelationship(
                        source_document_id=doc.document_id,
                        target_document_id=target_id,
                        relationship_type="implements",
                        provenance_text=match.group(0),
                        metadata={"pull_request_number": int(pr_num)}
                    )
                )

    return relationships
