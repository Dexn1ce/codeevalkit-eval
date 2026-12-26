import json

from codeevalkit.reporting import write_reports


def test_writes_json_csv_html_and_svg_reports(tmp_path, benchmark_run):
    paths = write_reports(
        tmp_path,
        benchmark_run["results"],
        benchmark_run["summaries"],
        "local",
        2.0,
    )

    assert set(paths) == {"json", "csv", "html", "svg"}
    assert all(path.exists() for path in paths.values())
    report = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert report["scoring_weights"]["correctness"] == 0.65
    assert "not inferred from code execution" in report["interpretation_note"]
    assert "Candidate comparison" in paths["html"].read_text(encoding="utf-8")
