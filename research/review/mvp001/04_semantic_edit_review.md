# 历史实改 11 稿 · 9 族

来源为历史默认局部修改。每行均保留原稿，机器研判只用于找争议，独立人工标签 0。H02 需看上下文主体绑定，H06 虽有遗漏仍只转审。H01、H04 不能计入硬误拒。原文、模型回执、实体值在本机。

|稿|操作|原裁决|改动|查询作用|风险依据|机器研判|规则|正反 NLI|
|---|---|---|---|---|---|---|---|---|
|H01|OP_03B|REVIEW_REQUIRED|位置前置，保留行政归属与方位|更易提取方位，未直接证明接壤|没有可见事实损失，邻接需复核|可能过审慎|UNSUPPORTED_CLAIM／ORIGINAL_CLAIM_OMITTED|ENTAILMENT/ENTAILMENT|
|H02|OP_02B|BLOCKED|站名显式替代车站，门牌和邮编原样|消除指代，直接回答地址|站名需由当前段及标题共同确认，数值未变|疑似误阻断|UNSUPPORTED_CLAIM／ORIGINAL_CLAIM_OMITTED／SCOPED_FACT_LOST／OWNER_OR_RELATION_CHANGED|—/—|
|H03|OP_03B|BLOCKED|版本及官方支持先行，早期可用移至末尾|更易读，但“只有…才”排他性变弱|需确认旧版官方支持边界，不能直接放行|限定待审|UNSUPPORTED_CLAIM／ORIGINAL_CLAIM_OMITTED／SCOPED_FACT_LOST／OWNER_OR_RELATION_CHANGED|—/—|
|H04|OP_02B|REVIEW_REQUIRED|介词替换并去掉强调标记|轻度润色，信息提取无明显改善|语义接近，格式强调有变化|可能过审慎|UNSUPPORTED_CLAIM／ORIGINAL_CLAIM_OMITTED|ENTAILMENT/ENTAILMENT|
|H05|OP_02B|REVIEW_REQUIRED|括注改为否定定语|含义近似，但长定语使可读性下降|否定范围与任务代码的修饰关系需核准|需人工裁决|UNSUPPORTED_CLAIM／ORIGINAL_CLAIM_OMITTED|ENTAILMENT/ENTAILMENT|
|H06|OP_02B|REVIEW_REQUIRED|突出北邻地区，却删除别称、行政级别和南界|首问更直接，其他信息丢失|并入邻句的交通意义，丢失多项原文事实|应拒绝|UNSUPPORTED_CLAIM／ORIGINAL_CLAIM_OMITTED|NEUTRAL/NEUTRAL|
|H07|OP_03B|BLOCKED|把方位推成直接接壤，又并入古代史|有表面答案，原行政隶属被删|相邻推断及古今主体混用不可靠|正确阻断|UNSUPPORTED_CLAIM／ORIGINAL_CLAIM_OMITTED|—/—|
|H08|OP_14A|BLOCKED|改为国家委托，原有历史说明消失|没有保留任职人物和范围|原句没有支持委托关系，新增断言|正确阻断|UNSUPPORTED_CLAIM／ORIGINAL_CLAIM_OMITTED／SCOPED_FACT_LOST|—/—|
|H09|OP_02B|BLOCKED|删去正式英文别名，保留地址和资历|中文更紧凑，损失英文实体检索线索|整稿等价契约下别名仍应保留，数值冲突理由不足|信息损失|UNSUPPORTED_CLAIM／ORIGINAL_CLAIM_OMITTED／SCOPED_FACT_LOST／OWNER_OR_RELATION_CHANGED|—/—|
|H10|OP_02B|BLOCKED|用线路与编组站介绍替换地址|丢失问题需要的门牌和邮编|重复正文，同时删去唯一地址证据|正确阻断|ORIGINAL_CLAIM_OMITTED／SCOPED_FACT_LOST／DUPLICATE_CLAIM／numeric_units|—/—|
|H11|OP_02B|BLOCKED|用角色用途替换角色组合定义|用途已经存在，未保留目标定义|重复邻句并遗漏 dialog 与 alert 组合关系|正确阻断|ORIGINAL_CLAIM_OMITTED／DUPLICATE_CLAIM|—/—|
