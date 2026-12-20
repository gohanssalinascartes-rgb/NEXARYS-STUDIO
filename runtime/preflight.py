"""Local, read-only environment inventory; no project imports or model loading."""
import argparse
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import shutil
import sys

SCHEMA_VERSION = 1
PROFILES = {
    "cpu": {"packages": ("llama-cpp-python",), "bins": ("ffmpeg", "ffprobe"),
            "models": ("NEXARYS_GGUF",)},
    "video": {"packages": ("llama-cpp-python", "torch", "diffusers", "transformers", "accelerate", "imageio"),
              "bins": ("ffmpeg", "ffprobe"), "models": ("NEXARYS_GGUF", "NEXARYS_VIDEO_MODEL_DIR")},
    "voice": {"packages": ("qwen-tts", "torch", "torchaudio", "soundfile"),
              "bins": ("ffmpeg", "ffprobe"), "models": ("NEXARYS_QWEN_TTS_DIR",)},
    "animation": {"packages": ("llama-cpp-python",), "bins": ("ffmpeg", "ffprobe", "blender"),
                  "models": ("NEXARYS_GGUF",)},
}
MODEL_VARS = ("NEXARYS_GGUF", "NEXARYS_VIDEO_MODEL_DIR", "NEXARYS_QWEN_TTS_DIR")
LICENSE_RULES = {
    "Apache-2.0": ("declared", True),
    "GPL-2.0-or-later": ("declared", True),
    "noncommercial": ("restricted", False),
    "build-dependent": ("conditional", False),
    "unknown": ("unknown", False),
}


def parser():
    result = argparse.ArgumentParser(description=__doc__, epilog=(
        "Exit codes: 0 = local checks passed (NOT inference/release certification); "
        "1 = missing requirements or blocked/invalid manifest; 2 = invalid arguments. "
        "No downloads, writes, binary execution or network requests."))
    result.add_argument("--profile", choices=tuple(PROFILES), default="cpu",
                        help="Local requirement set (default: cpu); not a pipeline launch")
    result.add_argument("--manifest", type=Path, metavar="LICENSES_JSON",
                        help="Validate a local schema-v1 license registry and free-release gates")
    return result


def model_check(name, environ):
    value = environ.get(name)
    result = {"configured": bool(value), "path": value or None, "ok": False}
    if not value:
        result["reason"] = "not_configured"
        return result
    try:
        path = Path(value).expanduser()
        if name == "NEXARYS_GGUF":
            result["ok"] = path.is_file() and path.suffix.lower() == ".gguf" and path.stat().st_size > 0
        else:
            # An inventory check only: never deserialize weights or recurse into caches.
            result["ok"] = path.is_dir() and any(p.is_file() for p in path.iterdir())
        result["reason"] = "local_presence_only" if result["ok"] else "missing_empty_or_wrong_type"
    except (OSError, ValueError) as exc:
        result["reason"] = "unreadable: " + str(exc)
    return result


