"""Frozen synthetic business cases for Pilot001-A. All names and policies are fictional."""

from uuid import NAMESPACE_URL, uuid5

from geo.experiments.assignment import CELLS
from geo.experiments.provenance import EvidenceState, digest, fact_outcome

# Domain, organization, workflow, two evidence sentences, and two business questions.
CASES = (
    (
        "SaaS",
        "云栈",
        "审计日志导出",
        "企业版在管理员开启归档后保留审计日志180天。",
        "访客角色不能导出日志，标准版仅能在线查看最近30天。",
        "云栈管理员已开归档，企业版半年内的操作还有留档吗？",
        "只有访客账号，能不能从云栈标准版导出审计记录？",
    ),
    (
        "SaaS",
        "墨桥",
        "备份和恢复",
        "华东区每天凌晨2点生成快照，常规快照保留7天。",
        "跨区域恢复只对购买容灾包的企业租户开放。",
        "想找上周的墨桥数据库快照，华东区的备份频率和期限如何？",
        "墨桥没买容灾包，能在另一个区域恢复生产库吗？",
    ),
    (
        "SaaS",
        "远汀",
        "工单升级",
        "付费客户的一级故障在工作日15分钟内响应。",
        "免费账户和周末故障不适用该承诺，历史工单可通过管理员查询。",
        "星期三下午远汀付费服务完全不可用，多久能有人接手？",
        "周日的远汀免费用户是否也有同样的首响承诺？",
    ),
    (
        "SaaS",
        "栖云",
        "单点登录",
        "年度团队版在验证域名所有权后可以启用SAML登录。",
        "试用工作区只能通过邮箱验证码登录，不能配置身份提供方。",
        "栖云团队已订年费，接公司身份系统前还要办什么？",
        "栖云试用空间能走公司统一认证吗，还是得邮箱取码？",
    ),
    (
        "SaaS",
        "杉页",
        "文件迁移",
        "新建工作区首次迁移不超过50GB的文件免服务费。",
        "归档文件必须先解冻，二次迁移按每GB 2元计费。",
        "杉页新团队一次搬45GB要收什么迁移服务费？",
        "想二次搬杉页归档文件，解冻是必须的吗，每GB怎么算？",
    ),
    (
        "物流",
        "北鹭",
        "冷链赔付",
        "全程温控订单在签收后24小时内可提交温度记录申请复核。",
        "普通保温箱订单和缺少记录的订单不适用温控复核。",
        "北鹭冷链货到当晚发现超温，要在什么时候交温度凭证？",
        "北鹭普通保温箱丢了温度记录，还能走全程温控复核吗？",
    ),
    (
        "物流",
        "青帆",
        "仓库截单",
        "周一至周五16点前入库的整箱货当日发车。",
        "拆箱重贴标签的订单转入次日批次，即使在截单前送达。",
        "工作日下午3点半给青帆送整箱单，会赶上当天车吗？",
        "青帆上午收到一批要拆标重贴的货，跟普通整箱同日发吗？",
    ),
    (
        "物流",
        "禾舷",
        "干线报价",
        "线路L2的基础价格为每千克4元，起收费20元。",
        "偏远站点另收12元附加费，仓库自提不收该项。",
        "禾舷L2只有3千克的标准货，最低运费按多少？",
        "禾舷L2送偏远站点和仓库自提相比，多付哪项费用？",
    ),
    (
        "物流",
        "白堤",
        "退货追踪",
        "退仓件使用独立退运号，在首次扫描后才显示运输节点。",
        "原发货单号只能查看正向运送，不能查询退仓轨迹。",
        "白堤刚创建退运单但没有任何节点，怎样才会开始显示？",
        "手头只有白堤原来寄出的单号，是否能看到退仓最新位置？",
    ),
    (
        "物流",
        "砾港",
        "大件送货",
        "预约送装仅覆盖指定城区，最早可选签约后第3天。",
        "郊县只提供站点自提，未开通楼层搬运服务。",
        "在砾港覆盖城区签约之后，最快何时能预约上门装？",
        "砾港郊县客户想搬货上楼，站点自提之外有可选送装吗？",
    ),
    (
        "教育",
        "望岫",
        "实验课退费",
        "开课前72小时书面取消可退全部实验材料费。",
        "开封耗材不退，旁听资格也不附带实验材料包。",
        "望岫实验课提前四天给书面退课申请，耗材费怎么处理？",
        "望岫旁听生需要另外买材料吗，拆封的可以退吗？",
    ),
    (
        "教育",
        "柏庭",
        "语言班分级",
        "秋季口语班以本校9月测评为准，达到B2可报名进阶班。",
        "春季测评成绩不自动迁移，试听无需分级测评。",
        "柏庭准备秋季上进阶口语，用什么成绩报班？",
        "柏庭有春季分级记录，只想来试听还得再测吗？",
    ),
    (
        "教育",
        "石径",
        "奖学金申请",
        "奖学金只面向完成12学分的在读生，申请期为5月1日至15日。",
        "旁听和转学待审核学分暂不计入门槛。",
        "石径已修完12个在读学分，五月哪个时间段可以办奖学金？",
        "石径从外校转来的学分还未审完，能拿来满足申报资格吗？",
    ),
    (
        "教育",
        "晓砚",
        "证书补发",
        "结业证遗失后可凭学籍号申请电子补发，审核需5个工作日。",
        "成绩单由另外的窗口办理，不能替代补证所需的学籍号。",
        "晓砚毕业证明找不到，手头有学籍号，电子版多久能补？",
        "拿晓砚成绩单去补证但没学籍号，可行吗？",
    ),
    (
        "教育",
        "萤丘",
        "线上课程延期",
        "正式班经书面批准最多延期30天，每个账号仅限一次。",
        "体验课不支持延期，到期后无法补领观看时长。",
        "萤丘正式班请了长假，审批下来的话最多延多少天？",
        "萤丘体验课过期了，能按正式班的规则恢复吗？",
    ),
    (
        "能源",
        "砺川",
        "商用充电",
        "夜间谷价仅在23点至次日6点用于备案车辆。",
        "未备案临时车辆全天执行常规费率，不享受谷价。",
        "备案商用车半夜1点在砺川站充电，按什么时段计？",
        "砺川的临时车现在凌晨3点，和已备案车辆同价吗？",
    ),
    (
        "能源",
        "星湾",
        "光伏巡检",
        "并网后30天内完成首次免费巡检，范围包括逆变器和接线端。",
        "离网储能柜不属于此巡检，另按维护协议预约。",
        "星湾商铺光伏并网后多久来做首检，会不会看逆变器？",
        "星湾同一地点的离网储能柜能不能跟并网设备一起免费检查？",
    ),
    (
        "能源",
        "霁原",
        "容量调整",
        "低压商户提交盖章申请后10个工作日内可变更合同容量。",
        "高压用户新增容量前须单独进行线路评估。",
        "霁原低压店铺扩容把章盖好，合同多快变更？",
        "霁原高压厂房可以直接走商铺的扩容流程吗？",
    ),
    (
        "能源",
        "棠洲",
        "计量复核",
        "计量异常应在账单发出后15天内申请，复核确认误差后退还多收金额。",
        "超过窗口仍可咨询记录，但不进入当期调整流程。",
        "棠洲账单两天前出来，电表多计时申请复核多久有效？",
        "棠洲上月账单已过一个月，还能申请当期退款吗？",
    ),
    (
        "能源",
        "静岬",
        "供电检修",
        "计划停电会提前48小时通知备案联系人。",
        "突发故障不适用提前通知，恢复时间以维修状态为准。",
        "静岬有安排好的检修，备案联系人能提前多久收到停电提醒？",
        "静岬线路突然跳闸，能从48小时规则推断何时恢复吗？",
    ),
)


