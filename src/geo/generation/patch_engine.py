"""Source-byte coordinates and typed, chained patch application."""

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from difflib import SequenceMatcher
from hashlib import sha256
from uuid import UUID, uuid5

from geo.application.content_errors import ContentError
from geo.document_processing.frozen_blocks import Edit, Freeze, verify_edits
from geo.document_processing.ir import DocumentIR, parse_document
from geo.generation.generation_models import EditProposal


def fail(code: str, message: str) -> ContentError:
    return ContentError(409, code, message)


def sha(content: bytes) -> str:
    return sha256(content).hexdigest()


@dataclass(frozen=True)
class Amount:
    inserted: int = 0
    deleted: int = 0
    replaced: int = 0
    changed: int = 0
    added: int = 0
    net: int = 0


def measure(before: str, after: str) -> Amount:
    net = len(after) - len(before)
    # Trim identical outer context first so repetitive paragraphs retain a
    # precise inserted prefix/suffix instead of looking like a full replacement.
    left = 0
    common = min(len(before), len(after))
    while left < common and before[left] == after[left]:
        left += 1
    right = 0
    while right < common - left and before[-right - 1] == after[-right - 1]:
        right += 1
    before = before[left : len(before) - right]
    after = after[left : len(after) - right]
    put = remove = replaced = changed = added = 0
    for action, a, b, c, d in SequenceMatcher(None, before, after).get_opcodes():
        if action == "equal":
            continue
        left, right = b - a, d - c
        put += right if left == 0 else 0
        remove += left if right == 0 else 0
        replaced += max(left, right) if left and right else 0
        changed += max(left, right)
        added += max(0, right - left)
    return Amount(put, remove, replaced, changed, added, net)


@dataclass(frozen=True)
class Patch:
    patch_id: str
    plan_id: str
    strategy_id: str
    operation_id: str
    operation_version: str
    executor_id: str
    executor_version: str
    step_order: int
    block_id: str
    source_version_id: str
    original_byte_start: int
    original_byte_end: int
    original_content_sha256: str
    expected_current_sha256: str
    replacement_sha256: str
    action: str
    before: str
    after: str
    amount: dict
    cited_fact_ids: list[str]


class PatchBook:
    def __init__(self, raw: bytes, ir: DocumentIR, archive: dict, run: UUID) -> None:
        self.raw = raw
        self.ir = ir
        self.archive = archive
        self.run = run
        self.blocks = {row["block_id"]: row for row in archive["blocks"]}
        self.states: dict[str, bytes] = {}
        self.appended: dict[str, bytes] = {}
        self.patches: list[Patch] = []
        if sha(raw) != archive["source_content_sha256"] or ir.content_sha256 != sha(
            raw
        ):
            raise fail("ERR_GENERATION_SOURCE_STALE", "Source does not match the plan.")
        if ir.input_format == "html":
            raise fail("ERR_GENERATION_HTML_READ_ONLY", "HTML is read-only.")
        self.freezes = self._freezes()

    def _freezes(self) -> tuple[Freeze, ...]:
        stamp = datetime.now(UTC)
        return tuple(
            Freeze(
                UUID(k),
                self.ir.article_version_id,
                UUID(k),
                row["byte_start"],
                row["byte_end"],
                row["sha256"],
                "archived plan",
                "WP11",
                stamp,
            )
            for k, row in self.blocks.items()
            if row["access"] == "FROZEN" and row["byte_start"] is not None
        )

    def current(self, key: str) -> bytes:
        if key in self.states:
            return self.states[key]
        row = self.blocks[key]
        piece = self.raw[row["byte_start"] : row["byte_end"]]
        if row["access"] != "EDITABLE" or sha(piece) != row["sha256"]:
            raise fail("ERR_GENERATION_TARGET_PROTECTED", "Target is frozen or stale.")
        return piece

    def stage(
        self,
        proposal: EditProposal,
        slot: dict,
        executor_id: str,
        executor_version: str,
        cited: list[str],
        expected_sha256: str,
    ) -> Patch:
        key = str(proposal.block_id)
        if key not in slot["target_block_ids"] or key not in self.blocks:
            raise fail(
                "ERR_GENERATION_TARGET_FORBIDDEN", "Target is outside the bound slot."
            )
        row = self.blocks[key]
        current = self.current(key)
        if sha(current) != expected_sha256:
            raise fail(
                "ERR_GENERATION_SOURCE_STALE", "Patch current-content anchor is stale."
            )
        replacement = proposal.new_text.encode("utf-8")
        if proposal.action == "insert_after":
            if (
                not row["insertion_after"]
                or slot["kind"] != "insert_after"
                or key in self.appended
            ):
                raise fail(
                    "ERR_GENERATION_TARGET_FORBIDDEN",
                    "Insertion boundary is unavailable.",
                )
            newline = (
                b"\r\n" if self.raw[row["byte_end"] :].startswith(b"\r\n") else b"\n"
            )
            replacement = newline * 2 + replacement
            before = ""
            self.appended[key] = replacement
        elif slot["kind"] != "insert_after" and key not in self.appended:
            before = current.decode()
            self.states[key] = replacement
        else:
            raise fail(
                "ERR_GENERATION_ACTION_FORBIDDEN",
                "Patch action does not match the slot.",
            )
        after = replacement.decode()
        amount = measure(before, after)
        if not amount.changed:
            raise fail("ERR_GENERATION_EMPTY", "Patch does not modify the target.")
        patch = Patch(
            str(uuid5(self.run, f"{slot['step_order']}:{key}")),
            self.archive["plan"]["plan_id"],
            slot["strategy_id"],
            slot["operation_id"],
            slot["operation_version"],
            executor_id,
            executor_version,
            slot["step_order"],
            key,
            str(self.ir.article_version_id),
            row["byte_start"],
            row["byte_end"],
            row["sha256"],
            expected_sha256,
            sha(replacement),
            proposal.action,
            before,
            after,
            asdict(amount),
            cited,
        )
        self.patches.append(patch)
        return patch

    def finish(self) -> bytes:
        edits = tuple(
            sorted(
                [
                    (
                        Edit(
                            self.blocks[k]["byte_start"],
                            self.blocks[k]["byte_end"],
                            self.states[k] + self.appended.get(k, b""),
                        )
                        if k in self.states
                        else Edit(
                            self.blocks[k]["byte_end"],
                            self.blocks[k]["byte_end"],
                            self.appended[k],
                        )
                    )
                    for k in self.states.keys() | self.appended.keys()
                ],
                key=lambda edit: (edit.start, edit.end),
            )
        )
        parts = []
        cursor = 0
        for edit in edits:
            if edit.start < cursor:
                raise fail(
                    "ERR_GENERATION_PATCH_OVERLAP", "Original patch regions overlap."
                )
            parts.extend((self.raw[cursor : edit.start], edit.replacement))
            cursor = edit.end
        output = b"".join([*parts, self.raw[cursor:]])
        verify_edits(self.raw, self.ir, self.freezes, edits, output)
        # Check the protected spans independently using positions shifted by the
        # verified patch chain. Intersecting edits were already rejected.
        for freeze in self.freezes:
            shift = sum(
                len(edit.replacement) - (edit.end - edit.start)
                for edit in edits
                if edit.end <= freeze.byte_start
            )
            original = self.raw[freeze.byte_start : freeze.byte_end]
            if output[freeze.byte_start + shift : freeze.byte_end + shift] != original:
                raise fail("ERR_GENERATION_FREEZE_CHANGED", "A frozen range changed.")
        return output


