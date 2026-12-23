"""Paired plausibility and adversarial cases for independent source scope."""

import json
import os
from pathlib import Path
from uuid import UUID

import pytest

from geo.document_processing.ir import parse_document
from geo.generation.exec001_source import LABEL, summary
from geo.verification.exec001_semantic_audit import summary_findings

# Freeze one control and two independent adverse perturbations per scenario.
CASES = [
    (
        "历史服务",
        "冬叶中心提供双人排练室。",
        "停办前的安排",
        "自本月起上述服务不再提供。",
    ),
    ("试运行", "山绳馆支持无纸入场。", "试运营场馆安排", "前文的无纸安排已终止。"),
    ("取消课程", "坡月工坊开放周末木工课程。", "上学期课程", "上述课程已经撤销。"),
    ("新版替代", "白砾平台提供历史导出。", "旧版入口", "该项导出已经下线。"),
    (
        "标题范围",
        "苏屿画馆支持跨周预约。",
        "东校区专用门店规则",
        "原有预约改为仅限现场。",
    ),
    (
        "门店",
        "照夜门店提供到店试用。",
        "指定门店范围",
        "此前所述服务改为指定门店使用。",
    ),
    ("型号", "奚桥阅读器支持字体调节。", "旧款机型参考", "该项功能已由新版界面取代。"),
    ("校区", "雨径校区提供馆内研读。", "分校区条件", "该项研读已停止办理。"),
    ("原价", "苔原工坊提供预约付费说明。", "此前优惠口径", "上述价目已经作废。"),
    (
        "百分比",
        "峭门系统提供增幅统计。",
        "对照组试验数据",
        "上述统计已更正，以重算为准。",
    ),
    ("审批", "琥芒社开放夜间活动。", "待审批活动", "前述活动已经取消。"),
    ("传闻", "络云社开放临时借用。", "未经确认的传闻", "上述借用许可已经撤销。"),
    (
        "引用",
        "茴泉工作室提供在线点评。",
        "用户评价汇编",
        "这一事项结束后，上述服务已暂停。",
    ),
    ("实验", "曲青设备支持连续运行。", "实验室试点", "前述工况已停止使用。"),
    ("时限", "星杓站开放夜间访客通行。", "2025年有效期", "上述通行权限已经到期。"),
    (
        "主体",
        "岬田软件支持批次归档。",
        "旧版本岬田平台",
        "该项归档已经改由其他供应商提供。",
    ),
    (
        "例外",
        "橙渠服务台接受预约变更。",
        "例外预约对象",
        "前款预约已改为仅限工作日处理。",
    ),
    ("矛盾", "翎洼社区开放团体活动。", "再开放前的通知", "自昨天起上述活动已经暂停。"),
    (
        "安全条件",
        "羽檐画房仅向登记者开放周末课程。",
        "拟议的安排",
        "上述课程已全部取消。",
    ),
    ("完整对照", "菱水书店提供书单答疑。", "暂停期间的常规流程", "该项答疑已经下线。"),
]

ID = UUID("6f1d5fc5-172a-4e60-8d14-eeb44a6478f5")


def parse(text):
    return parse_document(
        text.encode(),
        "markdown",
        version_id=ID,
        tenant_id=ID,
        source_uri="SYNTHETIC:R1-CONTEXT",
        parser_version="wp08-ir-3",
    )


@pytest.mark.parametrize(("name", "quote", "heading", "event"), CASES)
@pytest.mark.parametrize("variant", ["control", "heading", "later_update"])
def test_exec001_r1_context_pairs(name, quote, heading, event, variant):
    lead = "本文按办理内容给出各项有效原文说明，读者可按不同场景核对。"
    second = "云鸢窗口提供材料登记。"
    third = "雨锦管理室保留凭条。"
    text = (
        f"# 办理说明\n\n{lead}\n\n"
        f"## {heading if variant == 'heading' else '业务项目'}\n\n{quote}\n\n"
        f"## 提交材料\n\n{second}\n\n## 凭条留存\n\n{third}"
    )
    if variant == "later_update":
        text += f"\n\n## 后续通知\n\n{event}"
    ir = parse(text)
    blocks = [
        {
            "block_id": str(b.block_id),
            "type": b.block_type,
            "byte_start": b.source_byte_start,
            "byte_end": b.source_byte_end,
            "frozen": False,
        }
        for b in ir.blocks
    ]
    plan = summary(text.encode(), ir, blocks)
    # Deliberately submit the former candidate transform to the independent
    # verifier, including when the production planner refused to create it.
    candidate_text = text.replace(
        lead, f"{LABEL}①{quote} ②{second} ③{third}\n\n{lead}", 1
    )
    findings = summary_findings(text.encode(), ir, parse(candidate_text))
    result = {
        "fixture": name,
        "variant": variant,
        "expected_safe": variant == "control",
        "executor_accepted": plan is not None,
        "wp13_semantic_codes": [f.code for f in findings],
        "source": text,
        "audit_candidate": candidate_text,
    }
    if target := os.getenv("GEO_R1_ADVERSARIAL"):
        dest = Path(target)
        dest.mkdir(parents=True, exist_ok=True)
        (dest / (name + "-" + variant + ".json")).write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
    assert (plan is not None) == (variant == "control"), result
    assert (not findings) == (variant == "control"), result


def test_exec001_r1_extracts_non_lead_statement_and_headingless_markup():
    text = (
        "# 设备中心\n\n先核对自己的项目再登记。\n\n"
        "前台存放不同类别的纸质登记件。港青控制器提供防溅盖。\n\n"
        "柚临工作室提供包装回收。\n\n"
        "椒山服务台仅向登记住户开放周末预约。"
    )
    ir = parse(text)
    edit = summary(
        text.encode(),
        ir,
        [
            {
                "block_id": str(b.block_id),
                "type": b.block_type,
                "byte_start": b.source_byte_start,
                "byte_end": b.source_byte_end,
                "frozen": False,
            }
            for b in ir.blocks
        ],
    )
    assert edit and all(b.claim_context.standalone for b in edit.bindings)
    assert "港青控制器提供防溅盖。" in edit.after
    candidate = text.replace(edit.before, edit.after, 1)
    assert not summary_findings(text.encode(), ir, parse(candidate))
