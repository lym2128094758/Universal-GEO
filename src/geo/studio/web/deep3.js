export async function deepPage(c) {
  const {main,act,doc,space,rev,dirty,bar,btn,primary,tag,table,title,hint,h,area,api,inspect,select,value,details,numbers,download,$}=c;
  main.innerHTML=title("查询与证据图",bar(btn("go","返回冻结特征",2),btn("deepExport","保存本机结果")))+
    '<label for="dq">目标查询 · 每行一条</label>'+area("dq",(doc.queries||[doc.query]).join("\n"),2)+
    bar(select("industry3",["通用","教育","零售","公共服务"]),primary("deepRun","重新诊断"))+
    '<details><summary>实体词典 · 每行填写规范名和别名，用逗号分隔</summary>'+area("terms3","",3)+'</details><section id="deepResult"></section>';
  const box=$("#deepResult");
  let result;
  act.deepExport=()=>{if(result)download("本地诊断.json",result)};
  act.deepRun=async()=>{
    const glossary=Object.create(null);
    for(const row of value("terms3").split("\n").filter(s=>s.trim())){
      const [k,...v]=row.split(/[,，]/).map(s=>s.trim());
      if(!k||glossary[k])throw Error("请检查实体名是否为空或重复");
      glossary[k]=v;
    }
    const queries=value("dq").split("\n").map(x=>x.trim()).filter(Boolean);
    const save=main.querySelector('[data-act=deepExport]');
    save.disabled=true;result=null;
    box.innerHTML=hint("正在核对原文位置和来源…");
    try{
      const input=rev&&!dirty?{space,name:doc.name,revision:rev}:{text:doc.text,format:doc.format};
      const r=await api("deep3",{...input,queries,industry:value("industry3"),glossary});
      if(!box.isConnected)return;
      result=r;save.disabled=false;
      const g=r.graph,byId=new Map(g.sentences.map(s=>[s.id,s]));
      const source=r.source_support?.queries||[];
      const supportLabel={
        SUPPORTED:"原文支持",PARTIAL_SUPPORT:"部分支持",EXTERNAL_FACT_REQUIRED:"需外部资料",
        CONTRADICTED:"存在矛盾",IRRELEVANT:"主题不符",UNKNOWN:"无法判断",
      };
      const status={UNKNOWN:"未匹配",TEXT_ONLY:"仅正文",CITED_CANDIDATE:"有来源线索"};
      const show=s=>s?hint(s.text)+bar(btn("locate","定位原文",s.start),tag(s.id))+details("主体、限定及引文",s):hint("未定位到匹配的原文句子。");
      act.deepQuestion=i=>{
        const q=r.queries[i], checked=source[i];
        const spans=checked?.support||[];
        const links=spans.map((s,n)=>btn("locate","定位第 "+(n+1)+" 条原文",s.start));

        inspect(q.intent+" · "+q.answer_type,hint(q.question)+hint(q.gap)+show(byId.get(q.sentence_id))+
          (checked?hint(supportLabel[checked.status]+" · "+spans.length+" 条原文定位")+bar(...links)+
          details("原文支持判定",checked)+hint("原文中的说法需经授权和事实复核后才可作写入证据。"):"")+
          details("需求与改写候选",q)+details("定位到的来源",g.evidence.filter(e=>q.evidence_ids.includes(e.id))));
      };
      act.deepClaim=i=>{
        const x=g.claims[i];
        inspect("主张 "+x.id,show(byId.get(x.sentence_id))+details("来源及归因",g.evidence.filter(e=>x.evidence_ids.includes(e.id)))+hint("仅为抽取候选，授权未知。"));
      };
      const factGraph=r.article_facts;
      const authLabels={EXACT_ACTIVE:"已对齐有效授权",NO_EXACT_ACTIVE_EVIDENCE:"待核对授权",NOT_CHECKED:"未读授权"};
      const facts=factGraph.facts.slice(0,120);
      act.deepFact=i=>{
        const fact=facts[i];
        const from=Object.values(fact.locations)[0][0];
        inspect(fact.subject+" · "+fact.attribute,hint(fact.as_written)+bar(btn("locate","定位原文",from))+
          details("事实及授权",fact)+details("相关事实关系",factGraph.relationships.filter(e=>e.from===fact.id||e.to===fact.id)));
      };
      box.innerHTML=numbers({句子:g.counts.sentences,候选主张:g.counts.claims,来源线索:g.counts.evidence,冲突待核:r.conflicts.length})+
        "<h2>子问题与证据缺口</h2>"+hint("点选行查看右侧原文。匹配度按查询词片段计算，不能视作事实正确率。")+
        table("问题|类型|词面匹配|原文支持|仍需核对",r.queries.map((q,i)=>[h(q.question),h(q.intent)+" · "+h(q.purpose),Math.round(q.score*100)+"%",tag(supportLabel[source[i]?.status]||status[q.status]),h(q.gap)]),"deepQuestion")+
        "<h2>研究特征 · "+h(r.version)+"</h2>"+table("指标|数值|单位",Object.values(r.candidate_features).map(f=>[h(f.name),f.value??"未知",h(f.unit)]))+
        details("重复与冲突",{重复:r.repeats,冲突:r.conflicts})+
        "<h2>主张与证据</h2>"+table("编号|主体|原句|可定位来源",g.claims.slice(0,200).map(x=>[h(x.id),h(x.subjects.join("、")||"待确认"),h(x.text.slice(0,180)),x.locator_ids.length]),"deepClaim")+
        (g.claims.length>200?hint("仅展示前 200 条，完整结果可保存到本机。"):"")+
        (facts.length?"<h2>跨段事实</h2>"+table("主体|属性|原值|时段|证据",
          facts.map(f=>[h(f.subject),h(f.attribute),h(f.value||f.relation),
            f.valid_years?h(f.valid_years[0]+"–"+(f.valid_years[1]-1)):"未明确",h(authLabels[f.authorization])]),"deepFact")+
          (factGraph.facts.length>facts.length?hint("仅展示前 120 条，完整结果可保存到本机。"):""):"")+
        details("章节与关系",{章节:g.sections,关系:g.edges.slice(0,250),提示:g.warnings});
      if(r.queries.length)act.deepQuestion(0);
      else inspect("研究边界",hint("补充目标查询后可检查匹配度和证据缺口。研究特征不会写入正式策略。"));
    }catch(e){box.innerHTML=hint("诊断未完成，请检查输入。");throw e}
  };
  await act.deepRun();
}
