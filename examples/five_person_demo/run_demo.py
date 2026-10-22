"""Exercise enrollment and verification with five clearly synthetic identities."""
import argparse
import json
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent


def upload(base_url, route, paths, data=None):
    field = "images" if route == "/enroll" else "image"
    response = requests.post(
        base_url.rstrip("/") + route,
        data=data,
        files=[(field, (p.name, p.read_bytes(), "image/png")) for p in paths],
        timeout=120,
    )
    return response.status_code, response.json()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--output", type=Path, default=ROOT.parents[1] / "outputs/five_person_demo/results.json")
    args = parser.parse_args()
    report = {"synthetic": True, "people": []}
    for number in range(1, 6):
        uid = f"synthetic_demo_person_{number:02d}"
        directory = ROOT / uid
        enroll = [directory / f"enroll_{i}.png" for i in range(1, 4)]
        portraits = enroll + [directory / "verify.png"]
        checks = [upload(args.base_url, "/check-image", [p]) for p in portraits]
        person = {"user_id": uid, "quality_checks": checks}
        report["people"].append(person)
        if not all(status == 200 and body.get("status") == "PASS" for status, body in checks):
            person["error"] = "Image preflight failed"
            continue
        status, body = upload(args.base_url, "/enroll", enroll, {"user_id": uid})
        person["enrollment_status"] = status
        person["enrollment"] = body
        # Retain existing users on reruns; verification below detects mismatches.
        if status not in (200, 409):
            person["error"] = "Enrollment failed"

    # All five templates must be enrolled before evaluating candidate margins.
    for person in report["people"]:
        uid = person["user_id"]
        if "error" in person:
            print(uid, person["error"])
            continue
        status, body = upload(args.base_url, "/verify", [ROOT / uid / "verify.png"])
        person["verification_status"] = status
        person["verification"] = body
        person["passed"] = (
            status == 200
            and (body.get("best_match") or {}).get("user_id") == uid
            and body.get("authentication_decision") == "MATCH"
        )
        print(uid, body.get("authentication_decision"), body.get("authentication_reason"),
              "similarity=", body.get("top1_similarity"), "passed=", person["passed"])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print("Report:", args.output)
    return 0 if all(p.get("passed") for p in report["people"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
