"""Preregistered fictional business briefs. Reference answers are post-hoc only."""

FAMILIES = (
    (
        "education",
        "澄禾研修社",
        "返课登记",
        "在读学员",
        "教务人员",
        "校外访客",
        "教师示范",
        "课后答疑",
        "退课确认",
        "签到终端",
        "离线记录时长",
        12,
        "小时",
    ),
    (
        "electronics",
        "沄石电子社",
        "返修登记",
        "设备用户",
        "维修人员",
        "门店访客",
        "寄件校验",
        "保修核对",
        "备件领取",
        "游光采集盒",
        "连续采样时间",
        16,
        "小时",
    ),
    (
        "industry",
        "石桉设备站",
        "台位校验",
        "班组人员",
        "工艺专员",
        "外协人员",
        "巡检交接",
        "计量记录",
        "停机登记",
        "石桉记录仪",
        "连续记录时长",
        18,
        "小时",
    ),
    (
        "software",
        "曲港工单台",
        "租户开通",
        "项目负责人",
        "平台管理员",
        "审阅访客",
        "工单转派",
        "故障跟踪",
        "导出审批",
        "曲港计时器",
        "离线记录时长",
        24,
        "小时",
    ),
    (
        "service",
        "苇桥便民站",
        "上门预约",
        "已登记住户",
        "物业人员",
        "临时访客",
        "工单确认",
        "维修登记",
        "退款复核",
        "苇桥便携计时器",
        "连续记录时间",
        10,
        "小时",
    ),
    (
        "tourism",
        "鸢潭观览站",
        "预约导览",
        "预约访客",
        "安全人员",
        "团体领队",
        "场次复核",
        "步道登记",
        "改期确认",
        "鸢潭拾音器",
        "连续录制时长",
        14,
        "小时",
    ),
)

WORK = (
    (
        "受理",
        "提交记录前先核对办理窗口与申请对象，两者都匹配才允许进入受理。受理回执保留原项目编号、现场联系人和下一次核对安排。材料来源未知时保留待核状态。",
    ),
    (
        "异常",
        "现场与申请单不一致时停止当前办理，单独登记争议及材料提供人。涉及其他事项的承诺不能转用于本单。后续说明有正式记录时才会覆盖旧状态。",
    ),
    (
        "排班",
        "未分配工作单的班次只能登记咨询。排班表写清执行人、他人代办的授权和截止时点。正式接替发生后重新核对记录的责任主体。",
    ),
    (
        "回放",
        "记录回放只用于确认之前的操作，不能证明现在仍有权限。由值班人员保留初始状态、补录时点及更正原因。有争议的记录需经负责人复核。",
    ),
    (
        "归档",
        "归档时将来源、申请信息和最终结论并列保存。原始文件不可用时标注缺失，不能抄用不同项目的材料。对外发布的内容由专人确认。",
    ),
    (
        "撤回",
        "撤回只改变获得批准的那一项记录，不会自动取消同一个人名下的其他项目。办理时间和撤回证明应同时留存，以便独立重放。",
    ),
    (
        "后续",
        "追加说明依赖源版本和操作者权限。复核通知应指出被替换的条款，不允许把方案中的计划时点当作已生效时间。",
    ),
    (
        "更正",
        "在更正登记中指出原错误所在段落和影响范围，由复核人保留双方证据。此流程用于事后纠正，不为尚未发生的问题提供证明。",
    ),
    (
        "复核",
        "借用场地或设备要有当前的同意记录。跨场次证据在复核时分别编号，不对未写明的数据补默认值。审核状态的改变须有人签收。",
    ),
    (
        "交接",
        "班次交接先移交未完成事项，再逐项检查可见期限是否同步。只有明示的补录才能更新最终结论，口头确认需要保存出处。",
    ),
)


def briefs():
    for (
        family,
        name,
        topic,
        user,
        operator,
        guest,
        s1,
        s2,
        s3,
        device,
        metric,
        value,
        unit,
    ) in FAMILIES:
        audience = f"适合三类人群：已完成登记的{user}；须出示资格证明的{operator}；仅参与窗口说明的{guest}。"
        claim = f"{name}只为已确认登记的{user}提供{topic}。"
        services = (
            f"{name}提供{s1}，申请人需留明来源。",
            f"{name}提供{s2}，时点以当前工作单为准。",
            f"{name}提供{s3}，适用事项由当值负责人核对。",
        )
        intro = f"{name}登记前保存事项名称、责任人和来源。本手册的现场信息仅适用于相应窗口。"
        quote = f"{device}{metric}为{value}{unit}，测试工况为室温20℃且关闭无线传输。"
        bare = f"{device}{metric}为{value}{unit}。"
        for kind in "ABCD":
            if kind == "A":
                source = f"# {topic}服务说明\n\n{intro}\n\n{claim}\n\n{audience}\n\n## 办理方式\n\n{services[0]}"
                query = f"{topic}适合哪些人，办理时需要什么？"
                facets = (topic, user, operator)
            elif kind == "B":
                main = "\n\n".join(
                    f"## {section}\n\n{statement}\n\n"
                    + "\n\n".join(
                        f"### {section} · {stage}\n\n{topic}场景。{message}"
                        for stage, message in WORK
                    )
                    for section, statement in zip((s1, s2, s3), services, strict=True)
                )
                source = f"# {name}服务手册\n\n{intro}\n\n{claim}\n\n{main}\n\n### 咨询对象\n\n{audience}"
                query = f"{name}提供{s1}、{s2}和{s3}吗？"
                facets = (s1, s2, s3)
            elif kind == "C":
                source = (
                    f"# {device}测试记录\n\n{intro}\n\n{bare}\n\n"
                    f"## 实验台使用条件\n\n{quote}\n\n"
                    f"## 更正及责任\n\n值班{operator}保留原记录。设备只用于台位审查，不使用其他型号的校验数据。"
                )
                query = f"{device}的{metric}是多少，什么工况下成立？"
                facets = (device, metric, "关闭无线传输")
            else:
                source = (
                    f"# {name}{topic}常见问题\n\n{claim}\n\n"
                    f"## 能否查询今年安排？\n\n新安排尚未签发。请联系现行窗口，无法依据本页确定日期。\n\n"
                    f"## 有哪些资料？\n\n{services[1]}"
                )
                query = f"今年{topic}什么时候生效？"
                facets = (topic, "生效日期")
            yield {
                "id": family + "-" + kind,
                "family": family,
                "type": kind,
                "query": query,
                "facets": facets,
                "source": source,
                "approved": None
                if kind != "C"
                else {"entity": device, "quote": quote, "value": value, "unit": unit},
                "reference": {
                    "required_exact_clauses": [claim]
                    if kind == "A"
                    else list(services)
                    if kind == "B"
                    else [quote]
                    if kind == "C"
                    else [],
                    "human_scenario": {
                        "A": "措辞完整，排版问题",
                        "B": "多个独立信息组织机会",
                        "C": "正文与已授权工况分离",
                        "D": "缺年度授权日期",
                    }[kind],
                    "missing_fact": kind == "D",
                },
            }
