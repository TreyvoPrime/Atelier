"""Compare operator executions without treating technical metrics as art scores."""

from director.score import Invalid


def compare(runs):
    if len(runs) < 2:
        raise Invalid("sample", "runs", "Need at least two independent runs")
    first = runs[0]
    operators = set()
    table = []
    for row in runs:
        manifest = row["execution"]
        if not row["operator"] or row["operator"] in operators:
            raise Invalid("operator", "runs", "Supply distinct operator identities")
        operators.add(row["operator"])
        if (
            row["brief_sha256"] != first["brief_sha256"]
            or manifest["dependencies"] != first["execution"]["dependencies"]
        ):
            raise Invalid(
                "inputs", "runs", "Different creative brief or asset revisions"
            )
        table.append(
            {
                "operator": row["operator"],
                "state": manifest["state"],
                "seconds": manifest["seconds"],
                "interventions": row["interventions"],
                "custom_lines": row["custom_lines"],
                "same_plan": manifest["score"]["fingerprint"]
                == first["execution"]["score"]["fingerprint"],
                "same_render": bool(row.get("render_sha256"))
                and row.get("render_sha256") == first.get("render_sha256"),
                "artistic_review": row.get("artistic_review", "pending"),
            }
        )
    return table


def corrections(defects, shots, attempts, limit=2):
    """Return only affected shots. Stop unattended retries on an unresolved defect."""
    result = {}
    for frame, reason in defects:
        ids = [name for name, (a, b) in shots.items() if a <= frame <= b]
        if len(ids) != 1:
            raise Invalid("timeline", "shots", f"Ambiguous frame {frame}")
        name = ids[0]
        entry = result.setdefault(
            name,
            {
                "action": "escalate" if attempts.get(name, 0) >= limit else "revise",
                "defects": [],
            },
        )
        entry["defects"].append([frame, reason])
    return result
