"""Local Studio reviewer gate. No public API credentials or publication permissions."""

import base64
import io
import json
import os
import re
import secrets
import zipfile
from xml.sax.saxutils import escape

from geo.build_strategy import fingerprint
from geo.studio.core002_patch import check
from geo.studio.store import Conflict

MODES = {
    "保真": "保持原句，只允许分段或提取原句。",
    "语义": "只改指定原句的表达，不引入新主张。",
    "结构": "可提出章节重排建议，跨段改变仅作预览，不得新增事实。",
}
STYLE = ("简洁", "专业", "结构化", "分段", "修订")


def instructions(plan, ticket, mode, style):
    if mode not in MODES or style not in STYLE:
        raise ValueError("模式无效")
    units = [u for u in plan["actions"] if u["slot"] in ticket["slots"]]
    brief = {
        "目标": plan["purpose"],
        "界限": MODES[mode],
        "诊断": "所选原句与问题存在词面重合，不能据此推断缺少事实。",
        "策略顺序": [[u["ordinal"], u["operation"], u["why"]] for u in units],
        "预算": "每槽一句，不合并，不改变其他段落。",
        "事实白名单": ticket["example"],
        "来源": "仅限对应原句，保留条件、日期、数值单位和原有引用。不得虚构缺失的来源。",
        "自查": "逐项核对主体、否定、范围与例外，不确定时退回原句。",
        "交付": ticket["instruction"],
    }
    if style == "简洁":
        return MODES[mode] + ticket["instruction"]
    if style == "结构化":
        return json.dumps(brief, ensure_ascii=False, indent=2)
    if style == "修订":
        brief["修订"] = "先检查上次退回原因，恢复无依据的差异，再输出完整槽数组。"
    if style == "分段":
        brief["分段"] = [f"第{u['ordinal']}槽，仅核对本句 {u['text']}" for u in units]
    return "\n".join(
        k + "　" + (v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
        for k, v in brief.items()
    )


def render(text, fmt):
    if fmt in ("txt", "md"):
        return text.encode("utf8")
    if fmt != "docx":
        raise ValueError("不支持的文件格式")
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", text):
        raise ValueError("无效控制符")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        )
        z.writestr(
            "_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        )
        paragraphs = "".join(
            '<w:p><w:r><w:t xml:space="preserve">' + escape(line) + "</w:t></w:r></w:p>"
            for line in text.split("\n")
        )
        z.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
            + paragraphs
            + "<w:sectPr/></w:body></w:document>",
        )
    return out.getvalue()


def proof(plan, body, doc):
    t = plan["retained"]
    if (
        plan["frozen"]
        or doc["format"] not in ("text", "markdown")
        or re.search(r"(?m)^[ \t]*(?:[#>*|~-]|\d+[.)])|[<>\x60|\[\]]", t)
    ):
        return None
    for u in plan["actions"]:
        a, b = u["span"]
        q = u["query"]
        if not re.fullmatch(r"[\u3400-\u9fffA-Za-z0-9，、 ]{2,90}[？?]", q) or q in t:
            continue
        expected = t[:a] + "\n\n问：" + q + "\n答：" + u["text"] + "\n\n" + t[b:]
        if (
            body == expected
            and u["text"] == t[a:b]
            and check(t, body, plan["queries"]) == ("PASS", "SAME_ORDER", "PASS")
        ):
            return u
    return None


def reviewer(space, p):
    actor = os.getenv("GEO_STUDIO_REVIEWER", "")
    code = os.getenv("GEO_STUDIO_REVIEW_CODE", "")
    if (
        not actor
        or os.getenv("GEO_STUDIO_REVIEW_SPACE") != space
        or len(code) < 24
        or not secrets.compare_digest(code.encode(), str(p.get("code", "")).encode())
    ):
        raise PermissionError("需要本项目核验身份")
    return actor


def change(st, s, plan, doc, p, append):
    key = plan["task"]
    kind = "engine_review"
    name = key + ".draft"
    rows = st.read(s, kind, name)
    base = rows[0]["revision"] if rows else 0
    if p["action"] == "get_revision":
        return rows[0] if rows else {"revision": 0}
    if type(p.get("base")) is not int or p["base"] != base:
        raise Conflict("草稿有更新，请重新读取")
    if p["action"] == "revise":
        body = p["text"]
        if (
            not isinstance(body, str)
            or not body.strip()
            or len(body) > 60000
            or doc["format"] == "html"
        ):
            raise ValueError("无法安全编辑")
        gate, reason, wp = check(plan["retained"], body, plan["queries"])
        match = proof(plan, body, doc)
        state = (
            "BLOCKED"
            if gate == "BLOCK" or wp == "BLOCKED"
            else "PENDING"
            if match
            else "INSUFFICIENT_EVIDENCE"
        )
        row = {
            "task": key,
            "source": plan["source"],
            "digest": fingerprint(body),
            "text": body,
            "status": state,
            "gate": gate,
            "wp13": wp,
            "reason": reason,
            "slot": match["slot"] if match else None,
            "training": False,
        }
    else:
        actor = reviewer(s, p)
        if not rows:
            raise PermissionError()
        prev = rows[0]["body"]
        if (
            prev["status"] not in ("PENDING", "INSUFFICIENT_EVIDENCE")
            or p.get("digest") != prev["digest"]
            or not str(p.get("reason", "")).strip()
        ):
            raise PermissionError()
        row = prev | {
            "actor": actor,
            "reason": str(p["reason"])[:500],
            "status": "RETURNED",
        }
        if p["action"] == "approve_revision":
            u = proof(plan, prev["text"], doc)
            if (
                not u
                or prev["status"] != "PENDING"
                or p.get("confirm") is not True
                or prev["slot"] != u["slot"]
                or fingerprint(prev["text"]) != prev["digest"]
            ):
                raise PermissionError()
            row["status"] = "APPROVED"
            st.save(
                s,
                "article",
                plan["name"],
                doc | {"text": prev["text"]},
                plan["revision"],
            )
            append(
                plan
                | {
                    "state": "SAVED_REVIEWED",
                    "saved": prev["text"],
                    "attestation": base + 1,
                }
            )
        elif p["action"] != "return_revision":
            raise PermissionError()
    st.save(s, kind, name, row, base)
    return {"revision": base + 1, "body": row}


def export_file(data, fmt):
    return {"file": base64.b64encode(render(data, fmt)).decode("ascii"), "format": fmt}