def parse_source(raw: bytes, record, archive: dict) -> DocumentIR:
    parser = archive.get("parser_version")
    if not parser:
        # Pre-R1 plans persisted the WP08-1 block UUID namespace.
        ids = {block["block_id"] for block in archive["blocks"]}
        for candidate in ("wp08-ir-1", "wp08-ir-2"):
            ir = parse_document(
                raw,
                record.input_format,
                version_id=record.article_version_id,
                tenant_id=record.tenant_id,
                source_uri=record.raw_object_uri,
                parser_version=candidate,
            )
            if ids == {str(block.block_id) for block in ir.blocks}:
                return ir
        raise fail(
            "ERR_GENERATION_SOURCE_STALE", "Block parser binding cannot be reproduced."
        )
    return parse_document(
        raw,
        record.input_format,
        version_id=record.article_version_id,
        tenant_id=record.tenant_id,
        source_uri=record.raw_object_uri,
        parser_version=parser,
    )


def reproduce(book: PatchBook, records: list[dict]) -> bytes:
    slots = {slot["step_order"]: slot for slot in book.archive["slots"]}
    for record in records:
        step, key = record["step_order"], record["block_id"]
        content = record["after"]
        if record["action"] == "insert_after":
            # The stored insertion includes the layout delimiter added by stage.
            marker = "\r\n" if content.startswith("\r\n") else "\n"
            content = content.removeprefix(marker * 2)
        actual = book.stage(
            EditProposal(block_id=key, action=record["action"], new_text=content),
            slots[step],
            record["executor_id"],
            record["executor_version"],
            record["cited_fact_ids"],
            record["expected_current_sha256"],
        )
        if asdict(actual) != record:
            raise fail(
                "ERR_GENERATION_PATCH_STALE",
                "Persisted patch anchor or audit fields do not match.",
            )
    check_budget(book.archive, book.patches)
    return book.finish()


def check_budget(archive: dict, patches: list[Patch]) -> dict:
    caps = archive["budget"]
    total_changed = sum(p.amount["changed"] for p in patches)
    total_added = sum(p.amount["added"] for p in patches)
    for slot in archive["slots"]:
        within = [p for p in patches if p.step_order == slot["step_order"]]
        if (
            sum(p.amount["changed"] for p in within)
            > slot["budget"]["max_changed_chars"]
            or sum(p.amount["added"] for p in within)
            > slot["budget"]["max_added_chars"]
        ):
            raise fail("ERR_GENERATION_BUDGET", "An operation exceeded its budget.")
    original = archive["source_codepoints"]
    if total_changed * 10000 > original * caps["edit"] or total_added > caps["added"]:
        raise fail("ERR_GENERATION_BUDGET", "Cumulative edit budget exceeded.")
    return {
        "changed_codepoints": total_changed,
        "added_codepoints": total_added,
        "inserted_codepoints": sum(p.amount["inserted"] for p in patches),
        "deleted_codepoints": sum(p.amount["deleted"] for p in patches),
        "replaced_codepoints": sum(p.amount["replaced"] for p in patches),
        "net_codepoints": sum(p.amount["net"] for p in patches),
        "edit_ratio": total_changed / original if original else None,
        "paid_calls": 0,
        "actual_api_cost_cny": 0,
    }
