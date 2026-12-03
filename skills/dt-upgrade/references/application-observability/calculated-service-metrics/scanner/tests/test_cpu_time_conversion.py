"""CPU_TIME unit handling: classic is microseconds, span.timing.cpu is nanoseconds."""

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from calculated_service_metric_scanner.migration.assess import write_processors  # noqa: E402
from calculated_service_metric_scanner.migration.processor import (  # noqa: E402
    CPU_TIME_US_FIELD,
    build_prerequisite,
    build_processor,
)


def definition(measure: str, unit: str) -> dict:
    return {
        "tsmMetricKey": "calc:service.cpu_test",
        "name": "CPU test",
        "enabled": True,
        "unit": unit,
        "metricDefinition": {"metric": measure},
        "conditions": [],
        "dimensionDefinition": None,
    }


def test_cpu_time_reads_converted_field():
    processor, notes, _ = build_processor(definition("CPU_TIME", "MICRO_SECOND"))
    body = processor[processor["type"]]
    assert body["field"] == CPU_TIME_US_FIELD
    assert any("prerequisite" in note for note in notes)


def test_cpu_time_prerequisite_divides_by_1000_with_same_matcher():
    d = definition("CPU_TIME", "MICRO_SECOND")
    processor, _, _ = build_processor(d)
    prerequisite = build_prerequisite(d, processor)
    assert prerequisite["type"] == "dql"
    assert prerequisite["matcher"] == processor["matcher"]
    assert prerequisite["dql"]["script"] == f"fieldsAdd {CPU_TIME_US_FIELD} = span.timing.cpu / 1000"


def test_other_measure_has_no_prerequisite_and_keeps_its_field():
    d = definition("RESPONSE_TIME", "MICRO_SECOND")
    processor, _, _ = build_processor(d)
    assert build_prerequisite(d, processor) is None
    assert processor[processor["type"]].get("field") != CPU_TIME_US_FIELD


def test_prerequisite_file_is_written_next_to_the_processor():
    d = definition("CPU_TIME", "MICRO_SECOND")
    processor, _, _ = build_processor(d)
    record = {
        "target_metric_key": "migrated.service.cpu_test",
        "processor": processor,
        "prerequisite_processor": build_prerequisite(d, processor),
    }
    with tempfile.TemporaryDirectory() as tmp:
        assert write_processors(Path(tmp), [record]) == 2
        written = sorted(p.name for p in (Path(tmp) / "processors").glob("*.json"))
        assert written == [
            "migrated.service.cpu_test.json",
            "migrated.service.cpu_test.prerequisite.json",
        ]
        json.loads((Path(tmp) / "processors" / written[1]).read_text(encoding="utf-8"))
