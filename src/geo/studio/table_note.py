"""Authorize annotations on a parameter table accepted on the preceding version."""

from geo.build_strategy import fingerprint
from geo.build_strategy.engine import conditioned_reading
from geo.build_strategy.parameter_matrix import (
    PUBLIC_COMPARISON_SPEC,
    conditioned_headings,
    matches_comparison_source,
    parse_matrix,
)
from geo.build_verify.table_projection import (
    independently_project,
    independently_project_matrix,
)


def parameter_source(facts, paragraph, version):
    """Resolve a full parameter paragraph and the same-version comparison record."""
    numeric = [
        fact
        for fact in facts
        if fact["kind"] == "numeric_spec"
        and not fact.get("fragment")
        and fact["quote"] == fact["subject"] + fact["value"]
        and fact["quote"] in paragraph
    ]
    ordered = sorted(numeric, key=lambda fact: paragraph.index(fact["quote"]))
    if (
        not 2 <= len(ordered) <= 6
        or "".join(f["quote"] for f in ordered) != paragraph
        or len({f["subject"] for f in ordered}) != len(ordered)
    ):
        return [], []
    provenance = {(f["source_id"], f.get("source_version")) for f in ordered}
    if len(provenance) != 1:
        return [], []
    summaries = [
        f
        for f in facts
        if f["kind"] == "tier_AB_unique_fact"
        and f.get("exclusive") is True
        and not f.get("fragment")
        and f["value"] == f["quote"] == f["subject"] + "参数对比：" + paragraph
        and f.get("source_version") is not None
        and (f["source_id"], f.get("source_version")) in provenance
    ]
    if len(summaries) != 1:
        return [], []
    return [f | {"version": version} for f in ordered], [
        summaries[0] | {"version": version}
    ]


def matrix_source(facts, paragraph, version):
    matrix = parse_matrix(paragraph)
    if matrix is None:
        return None
    found = [
        fact
        for fact in facts
        if fact.get("source_version") and matches_comparison_source(fact, paragraph)
    ]
    if len(found) != 1:
        return None
    return found[0] | {"version": version}, matrix.owners


