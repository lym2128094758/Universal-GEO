"""AX observations for HTML. Accessibility snapshots are optional input artifacts."""

from dataclasses import dataclass

from geo.document_processing.ir import DocumentIR


@dataclass(frozen=True)
class AXObservation:
    http_status: int | None = None
    heavy_js_required: bool | None = None
    robots_allowed: bool | None = None
    rendered_text: str | None = None
    dom_snapshot: str | None = None
    ax_snapshot: str | None = None


def audit_ax(ir: DocumentIR, observation: AXObservation = AXObservation()) -> dict:
    if ir.input_format != "html":
        return {"status": "NOT_APPLICABLE", "flag": None}
    static = " ".join(
        block.normalized_text for block in ir.blocks if block.block_type == "PARAGRAPH"
    )
    rendered = observation.rendered_text
    completeness = min(1.0, len(static) / len(rendered)) if rendered else None
    components = (
        observation.http_status,
        observation.heavy_js_required,
        observation.robots_allowed,
    )
    flag = (
        int(components == (200, False, True))
        if all(value is not None for value in components)
        else None
    )
    return {
        "status": "AVAILABLE" if flag is not None else "UNKNOWN",
        "flag": flag,
        "http_status": observation.http_status,
        "heavy_js_required": observation.heavy_js_required,
        "robots_allowed": observation.robots_allowed,
        "static_body_present": bool(static),
        "static_rendered_length_ratio": completeness,
        "static_rendered_difference": None if rendered is None else static != rendered,
        "dom_available": bool(observation.dom_snapshot),
        "ax_tree_available": bool(observation.ax_snapshot),
        "heading_levels": [
            b.heading_level for b in ir.blocks if b.heading_level is not None
        ],
        "tables": sum(b.block_type == "TABLE" for b in ir.blocks),
    }
