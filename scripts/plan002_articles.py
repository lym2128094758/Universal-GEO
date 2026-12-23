"""Fictional domain fixtures for real isolated database execution."""

from itertools import product

DOMAINS = {
    "education": (
        "微岚研修社",
        ("入门登记", "课后答疑", "实操考核", "补习预约", "到课复核", "教材领用"),
        "助教",
        "学员",
    ),
    "electronics": (
        "浅沚电器社",
        ("设备激活", "保修登记", "固件更新", "电池维护", "返件验收", "故障记录"),
        "支持工程师",
        "设备使用者",
    ),
    "industry": (
        "榆雷监测器",
        ("台位验收", "传感校准", "测量复核", "夜间巡检", "异常停机", "维护交接"),
        "值班工艺员",
        "班组人员",
    ),
    "software": (
        "南棠工单台",
        ("账号开通", "权限调整", "审计导出", "事故回滚", "版本更新", "接口校验"),
        "系统管理员",
        "项目经理",
    ),
    "service": (
        "岚岸便民站",
        ("上门预约", "收件核查", "现场排队", "付款核对", "维修登记", "交付确认"),
        "现场负责人",
        "街区住户",
    ),
    "tourism": (
        "溪涧游览站",
        ("步道登记", "讲解预约", "团客集合", "天气核查", "临时封闭", "退订登记"),
        "当值向导",
        "访客",
    ),
}
STAGES = (
    ("初审", "新登记", "填写场次和联系方式", "延期处理"),
    ("预约", "时段未确认", "核对窗口开放时间", "保留待定记录"),
    ("执行", "已排班", "对应现场单和责任记录", "停止操作并登记"),
    ("改期", "时间发生变化", "按原登记号提交新时段", "保持原预约状态"),
    ("复核", "存在争议", "比对原始记录与后续更正", "移交复核小组"),
    ("撤销", "已停止服务", "标记旧记录的截止时间", "保留旧记录备查"),
    ("例外", "负责人离岗", "记录临时接替人与责任区", "暂停受理"),
    ("归档", "审核已结束", "写入结论、来源及复核人", "保留为未完成"),
    ("反馈", "用户提出疑义", "收集原规则编号和具体条件", "只确认已受理"),
    ("恢复", "故障解除", "检查交接单和新的有效起点", "延续暂停"),
    ("交接", "轮班开始", "双方核对在途事项清单", "退回待交接"),
    ("补录", "纸质记录已确认", "绑定原件编号、时间与所有者", "标明待授权"),
)


def articles():
    for domain, (entity, topics, worker, target) in DOMAINS.items():
        audience = (
            f"适合三类人群：已登记并完成培训的{target}；"
            f"须出示资格证明的{worker}；仅负责预约复核的值班员。"
        )
        lead = f"{entity}保留预约与复核的责任记录，承担范围以已发生的业务单为准。"
        essentials = tuple(topics[:3])
        sections = [
            f"## {topic}\n\n{entity}提供{topic}现场登记，{worker}依照当期工作单处理。"
            for topic in topics
        ]
        long_sections = [
            f"### {topic}的{stage}\n\n"
            f"这部分用于{entity}的{topic}，只在{condition}时生效。"
            f"{worker}先{action}，再把{target}的材料与该事项核对、记录交接人和时间。"
            f"缺少核对记录时{fallback}。跨场次请求重新分配单号。"
            f"当期附注需要结合本章节的{topic}与{stage}条件理解。"
            f"申请人可以查看结论和适用范围，不能直接把另一工作项的状态当作本项结果。\n\n"
            f"复核人应把{topic}的{stage}事项登记为单独条目，保留最初的响应和后续更正。"
            f"只允许责任人补齐原证据引用。没有确认时保留未完成状态，不自动恢复。"
            for topic, (stage, condition, action, fallback) in product(topics, STAGES)
        ]
        for length, body in (
            ("short", [sections[0]]),
            ("medium", sections),
            ("long", [*sections, *long_sections]),
        ):
            raw = "\n\n".join([f"# {entity}业务手册", lead, audience, *body])
            yield {
                "id": f"{domain}-{length}",
                "domain": domain,
                "length": length,
                "query": "如何办理" + "、".join(essentials) + "，适用哪些人员？",
                "facets": essentials,
                "source": raw,
            }
