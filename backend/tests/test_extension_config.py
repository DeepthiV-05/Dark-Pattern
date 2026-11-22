import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate manifest key: {key}")
        result[key] = value
    return result


def test_service_worker_endpoint_is_allowed_by_manifest():
    manifest = json.loads(
        (ROOT / "extension" / "manifest.json").read_text(encoding="utf-8"),
        object_pairs_hook=reject_duplicate_keys,
    )
    service_worker = (ROOT / "extension" / "background" / "service-worker.js").read_text(encoding="utf-8")
    api_url = re.search(r'const API_BASE_URL = "([^"]+)";', service_worker).group(1)
    assert api_url == "http://127.0.0.1:8010"
    assert f"{api_url}/*" in manifest["host_permissions"]
    assert 'isCategoriesRequest ? "categories" : "analyze"' in service_worker
    assert "8000" not in service_worker
