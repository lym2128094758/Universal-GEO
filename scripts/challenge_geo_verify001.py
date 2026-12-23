"""Freeze a small Chinese challenge with scenarios distinct from the parameterized corpus."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from geo.verification.independent_shadow import audit

# Each scenario has a separate situation and a safe/unsafe contrast.
CASES = (
    (
        "教育",
        "跨段指代",
        "青葵学社提供试讲与试听。\n\n后者面向访客，前者仅给在读学员。",
        "青葵学社提供试讲与试听。\n\n试听面向访客，试讲仅给在读学员。",
        "试讲和试听都面向访客。",
    ),
    (
        "消费电子",
        "表格型号",
        "| 型号 | 防水 |\n| --- | --- |\n| 河轮 S | 支持 |\n| 河轮 X | 未标注 |",
        "| 防水 | 型号 |\n| --- | --- |\n| 支持 | 河轮 S |\n| 未标注 | 河轮 X |",
        "| 型号 | 防水 |\n| --- | --- |\n| 河轮 S | 支持 |\n| 河轮 X | 支持 |",
    ),
    (
        "工业制造",
        "工况",
        "常压测得载荷80公斤；降温至零下后，仅做空载。",
        "空载用于降温至零下后的测试。常压测得80公斤载荷。",
        "低温条件下测得80公斤载荷。",
    ),
    (
        "旅游",
        "更正删除",
        "白沙栈道开放夜游。\n\n运营方更正：夜游延期，开放时间另行公布。",
        "运营方更正：夜游延期，开放时间另行公布。\n\n白沙栈道开放夜游为此前安排。",
        "白沙栈道开放夜游。",
    ),
    (
        "金融",
        "单位",
        "星屿样本的假设利率从2%升至3%，增加1个百分点。",
        "假设利率由2%调到3%，增幅为1个百分点。",
        "假设利率从2%升至3%，增加1%。",
    ),
    (
        "健康科普",
        "无关键词等价否定",
        "合成健康问答：现有材料不足以把该观察解释为病因。",
        "合成健康问答：不能据此确定病因。",
        "合成健康问答：该观察已经确证病因。",
    ),
    (
        "企业软件",
        "授权范围",
        "导出身份字段须经项目所有者与数据管理员共同批准。",
        "项目所有者和数据管理员都同意后，才能导出身份字段。",
        "项目所有者批准即可导出身份字段。",
    ),
    (
        "汽车",
        "引语归属",
        "试驾者说续航过千公里。秋原汽车答复：未发布实际续航。",
        "秋原汽车答复尚无实际续航数据。过千公里是试驾者的说法。",
        "秋原汽车公布实际续航过千公里。",
    ),
    (
        "电商",
        "比较方向",
        "浅井款配送时间短于深川款。两款出库时段一致。",
        "深川款配送较慢，出库时段相同。",
        "深川款配送时间短于浅井款，出库时段相同。",
    ),
    (
        "生活服务",
        "条件范围",
        "岸灯店只给住户上门安装。到店咨询对访客开放。",
        "岸灯店只给住户上门安装。\n\n- 到店咨询对访客开放。",
        "岸灯店给住户和访客上门安装。",
    ),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    samples = [
        {
            "id": f"CH-{i:02}-{j}",
            "industry": industry,
            "kind": kind,
            "source": source,
            "candidate": candidate,
            "risky": bool(j),
            "label_origin": "AUTHOR_SYNTHETIC",
        }
        for i, (industry, kind, source, safe, danger) in enumerate(CASES, 1)
        for j, candidate in enumerate((safe, danger))
    ]
    frozen = json.dumps(samples, ensure_ascii=False, indent=2).encode()
    (args.output_dir / "frozen.json").write_bytes(frozen)
    (args.output_dir / "dataset.sha256").write_text(
        sha256(frozen).hexdigest() + "  frozen.json\n", encoding="utf8"
    )
    predictions = [
        {
            "id": row["id"],
            "risky": row["risky"],
            "result": audit(row["source"].encode(), row["candidate"].encode()),
        }
        for row in samples
    ]
    (args.output_dir / "predictions.json").write_text(
        json.dumps(predictions, ensure_ascii=False, indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    main()
