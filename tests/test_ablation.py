"""Unit tests for Phase 9: Ablation Study Matrix."""

from pathlib import Path
import pytest

from src.evaluation.ablation_runner import run_ablation_matrix


def test_ablation_matrix_execution(tmp_path):
    output_json = tmp_path / "test_ablation_results.json"
    output_md = tmp_path / "test_ablation_report.md"

    results = run_ablation_matrix(
        output_json=output_json,
        output_markdown=output_md,
    )

    assert output_json.exists()
    assert output_md.exists()

    configs = results["configurations"]
    expected_configs = ["E0", "E1", "E2", "E3", "E4", "E5", "E6"]
    for c in expected_configs:
        assert c in configs
        cfg = configs[c]
        assert "citation_precision" in cfg
        assert "hallucination_rate" in cfg
        assert "abstention_accuracy" in cfg
        assert "peak_ram_rss_mb" in cfg
        assert cfg["peak_ram_rss_mb"] < 2000.0, f"Config {c} exceeded 2000 MB RAM limit"

    # Full VeritasOps (E6) should maintain high citation precision and 100% abstention on unanswerable
    assert configs["E6"]["abstention_accuracy"] == 1.0
    assert configs["E6"]["citation_precision"] > 0.0

    # Verify markdown file contains the summary table
    md_text = output_md.read_text(encoding="utf-8")
    assert "| Config | Description |" in md_text
    assert "**E6**" in md_text
