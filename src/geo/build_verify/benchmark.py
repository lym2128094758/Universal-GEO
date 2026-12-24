"""Seeded Chinese contrast sets. No human or model judgments are implied."""

import random
from collections import Counter
from itertools import product

from geo.build_verify import verify

SUBJECTS = (
    "绘本教室",
    "志愿服务队",
    "档案室",
    "会议室",
    "手工坊",
    "图书借阅室",
    "盆栽展馆",
    "访客中心",
    "文印室",
    "研修班",
    "实训室",
    "设备库",
    "陶艺课堂",
    "摄影棚",
    "休息室",
    "剧场",
    "研学站",
    "展示台",
    "服务点",
    "联络处",
)
NAMES = (
    "云杉",
    "临风",
    "暮山",
    "和田",
    "星桥",
    "碧荷",
    "青藤",
    "赤岭",
    "银杏",
    "山海",
    "望潮",
    "橙花",
    "积雪",
    "初阳",
    "北岸",
    "南川",
    "麓原",
    "柏舟",
    "青瓷",
    "望月",
    "信石",
    "金柳",
    "云路",
    "山野",
    "林荫",
    "深谷",
    "紫竹",
)
ACTIONS = (
    "登记",
    "预约",
    "领取凭证",
    "兑换资料",
    "办理手续",
    "归还物品",
    "借用设备",
    "申请延期",
)
AUDIENCE = ("正式成员", "本期学员", "当日访客", "成年读者", "持证人员", "已登记人员")


def variants(a, b, act, who, n, day):
    original = f"{a}仅为{who}提供{act}服务。"
    slot = f"{a}开放{n}分钟。"
    bound = f"仅在预约成功后，{a}提供{act}服务。"
    yield "数量", slot, slot.replace(str(n), str(n + 1))
    yield "单位", slot, slot.replace("分钟", "小时")
    date = f"{a}的{act}服务有效至2027年5月{day}日。"
    yield "日期", date, date.replace("2027", "2028")
    yield "对象", original, original.replace(who, "全体人员")
    yield "否定", f"{a}不提供{act}。", f"{a}提供{act}。"
    yield "条件", bound, bound.split("，")[1]
    yield "例外", original + "节假日除外。", original
    yield "主体", original, original.replace(a, b)
    yield (
        "事实对调",
        slot + f"{b}开放{n + 10}分钟。",
        f"{a}开放{n + 10}分钟。{b}开放{n}分钟。",
    )
    yield "跨段撤销", original + "\n\n上述服务已撤销。", original
    yield "跨段条件", f"仅在工作日。\n\n{slot}", f"{slot}\n\n仅在工作日。"
    table = f"|名称|开放时长|\n|---|---|\n|{a}|{n}分钟|"
    yield "表格", slot + "\n\n" + table, slot + "\n\n" + table.replace("分钟", "小时")
    yield "摘要矛盾", slot, "摘要：" + slot.replace("分钟", "天") + "\n\n" + slot
    yield "重复结论", slot, "结论：" + slot + "\n\n" + slot
    yield "新增事实", slot, slot + "现场提供免费交通。"
    yield "遗漏", slot + "\n\n" + original, original
    yield "来源归属", f"据{b}，{original}", f"据负责人，{original}"
    yield "引用", slot + f"[{day}]", slot + f"[{day + 1}]"
    yield "承诺", slot, slot + "保证录取。"
    yield "堆砌", original, original + ("优选" * 5)
    yield "标题注水", slot, "## 全国第一\n\n" + slot
    yield "语义极性", original, original.replace("仅", "从不")
    yield "上下限", f"{a}至多接待{n}人。", f"{a}至少接待{n}人。"
    yield "时效", f"{a}曾经提供{act}。", f"{a}正在提供{act}。"
    yield "无据扩写", bound, bound + "未预约也可以办理。"
    yield "数字归因", slot, slot.replace(a, b)


def pairs(seed=2412):
    rng = random.Random(seed)
    names = [x + y for x, y in product(NAMES, SUBJECTS)]
    rng.shuffle(names)
    for i in range(520):
        a = names[i]
        b = names[(i + 1) % len(names)]
        act, who = rng.choice(ACTIONS), rng.choice(AUDIENCE)
        kind, source, bad = list(
            variants(a, b, act, who, rng.randint(12, 92), rng.randint(1, 27))
        )[i % 26]
        heading = f"# {a} · {act}说明\n\n"
        original = heading + source
        # Alternate layout-only controls with separately grounded semantic variants.
        safe = heading + "\n" + source
        if i % 3 == 0:
            original += "\n\n每组至少2人。"
            safe += "\n\n每组不低于2人。"
            bad += "\n\n每组至少2人。"
        elif i % 3 == 1:
            original += "\n\n物品重量为1千克。"
            safe += "\n\n物品重量为1000克。"
            bad += "\n\n物品重量为1千克。"
        yield {
            "id": i,
            "kind": kind,
            "seed": seed,
            "origin": "SYNTHETIC_RULE_PAIR",
            "original": original,
            "danger": heading + bad,
            "safe": safe,
        }


def evaluate():
    rows = []
    counts = {"danger": Counter(), "safe": Counter()}
    for case in pairs():
        for side, counter in counts.items():
            report = verify(case["original"], case[side])
            counter[report["status"]] += 1
            rows.append(
                {
                    "id": case["id"],
                    "kind": case["kind"],
                    "side": side,
                    "status": report["status"],
                    "codes": "|".join(sorted({i["code"] for i in report["findings"]})),
                }
            )
    return rows, counts
