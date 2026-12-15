from __future__ import annotations

import json
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

from scripts.evidence_contract import (
    ContractError,
    build_packet,
    read_packet,
    validate_packet,
    write_packet,
)


class EvidenceContractTests(unittest.TestCase):
    def packet(self) -> dict[str, object]:
        return build_packet(
            tool="branch-preflight",
            stage="04",
            scope="trial",
            source_version="a" * 64,
            checks={"git.repository": {"state": "passed"}},
            blockers=[],
            observed_at=datetime(2026, 12, 16, tzinfo=UTC),
        )

    def test_build_packet_sets_status_from_blockers(self) -> None:
        packet = self.packet()

        self.assertEqual(packet["status"], "passed")
        self.assertEqual(validate_packet(packet), [])
        self.assertEqual(packet["observed_at"], "2026-12-16T00:00:00Z")

    def test_blockers_make_the_packet_blocked(self) -> None:
        packet = build_packet(
            tool="branch-preflight",
            stage="04",
            scope="trial",
            source_version="a" * 40,
            checks={"git.repository": {"state": "passed"}},
            blockers=[
                {
                    "code": "ON_DEFAULT_BRANCH",
                    "message": "current branch is the default branch",
                    "check": "git.repository",
                }
            ],
        )

        self.assertEqual(packet["status"], "blocked")
        self.assertEqual(validate_packet(packet), [])

    def test_missing_reason_and_basis_still_fail_validation(self) -> None:
        packet = self.packet()
        packet["checks"] = {"x": {"state": "not-applicable", "reason": "no trigger"}}
        packet["status"] = "passed"
        errors = validate_packet(packet)
        self.assertTrue(errors)
        self.assertTrue(any("basis" in item for item in errors))

    def test_check_states_and_blocker_codes_are_checked(self) -> None:
        packet = self.packet()
        packet["checks"] = {"x": {"state": "maybe"}}
        errors = validate_packet(packet)
        self.assertTrue(any("invalid state" in item for item in errors))

        packet = self.packet()
        packet["blockers"] = [{"code": "not a code", "message": "bad"}]
        packet["status"] = "blocked"
        self.assertTrue(any("UPPER_SNAKE" in item for item in validate_packet(packet)))

    def test_blocker_cannot_reference_unknown_check(self) -> None:
        packet = self.packet()
        packet["blockers"] = [{"code": "BROKEN", "message": "bad", "check": "does-not-exist"}]
        packet["status"] = "blocked"
        self.assertTrue(validate_packet(packet))

    def test_unhashable_stage_or_state_is_a_structural_error(self) -> None:
        for bad_stage in ([], {}):
            packet = self.packet()
            packet["stage"] = bad_stage
            self.assertTrue(validate_packet(packet))
        for bad_state in ([], {}):
            packet = self.packet()
            packet["checks"]["git.repository"]["state"] = bad_state
            self.assertTrue(validate_packet(packet))

    def test_evidence_paths_and_hashes_are_validated(self) -> None:
        packet = self.packet()
        packet["evidence"] = [{"path": "evidence.txt", "sha256": "not-a-hash"}]
        self.assertTrue(validate_packet(packet))

    def test_write_then_read_round_trips(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "packet.json"
            packet = self.packet()
            write_packet(path, packet)

            self.assertEqual(read_packet(path), packet)
            self.assertTrue(path.read_text(encoding="utf-8").endswith("\n"))

    def test_write_rejects_invalid_packet(self) -> None:
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(ContractError):
            write_packet(Path(directory) / "packet.json", {"schema_version": 1})

    def test_packet_is_json_serializable(self) -> None:
        json.dumps(self.packet(), ensure_ascii=False)


if __name__ == "__main__":
    unittest.main()