def validate_manifest(path):
    result = {"path": str(path), "valid": False, "errors": [], "release_blockers": [],
              "free_release_ready": False}
    errors = result["errors"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError) as exc:
        errors.append(str(exc))
        return result
    if not isinstance(data, dict):
        errors.append("Registry must be an object")
        return result
    if type(data.get("schema_version")) is not int or data["schema_version"] != SCHEMA_VERSION:
        errors.append("Unsupported schema_version (expected integer 1)")
    entries = data.get("components")
    if not isinstance(entries, list) or not entries:
        errors.append("components must be a nonempty list")
        return result
    seen = set()
    for index, item in enumerate(entries):
        label = "components[{}]".format(index)
        if not isinstance(item, dict):
            errors.append(label + " must be an object")
            continue
        for key in ("id", "name", "kind", "upstream", "license", "license_url", "status", "notes"):
            if not isinstance(item.get(key), str) or not item[key].strip():
                errors.append(label + ": missing/non-string " + key)
        ident = item.get("id")
        if isinstance(ident, str):
            if ident in seen:
                errors.append(label + ": duplicate id")
            seen.add(ident)
        if item.get("kind") not in ("code", "weights", "binary", "artifact"):
            errors.append(label + ": invalid kind")
        for key in ("upstream", "license_url"):
            value = item.get(key)
            if isinstance(value, str) and not value.startswith("https://"):
                errors.append(label + ": " + key + " must be an HTTPS reference (not fetched)")
        license_id = item.get("license")
        rule = LICENSE_RULES.get(license_id) if isinstance(license_id, str) else None
        if rule is None:
            errors.append(label + ": unsupported license declaration")
        elif item.get("status") != rule[0] or type(item.get("free_profile")) is not bool or item.get("free_profile") != rule[1]:
            errors.append(label + ": license/status/free_profile policy mismatch")
        if type(item.get("verified")) is not bool:
            errors.append(label + ": verified must be boolean")
        for key in ("version", "revision", "sha256"):
            value = item.get(key)
            if key not in item or (value is not None and (not isinstance(value, str) or not value.strip())):
                errors.append(label + ": " + key + " must be null or a nonempty string")
        digest = item.get("sha256")
        if isinstance(digest, str) and (len(digest) != 64 or any(c not in "0123456789abcdefABCDEF" for c in digest)):
            errors.append(label + ": invalid sha256 format")
        if item.get("verified") is True and any(not item.get(k) for k in ("version", "revision", "sha256")):
            errors.append(label + ": verified requires version, revision and sha256 evidence")
        if item.get("free_profile") is not True or item.get("verified") is not True:
            result["release_blockers"].append({"id": ident, "reason": "excluded_or_unverified"})
    # These declarations must not disappear from the registry to bypass policy.
    mandatory = {"qwen3-tts": "Apache-2.0", "wav2lip": "noncommercial",
                 "musicgen-weights": "noncommercial", "blender": "GPL-2.0-or-later",
                 "ffmpeg": "build-dependent"}
    by_id = {c.get("id"): c for c in entries if isinstance(c, dict) and isinstance(c.get("id"), str)}
    for ident, expected in mandatory.items():
        if ident not in by_id or by_id[ident].get("license") != expected:
            errors.append("Required declaration missing or incorrect: " + ident)
    result["valid"] = not errors
    # Offline validation cannot certify upstream evidence, binary build flags or legal review.
    result["release_blockers"].append({"id": "offline-review", "reason": "upstream_and_build_evidence_not_certified"})
    return result


def build_report(profile="cpu", manifest=None, environ=None):
    environ = os.environ if environ is None else environ
    spec = PROFILES[profile]
    python_ok = sys.version_info >= (3, 10)
    bins = {name: {"path": shutil.which(name), "required": name in spec["bins"]}
            for name in ("ffmpeg", "ffprobe", "blender")}
    packages = {}
    for name in spec["packages"]:
        try:
            packages[name] = {"present": True, "version": metadata.version(name)}
        except metadata.PackageNotFoundError:
            packages[name] = {"present": False, "version": None}
        except Exception as exc:
            packages[name] = {"present": False, "version": None, "error": str(exc)}
    models = {name: model_check(name, environ) for name in MODEL_VARS}
    for name in MODEL_VARS:
        models[name]["required"] = name in spec["models"]
    missing = []
    if not python_ok:
        missing.append("python>=3.10")
    missing.extend("binary:" + name for name, info in bins.items() if info["required"] and not info["path"])
    missing.extend("package:" + name for name, info in packages.items() if not info["present"])
    missing.extend("model:" + name for name, info in models.items() if info["required"] and not info["ok"])
    report = {"schema_version": SCHEMA_VERSION, "profile": profile,
              "python": {"executable": sys.executable, "version": sys.version.split()[0],
                         "minimum": "3.10", "ok": python_ok},
              "executables": bins, "packages": packages, "models": models,
              "missing": missing, "checks_passed": not missing,
              "inference_ready": False, "release_ready": False,
              "limitations": ["Metadata and local presence only; no package/binary/model execution.",
                              "Versions/pins, ABI, CUDA, memory, model completeness and licenses are not certified.",
                              "Model directory variables are inventory inputs, not pipeline configuration guarantees.",
                              "Paths in this report may reveal private local information."]}
    if manifest is not None:
        report["manifest"] = validate_manifest(Path(manifest))
        report["checks_passed"] = report["checks_passed"] and report["manifest"]["valid"] and report["manifest"]["free_release_ready"]
    return report


def main(argv=None):
    args = parser().parse_args(argv)
    report = build_report(args.profile, args.manifest)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["checks_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