def accepted_table(store, space, name, revision, doc, scope, facts):
    execution = doc.get("execution_id")
    if revision < 2 or not isinstance(execution, str) or not execution:
        return None
    rows = store.read(space, "flow_run", execution)
    reviews = store.read(space, "flow_feedback", execution)
    if not rows or not reviews:
        return None
    run, review = rows[0]["body"], reviews[0]["body"]
    if (
        run["execution_id"] != execution
        or run["name"] != name
        or run["scope"] != scope
        or run["revision"] != revision - 1
        or not run["rounds"]
        or review["action"] != "accept"
        or review["round"] != 1
        or review["result_revision"] != revision
    ):
        return None
    step = run["rounds"][0]
    proof = step.get("postcheck", {})
    binding = step.get("prerequisite", {})
    current = doc["text"]
    if (
        step["operation"] != "OP_04A"
        or step["verdict"] != "PASS"
        or step["text"] != current
        or step["frozen"] != doc["frozen"]
        or proof.get("operation") != "WP13_PARAMETER_TABLE"
        or proof.get("status") != "PASS"
        or proof.get("candidate_sha256") != fingerprint(current)
        or binding.get("operation") not in ("OP_13A", "PUBLIC_COMPARISON_SOURCE")
        or binding.get("status") != "BOUND"
    ):
        return None
    originals = store.rows(
        """SELECT body FROM geo_studio.records
        WHERE space=:space AND kind='article' AND name=:name AND revision=:rev""",
        space=space,
        name=name,
        rev=revision - 1,
    )
    if not originals:
        return None
    source = originals[0]["body"]["text"]
    source_sha = fingerprint(source)
    if source != run["original"] or binding.get("source_sha256") != source_sha:
        return None
    matrix = bool(proof.get("dimensions"))
    expected_binding = "OP_13A"
    if matrix:
        patches = step.get("patches", [])
        if len(patches) != 1:
            return None
        (patch,) = patches
        start, end = patch["start"], patch["end"]
        if not (
            0 <= start < end <= len(source)
            and patch["before"] == source[start:end]
            and source[:start] + patch["after"] + source[end:] == current
        ):
            return None
        resolved = matrix_source(facts, source[start:end], source_sha)
        if resolved is None:
            return None
        summary, _ = resolved
        if summary["kind"] == PUBLIC_COMPARISON_SPEC:
            expected_binding = "PUBLIC_COMPARISON_SOURCE"
        projection = independently_project_matrix(source, patch, (summary["quote"],))
        if (
            projection is None
            or list(projection.dimensions) != proof["dimensions"]
            or projection.unspecified_count != proof.get("unspecified_count")
        ):
            return None
        summary_ids = ids = [summary["fact_id"]]
    else:
        projection = independently_project(
            source, current, (f["quote"] for f in facts if f["kind"] == "numeric_spec")
        )
        if projection is None:
            return None
        left = projection.source_spans[0][0]
        numeric, summaries = parameter_source(
            facts, source[left : projection.start], source_sha
        )
        if not numeric:
            return None
        summary_ids = [f["fact_id"] for f in summaries]
        ids = [f["fact_id"] for f in numeric] + summary_ids
    if (
        (projection.start, projection.end) != (proof.get("start"), proof.get("end"))
        or [list(span) for span in projection.source_spans] != proof.get("source_spans")
        or binding.get("operation") != expected_binding
        or binding.get("fact_ids") != summary_ids
        or step["fact_ids"] != ids
    ):
        return None
    return {
        "operation": "OP_04A",
        "status": "ACCEPTED",
        "execution_id": execution,
        "source_revision": revision - 1,
        "accepted_revision": revision,
        "candidate_sha256": proof["candidate_sha256"],
        "fact_ids": ids,
        **({"matrix": True} if matrix else {}),
        "start": projection.start + 2,
        "end": projection.end,
    }


def note_query(query, owner, metric):
    return query.startswith((owner + metric, owner + "的" + metric))


def _note_readings(facts, origin):
    by_id = {fact["fact_id"]: fact for fact in facts}
    for key in origin["fact_ids"]:
        row = by_id[key]
        if origin.get("matrix"):
            paragraph = row["quote"].removeprefix(row["subject"] + "参数对比：")
            matrix = parse_matrix(paragraph)
            if matrix is None:
                return
            for owner, cells in zip(matrix.owners, matrix.cells, strict=True):
                for (metric, condition), reading in zip(
                    conditioned_headings(matrix.headings), cells, strict=True
                ):
                    if reading and reading not in ("未提供", "不适用"):
                        yield owner, metric, condition, reading, row
        elif row["kind"] == "numeric_spec":
            field = conditioned_reading(row["value"])
            if field:
                yield (
                    row["subject"],
                    field["metric"],
                    field["condition"],
                    field["reading"],
                    row,
                )


def authorized_note(facts, origin, queries, version):
    """Resolve one exact note against the same active comparison source."""
    notes = [
        fact
        for fact in facts
        if fact["kind"] == "condition_spec"
        and not fact.get("fragment")
        and fact["value"] == fact["quote"]
    ]
    matches = []
    for owner, metric, bounds, reading, source in _note_readings(facts, origin):
        if not any(note_query(q, owner, metric) for q in queries):
            continue
        for fact in notes:
            if (fact["subject"], fact["source_id"], fact["source_version"]) != (
                owner,
                source["source_id"],
                source["source_version"],
            ):
                continue
            for condition in ("仅限" + bounds, "适用于" + bounds):
                expected = f"{owner}{metric}为{reading}，{condition}，来源：{source['source_id']}。"
                if fact["quote"] == expected:
                    matches.append(
                        fact
                        | {"metric": metric, "condition": condition, "version": version}
                    )
    return matches[0] if len(matches) == 1 else None