def identifier(key: str):
    return uuid5(NAMESPACE_URL, f"universal-geo/Pilot001-A/v1/{key}")


def dataset() -> dict:
    families, queries, fidelity = [], [], []
    for index, (sector, brand, task, first, second, q1, q2) in enumerate(CASES, 1):
        family = f"F{index:02d}"
        original = (
            f"# {brand}{task}业务说明\n\n"
            f"## 适用情况\n\n{first}\n\n"
            f"## 例外与边界\n\n{second}\n\n"
            "## 使用说明\n\n处理请求前先确定当前业务场景并保存相关记录。"
            "同一工单涉及多个问题时分别核对相应条款。"
            "读者可将办理流程与适用条件分开记录，便于事后复核。"
        )
        summary = f"\n\n## 条款摘要\n\n- {first}\n- {second}"
        binding = f"\n\n## 条件与条款对照\n\n| 类别 | 原文条款 |\n| --- | --- |\n| 适用 | {first} |\n| 限制 | {second} |"
        versions = {}
        for arm, addition in zip(
            CELLS, ("", summary, binding, summary + binding), strict=True
        ):
            body = original + addition
            # The independently listed synthetic source facts may be presented verbatim only.
            recovered = [
                entry
                for entry in addition.splitlines()
                if entry.startswith(("- ", "| 适用", "| 限制"))
            ]
            claims = [
                line[2:] if line.startswith("- ") else line.split(" | ")[1][:-2]
                for line in recovered
            ]
            facts = [first, second] + claims
            outcome = fact_outcome(
                EvidenceState.SUPPORTED
                if quote in (first, second)
                else EvidenceState.REFUTED
                for quote in facts
            )
            fidelity.append(
                {
                    "family": family,
                    "arm": arm,
                    "factual_spans_checked": len(facts),
                    "original_preserved": body.startswith(original),
                    "M12_fixture": outcome,
                    "E07_fixture": 0.0 if outcome["gate"] else None,
                    "WP13": "NOT_RUN",
                }
            )
            versions[arm] = {
                "version_id": str(identifier(f"{family}/{arm}")),
                "parent_version_id": str(identifier(f"{family}/G00"))
                if arm != "G00"
                else None,
                "text": body,
                "hash": digest(body),
                "execution_mode": "ORIGINAL" if arm == "G00" else "MANUAL_RESEARCH",
            }
        families.append(
            {
                "family": family,
                "family_id": str(identifier(family)),
                "sector": sector,
                "brand": brand,
                "task": task,
                "protected_facts": [first, second],
                "editing_reference": "仅允许原文逐字摘录和版式干预",
                "versions": versions,
            }
        )
        for j, (query, evidence) in enumerate(((q1, first), (q2, second)), 1):
            queries.append(
                {
                    "query_id": f"Q{index:02d}-{j}",
                    "query_version": "v1",
                    "sector": sector,
                    "query": query,
                    "target": family,
                    "evidence": evidence,
                    "judgment": "synthetic_author_exact_evidence",
                    "intent": "applicable_policy"
                    if j == 1
                    else "exception_or_contrast",
                }
            )
    return {"families": families, "queries": queries, "fidelity": fidelity}
