"""Offline stdlib tests; load only the standalone preflight file, not the project."""
import contextlib
import copy
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

PREFLIGHT_PATH = Path(__file__).resolve().parents[1] / "runtime" / "preflight.py"
spec = importlib.util.spec_from_file_location("standalone_preflight", PREFLIGHT_PATH)
preflight = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preflight)
MANIFEST = Path(__file__).with_name("licenses.json")


class PreflightTests(unittest.TestCase):
    def report(self, **kwargs):
        with mock.patch.object(preflight.shutil, "which", return_value=None), \
             mock.patch.object(preflight.metadata, "version", side_effect=preflight.metadata.PackageNotFoundError):
            return preflight.build_report(environ={}, **kwargs)

    def test_parser_default_and_profiles(self):
        self.assertEqual(preflight.parser().parse_args([]).profile, "cpu")
        for profile in preflight.PROFILES:
            self.assertEqual(preflight.parser().parse_args(["--profile", profile]).profile, profile)
        self.assertEqual(preflight.parser().parse_args(["--manifest", "licenses.json"]).manifest, Path("licenses.json"))

    def test_invalid_argument_exit_two(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
            preflight.parser().parse_args(["--profile", "gpu"])
        self.assertEqual(exc.exception.code, 2)

    def test_missing_report_is_json_and_not_ready(self):
        report = self.report()
        json.dumps(report)
        self.assertFalse(report["checks_passed"])
        self.assertFalse(report["inference_ready"])
        self.assertFalse(report["release_ready"])
        self.assertIn("binary:ffmpeg", report["missing"])
        self.assertIn("package:llama-cpp-python", report["missing"])
        self.assertIn("model:NEXARYS_GGUF", report["missing"])
        self.assertEqual(set(report["executables"]), {"ffmpeg", "ffprobe", "blender"})

    def test_animation_requires_blender(self):
        self.assertIn("binary:blender", self.report(profile="animation")["missing"])
        self.assertNotIn("binary:blender", self.report(profile="cpu")["missing"])

    def test_voice_metadata_without_torch_import(self):
        before = set(sys.modules)
        report = self.report(profile="voice")
        self.assertIn("torch", report["packages"])
        self.assertNotIn("torch", set(sys.modules) - before)
        self.assertIn("model:NEXARYS_QWEN_TTS_DIR", report["missing"])

    def test_metadata_errors_do_not_crash(self):
        with mock.patch.object(preflight.metadata, "version", side_effect=ValueError("bad metadata")):
            report = preflight.build_report(environ={})
        self.assertFalse(report["packages"]["llama-cpp-python"]["present"])

    def test_model_presence_is_not_certification(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.gguf"
            path.write_bytes(b"not-real-weights")
            with mock.patch.object(preflight.shutil, "which", return_value="mock-binary"), \
                 mock.patch.object(preflight.metadata, "version", return_value="test-only"):
                report = preflight.build_report(environ={"NEXARYS_GGUF": str(path)})
            self.assertTrue(report["checks_passed"])
            self.assertFalse(report["inference_ready"])
            path.write_bytes(b"")
            self.assertFalse(preflight.model_check("NEXARYS_GGUF", {"NEXARYS_GGUF": str(path)})["ok"])
            self.assertFalse(preflight.model_check("NEXARYS_GGUF", {"NEXARYS_GGUF": directory})["ok"])

    def test_model_directory_requires_file(self):
        with tempfile.TemporaryDirectory() as directory:
            env = {"NEXARYS_VIDEO_MODEL_DIR": directory}
            self.assertFalse(preflight.model_check("NEXARYS_VIDEO_MODEL_DIR", env)["ok"])
            (Path(directory) / "config.json").write_text("{}", encoding="utf-8")
            self.assertTrue(preflight.model_check("NEXARYS_VIDEO_MODEL_DIR", env)["ok"])

    def test_registry_valid_but_release_blocked(self):
        result = preflight.validate_manifest(MANIFEST)
        self.assertTrue(result["valid"], result["errors"])
        self.assertFalse(result["free_release_ready"])
        blockers = {item["id"] for item in result["release_blockers"]}
        self.assertTrue({"wav2lip", "musicgen-weights", "ffmpeg", "gguf-local"} <= blockers)

    def validate_data(self, data):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "licenses.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            return preflight.validate_manifest(path)

    def registry(self):
        return json.loads(MANIFEST.read_text(encoding="utf-8"))

    def test_invalid_schema_and_root(self):
        for root in ([], None, {"schema_version": 2, "components": []}):
            self.assertFalse(self.validate_data(root)["valid"])
        data = self.registry()
        data["schema_version"] = True
        self.assertFalse(self.validate_data(data)["valid"])

    def test_policy_cannot_enable_noncommercial(self):
        data = self.registry()
        next(c for c in data["components"] if c["id"] == "wav2lip")["free_profile"] = True
        self.assertFalse(self.validate_data(data)["valid"])

    def test_required_declarations_and_duplicates(self):
        data = self.registry()
        data["components"].pop(0)
        self.assertFalse(self.validate_data(data)["valid"])
        data = self.registry()
        data["components"].append(copy.deepcopy(data["components"][0]))
        self.assertFalse(self.validate_data(data)["valid"])

    def test_unhashable_fields_report_errors(self):
        for field in ("id", "license"):
            data = self.registry()
            data["components"][0][field] = []
            self.assertFalse(self.validate_data(data)["valid"])

    def test_verified_requires_evidence_and_valid_digest(self):
        data = self.registry()
        data["components"][0]["verified"] = True
        self.assertFalse(self.validate_data(data)["valid"])
        data["components"][0]["sha256"] = "not-a-digest"
        self.assertFalse(self.validate_data(data)["valid"])

    def test_missing_and_malformed_registry(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.json"
            self.assertFalse(preflight.validate_manifest(path)["valid"])
            path.write_text("{", encoding="utf-8")
            self.assertFalse(preflight.validate_manifest(path)["valid"])

    def test_main_exit_and_json_output(self):
        with mock.patch.object(preflight, "build_report", return_value={"checks_passed": False}), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(preflight.main([]), 1)
        self.assertEqual(json.loads(output.getvalue()), {"checks_passed": False})
        with mock.patch.object(preflight, "build_report", return_value={"checks_passed": True}), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(preflight.main([]), 0)

    def test_manifest_flag_keeps_release_gate_closed(self):
        self.assertFalse(self.report(manifest=MANIFEST)["checks_passed"])


if __name__ == "__main__":
    unittest.main()
