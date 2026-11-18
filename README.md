# VeritasOps

> **Evidence-Grounded Agentic RAG for Software Repository Investigation**

VeritasOps is a specialized repository-investigation system that answers technical questions about software repositories with verified, traceable evidence. Rather than treating RAG as an unverified summarization tool, VeritasOps implements hybrid retrieval (Dense + BM25 with Reciprocal Rank Fusion), cross-encoder reranking, evidence sufficiency assessment, bounded corrective retrieval, and claim-level verification with explicit abstention.

---

## Architecture Overview

VeritasOps is architected as two decoupled pipelines:

1. **Pipeline A (Offline Ingestion & Indexing)**:
   - Ingests repository issues, pull requests, commits, releases, and documentation from GitHub.
   - Normalizes and deduplicates records into structured schemas (`SourceDocument`).
   - Produces source-aware chunks (`DocumentChunk`) preserving canonical GitHub URLs and parent document links.
   - Generates dual indices over identical chunk IDs:
     - Dense vector embeddings in **Qdrant**.
     - Lexical keyword index via **BM25**.

2. **Pipeline B (Online Question Answering & Investigation)**:
   - Query classification and planning (Lookup, Semantic, Multi-hop, Unanswerable).
   - Hybrid retrieval (Dense + BM25) fused via **Reciprocal Rank Fusion (RRF)**.
   - **Cross-Encoder Reranking** for high-precision candidate scoring.
   - **LangGraph Agent Loop**:
     - Evidence grading for multi-source coverage.
     - Bounded corrective retrieval (max 3 attempts).
     - Grounded generation with strict inline citations.
     - Claim-level verification and citation URL validation.
     - Explicit evidence-based **abstention** when facts cannot be proven.

---

## Project Structure

```
veritasops/
|-- config/          # Pydantic Settings and environment configuration
|-- data/            # Data directory (raw, processed, chunks, indexes, evaluation)
|-- docs/            # Master architecture, PRD, TRD, and system specifications
|-- scripts/         # Ingestion, validation, and benchmark runner scripts
|-- src/             # Application source code
|   |-- utils/       # Logging and shared helpers
|-- tests/           # Unit, integration, and evaluation test suites
|-- .env.example     # Template environment variables
|-- .gitignore       # Version control exclusions
|-- pytest.ini       # Pytest configuration
|-- requirements.txt # Project dependencies
```

---

## Getting Started

### 1. Prerequisites
- Python 3.11+
- Git

### 2. Installation
```bash
# Clone the repository
git clone https://github.com/Kaviyathamizhan/Veritas_Ops.git
cd Veritas_Ops

# Create and activate virtual environment
python -m venv .venv
# Windows:
.\.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Environment Configuration
Copy the template and configure your environment variables:
```bash
cp .env.example .env
```

### 4. Running Tests
```bash
pytest
```

---

## License
MIT
