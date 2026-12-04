
import json

import pytest

from benchmarks.evaluate_policies import load_dataset


@pytest.mark.parametrize(
    "invalid_speaker",
    [
        [],
        {},
        123,
        None,
    ],
)
def test_load_dataset_rejects_non_string_speaker(
    tmp_path,
    invalid_speaker,
):
    dataset = [
        {
            "call_id": "invalid-speaker-001",
            "turns": [
                {
                    "speaker": invalid_speaker,
                    "text": "Hello",
                }
            ],
            "expected_rule": None,
        }
    ]

    dataset_path = tmp_path / "invalid_dataset.json"

    dataset_path.write_text(
        json.dumps(dataset),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="invalid speaker"):
        load_dataset(dataset_path)
