"""Export both surfaces from their live FastAPI definitions without starting production."""

import json
import sys
from pathlib import Path

from geo.api.main import create_app
from geo.studio.api import studio


def export(out):
    lines = [
        "# API 目录",
        "",
        "工作台只监听 http://127.0.0.1:8763。工作台 POST 使用同源 JSON。请求中 space 为项目名称，revision 为绑定原稿版本。GET / 返回页面，/static/ 提供本地脚本与样式。旧 API 只列出源码注册情况，本次启动器不挂载生产入口。",
        "",
    ]
    tips = {
        "bootstrap": "项目列表、冻结目录与实验配置",
        "validate": "校验 E0–E6 设计或导入记录",
        "project": "创建或以 base 版本追加项目",
        "content": "项目内文章、证据、观测、裁决与配置",
        "versions": "查询文章历史版本",
        "save": "按 kind、name、body、base 保存版本",
        "ingest": "格式 format 与 Base64 data，保存原件并解析",
        "evidence": "按 cutoff 回放事实区间",
        "diagnose": "text、format、query，返回结构、特征与缺口",
        "decision": "指定 algorithm、budget 或 problem 运行研究求解",
        "edit": "按 mode、算法、冻结信息预览",
        "operation": "按 operation、target、start 进行隔离试运行",
        "verify_candidate": "绑定原文，按 candidate 和可选 patches 核验",
        "archived": "历史实验、逐臂、行业、检索、成本及重评",
        "observe": "导入 content、format、meta，要求本地授权",
        "life": "当前项目隔离档案",
        "lifecycle": "id、base 和 event，仅 scan、pause、review",
        "enqueue": "按 kind、payload、priority、key 提交任务",
        "jobs": "最近 100 条执行记录",
        "detail": "指定项目任务及有序事件",
        "control": "pause、resume、retry 或 cancel",
        "backup": "项目快照与临时表回读",
        "health": "读取 PG、向量扩展、存储和版本",
    }
    for name, app in (("studio", studio()), ("legacy", create_app())):
        schema = app.openapi()
        target = out / "12_工作台" / (name + ".openapi.json")
        target.write_text(
            json.dumps(schema, ensure_ascii=False, indent=2), encoding="utf8"
        )
        lines += [
            "## " + ("工作台" if name == "studio" else "已有单体服务"),
            "",
            f"完整请求结构与响应结构见 12_工作台/{target.name}。",
            "",
            "|方法|资源|用途或代码入口|参数|返回码|",
            "|---|---|---|---|---|",
        ]
        for path, methods in schema["paths"].items():
            for method, op in methods.items():
                params = [p["name"] for p in op.get("parameters", [])]
                if op.get("requestBody"):
                    params.append("JSON")
                desc = op.get("summary", "")
                if name == "studio":
                    desc = next(
                        (
                            v
                            for k, v in tips.items()
                            if op["operationId"].startswith(k + "_api_")
                        ),
                        desc,
                    )
                lines.append(
                    "|"
                    + "|".join(
                        (
                            method.upper(),
                            f"`{path}`",
                            desc,
                            ", ".join(params) or "—",
                            ", ".join(op["responses"]),
                        )
                    )
                    + "|"
                )
        lines.append("")
    lines += [
        "工作台还会返回 403（授权、来源或风险暂停）、404（项目或任务不可见）、409（版本或状态冲突）、413（超长）、422（输入不合法）。演示请求与字段见 tests/integration/test_studio_api.py。"
    ]
    (out / "03_完整API目录.md").write_text("\n".join(lines) + "\n", encoding="utf8")


if __name__ == "__main__":
    export(Path(sys.argv[1]))
