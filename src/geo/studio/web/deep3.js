export async function deepPage(c) {
  const {main,act,doc,space,rev,dirty,bar,btn,primary,tag,table,title,hint,h,area,api,inspect,select,value,details,numbers,download,$}=c;
  main.innerHTML=title("查询与证据图",bar(btn("go","返回冻结特征",2),btn("deepExport","保存本机结果")))+
    '<label for="dq">目标查询 · 每行一条</label>'+area("dq",(doc.queries||[doc.query]).join("\n"),2)+
    bar(select("industry3",["通用","教育","零售","公共服务"]),primary("deepRun","重新诊断"),btn("compareLocal","对照局部候选"),btn("evidenceTrial","文内证据与候选"),btn("multiTrial","多查询试验"),btn("multiModel","本机模型试改"))+
    '<details><summary>实体词典 · 每行填写规范名和别名，用逗号分隔</summary>'+area("terms3","",3)+'</details><section id="deepResult"></section>';
  const box=$("#deepResult");
  const sites=["豆包","DeepSeek","Kimi","腾讯元宝","通义千问","文心一言","ChatGPT","Gemini","本地模拟GE"];
  const defaults={product:"Web",model:"UNKNOWN",version:"UNKNOWN",mode:"联网搜索",online:true,settings:"默认",industry:"教育",intent:"问答",article_type:"说明"};
  const kbox=document.createElement("section");
  box.before(kbox);
  kbox.innerHTML='<h2>本机辅助审核</h2>'+bar(select("mMode",["通用","单平台","多平台"]),select("mSite",sites),primary("mRun","生成候选与逐题对照"),btn("mCheck","发布前检查"),btn("mExport","导出完整报告"))+
   '<details><summary>平台设置、手工观测与发布记录</summary>'+hint('单平台使用上方选择。多平台逐行填写平台和权重，用逗号隔开。版本未知、过期或样本不足时回退通用。')+area("mWeights","豆包,1\nKimi,1",2)+area("mScope",JSON.stringify(defaults),3)+
   '<h3>登记人工观测</h3>'+hint('填写平台参数和问题，每次使用不同会话或时间。只有获准的材料可以登记。')+area("mQuestion","",1)+area("mAnswer","",3)+area("mSources","",2)+area("mMeta",JSON.stringify({observed_at:new Date().toISOString(),session:"",origin:"",strategy:"UNKNOWN",operation:"UNKNOWN",authorized:false,reviewed:false}),3)+bar(btn("mPaste","登记问题、回答与链接"),btn("mHistory","历史版本与待审记录"),select("mCycle",["weekly","monthly","alert"]),btn("mTasks","人工探针待办"))+
   '<label>批量导入 JSON / CSV / XLSX<input type=file id=mFile accept=".csv,.json,.xlsx"></label>'+btn("mImport","导入授权观测")+
   '<h3>发布前页面与发布后登记</h3>'+hint('下栏可提供本地快照 JSON，支持 url、html、status、headers、robots、sitemap、rendered、keyword、brand。空对象仅检查当前保存版本。')+area("mSnap","{}",3)+area("mPost",JSON.stringify({published_at:"",url:"",channel:"官方网站",version:"v"+rev,platform:"豆包",industry:"教育",intent:"问答",evidence:{indexed:{value:null,proof:""}}}),4)+btn("mTrack","登记已发布版本与复查时间")+'</details><section id=mOutput></section><section id=mReview></section>';
  let report,checks=[],decisions=[],current=rev;
  const out=$("#mOutput"),view=$("#mReview"),record=(kind,opts={})=>api("flow/mvp-record",{space,kind,...opts});
  const showRecord=async(kind,opts)=>{const r=await record(kind,opts);out.innerHTML='<h3>本机记录</h3>'+c.pre(r);if(kind==="inspect")checks.push(r);return r};
  act.mTasks=()=>showRecord("schedule",{cycle:value("mCycle"),platform:value("mSite")});
  act.mCheck=()=>showRecord("inspect",{snapshot:JSON.parse(value("mSnap")),name:doc.name,revision:current});
  act.mTrack=()=>showRecord("post",{record:JSON.parse(value("mPost"))});
  act.mHistory=async()=>{let r=await record("history");out.innerHTML=table("待审编号|处置|版本",r.decision.map(x=>[h(x.name),h(x.body.action),x.body.revision]),"mOpen")+details("观测历史",r.obs)+details("收录与复查",r.post);
   act.mOpen=async i=>{const z=await record("reopen",{run:r.decision[i].name});if(z.name!==doc.name||z.revision!==rev)throw Error("请在对应文章和原版本中审查");report=z;decisions=r.decision.filter(x=>x.name===z.run).map(x=>x.body).reverse();draw()}};
  const upload=async(format,blob)=>{const data=await new Promise((resolve,reject)=>{const f=new FileReader();f.onerror=reject;f.onload=()=>resolve(f.result.split(",")[1]);f.readAsDataURL(blob)});return showRecord("observe",{data,format})};
  act.mImport=()=>{const file=$("#mFile").files[0];if(!file)throw Error("请选择文件");return upload(file.name.split(".").at(-1).toLowerCase(),file)};
  act.mPaste=()=>upload("manual",new Blob([JSON.stringify({...JSON.parse(value("mScope")),...JSON.parse(value("mMeta")),platform:value("mSite"),answer:value("mAnswer"),query:value("mQuestion"),sources:value("mSources").split("\n").map(t=>t.trim()).filter(Boolean)})]));
  const names={planned:"计划改稿",geo:"普通 GEO",repair:"局部再改",layout:"仅分段"};
  const pre=t=>'<pre style="white-space:pre-wrap;overflow-wrap:anywhere">'+h(t)+'</pre>';
  function draw(){
    const r=report,keys=Object.keys(r.drafts),last=decisions.at(-1)?.action;
    view.innerHTML='<h2 id=mDone>本机候选 · '+h(r.status)+'</h2>'+hint([r.platform.mode,r.platform.reason,r.diagnosis.strategy||"无策略",r.diagnosis.operation||"无槽位",r.plan?.goal||"无改写计划"].join(" · "))+details("原文诊断和受保护证据",r.diagnosis)+details("平台证据与选择",r.platform)+details("原文检索及本机回答",r.baseline)+
    hint("点选行查看完整差异。变化为问题双字词覆盖差，逐字引用不保证事实正确。语义改写只能送审，原稿默认保留。")+
    table("候选|核验状态|最低覆盖差|操作",keys.map((k,i)=>{const v=r.drafts[k];return [names[k],h(v.status),v.delta?Math.min(...v.delta):"未测",!last&&v.status==="REVIEW_REQUIRED"?btn("mSubmit","提交人工审核",i):!last&&k==="layout"?btn("mAccept","确认仅分段并保存",i):"只读"]}),"mView")+
    bar(!last||last==="review"?btn("mRetain","保留原稿"):"",last==="accept"?btn("mRestore","恢复原始版本"):"",btn("mReload","返回已存版本"))+
    '<div id=mDecision>'+hint(last?"当前处置 · "+last+" · v"+current:"尚未裁决，原稿未变")+'</div><div id=mDiff></div>';
    act.mView=i=>{let v=r.drafts[keys[i]];$("#mDiff").innerHTML='<h3>'+names[keys[i]]+'</h3>'+details("事实、限定与反向核验",{locks:v.locks,review:v.review})+(v.patch?'<h3>原段修改范围</h3>'+pre(v.patch.before)+'<h3>替换内容</h3>'+pre(v.patch.after):hint("没有可组装的实改"))+
     table("引擎|问题|覆盖差|逐字引文|回答原始值",(v.probes||[]).map((b,j)=>[b.engine,h(b.question),v.delta[j],b.literal?"匹配":"未匹配",h(b.trace.raw)]))+"<h3>完整候选稿</h3>"+pre(v.text||r.retained)+"<h3>完整原稿</h3>"+pre(r.retained)};
    if(keys.length)act.mView(0);
    const decide=async(action,i)=>{const method=keys[i]||"";if(action==="accept"&&!confirm("仅新增段落换行，确认保存新版本？"))return;
     const z=await api("flow/mvp-decision",{space,run:r.run,action,method,revision:current,confirm:action==="accept"});current=z.revision;decisions.push(z);draw()};
    act.mSubmit=i=>decide("review",i);act.mRetain=()=>decide("retain");act.mAccept=i=>decide("accept",i);act.mRestore=()=>decide("restore");act.mReload=c.refresh;
  }
  act.mExport=()=>{if(!report)throw Error("请先运行对照");download("本机辅助审核.json",{report,checks,decisions,current})};
  act.mRun=async()=>{
    if(!rev||dirty||current!==rev)throw Error("请先保存或重新打开当前版本");
    const pick=value("mMode"),scope=JSON.parse(value("mScope")),pairs=pick==="通用"?[]:pick==="单平台"?[[value("mSite"),1]]:value("mWeights").trim().split("\n").map(x=>x.split(","));
    if(pick==="多平台"&&pairs.length<2)throw Error("请输入多个平台");
    const queries=value("dq").split("\n").map(s=>s.trim()).filter(Boolean);
    view.innerHTML=hint("正在本机生成并核验，完成前请保留当前页面。");
    report=await api("flow/mvp",{space,name:doc.name,revision:rev,queries,scopes:pairs.map(([platform])=>({...scope,platform:platform.trim()})),weights:pairs.map(x=>Number(x[1]))});decisions=[];checks=[];draw()
  };

  let result;
  act.deepExport=()=>{if(result)download("本地诊断.json",result)};
  const history=[];
  const showMulti=r=>{
    const pre=t=>'<pre style="white-space:pre-wrap;overflow-wrap:anywhere">'+h(t)+'</pre>';
    act.multiDraft=i=>{
      const v=r.proposals[i];
      inspect(v.name+" · 只读",hint(r.reason)+details("核验及风险",{status:v.status,review:v.review,risks:v.risks})+
        details("局部补丁",v.patch||{})+table("问题|原稿覆盖|变化",r.diagnosis.queries.map((q,j)=>[h(q),r.baseline[j],v.delta[j]]))+
        "<h3>完整候选稿</h3>"+pre(v.text)+"<h3>保留原文</h3>"+pre(r.retained));
    };
    act.exportMulti=()=>download("多查询试验.json",r);
    act.multiReplay=i=>showMulti(history[i]);
    box.innerHTML="<h2>多查询试验 · 保留原文</h2>"+hint("版本 "+r.source_revision+" · "+r.status+" · "+(r.diagnosis.strategy||"暂无策略")+" / "+(r.diagnosis.operation||"无操作"))+
      hint("比较前 450 字中的问题双字词覆盖变化。正数表示增加，负数表示损失。"+r.reason)+
      (r.proposals.length?table("候选稿|核验|目标变化|其他问题最小变化",r.proposals.map(v=>[h(v.name),h(v.status),v.delta[0],Math.min(...v.delta.slice(1))]),"multiDraft"):hint("没有可试验的证据位置，已保留原文。"))+
      details("事实图与原文依据",r.diagnosis)+details("本机修改计划",r.run?.plan||{})+
      bar(btn("exportMulti","导出本机记录"))+"<h3>本页试验回放</h3>"+table("轮次|版本|运行状态",history.map((v,i)=>[i+1,v.source_revision,h(v.status)]),"multiReplay");
  };
  const multi=async generate=>{
    if(!rev||dirty)throw Error("请先保存当前原文");
    const queries=[...new Set(value("dq").split("\n").map(x=>x.trim()).filter(Boolean))];
    if(queries.length<2)throw Error("请每行输入一个问题，至少两个");
    box.innerHTML=hint(generate?"本机模型正在核对依据和生成局部改稿…":"正在比较问题覆盖…");
    const r=await api("flow/multi-trial",{space,name:doc.name,revision:rev,queries,generate});
    if(!box.isConnected)return;
    history.push(r);
    if(history.length>8)history.shift();
    showMulti(r);
  };
  act.multiTrial=()=>multi(false);
  act.multiModel=()=>multi(true);
  act.evidenceTrial=async()=>{
    if(!rev||dirty)throw Error("请先保存当前原文");
    const queries=value("dq").split("\n").map(x=>x.trim()).filter(Boolean);
    if(queries.length!==1)throw Error("请在目标查询中保留一个问题");
    const r=await api("flow/evidence-trial",{space,name:doc.name,revision:rev,queries});
    if(!box.isConnected)return;
    const statuses={PASS:"整稿通过，语义待审",REVIEW_REQUIRED:"待复核",BLOCKED:"已阻断"};
    const pre=t=>'<pre style="white-space:pre-wrap;overflow-wrap:anywhere">'+h(t)+'</pre>';
    act.exportTrial=()=>download("原文证据与候选.json",r);
    act.trialDraft=i=>{
      const o=r.options[i];
      inspect(o.operation+" · 研究预览",hint("保留原文。未测真实回答收益，禁止由此保存。")+
        details("全文核验与顺序约束",{status:o.verdict,issues:o.codes,review:o.review})+
        details("改动前后与原文字节区间",{patch:o.patch,bytes:o.bytes})+
        details("证据定位",r.report.units.filter(u=>o.evidence.includes(u.id)))+
        "<h3>完整候选稿</h3>"+pre(o.text)+"<h3>原文</h3>"+pre(r.retained));
    };
    box.innerHTML="<h2>文内证据与候选</h2>"+hint("研究模式 · 保留原文 · 版本 "+r.source_revision+"。原文支持忠实转述，真实性和收益仍待核验。")+
      (r.options.length?table("策略与操作|核验|改动字符|字面依据",r.options.map(o=>[h(o.strategy+" / "+o.operation),h(statuses[o.review.status]||o.review.status),o.edited_characters,o.literal_support?"原句可追溯":"待核对"]),"trialDraft"):hint("没有适合生成的安全位置。"))+
      details("策略资格与未触发原因",r.report.opportunities)+details("结构与事实",r.report.fact_projection)+
      details("证据、限定和出处",r.report.units)+details("第二轮研究候选",r.second||{})+bar(btn("exportTrial","导出研究记录"));
  };
  act.compareLocal=async()=>{
    if(!rev||dirty)throw Error("请先保存当前原文，再对照候选");
    const queries=value("dq").split("\n").map(x=>x.trim()).filter(Boolean);
    const report=await api("flow/candidate-review",{space,name:doc.name,revision:rev,queries});
    if(!box.isConnected)return;
    const labels={NO_OP:"保留原文",INVENTORY_FOCUS_SHADOW:"并列数量调序 · 影子观察",RESEARCH_LAYOUT_SPLIT:"原句分段 · 隔离实验"};
    const status={PASS:"通过",BLOCKED:"阻断",REVIEW_REQUIRED:"待复核"};
    act.openLocal=i=>{
      const r=report.candidates[i];
      inspect(labels[r.action]||r.action,hint("原文仍保留。该候选仅供对照，无法从这里写入。")+
        details("改动前后及位置",r.patch)+details("核验结果与成本",r.evaluation)+
        details("核验线索",r.issues||{})+"<h3>完整候选稿</h3><pre style=\"white-space:pre-wrap;overflow-wrap:anywhere\">"+h(r.text)+"</pre>");
    };
    act.exportLocal=()=>download("局部候选对照.json",report);
    box.innerHTML="<h2>局部候选对照</h2>"+hint(report.hold?"文档保护范围未能确认，保留原稿。":report.recommended?"发现局部指标改善，仍需独立复核。":"未测得可保留的改善，保留原文。")+
      table("方案|核验|局部收益|编辑字符",report.candidates.map(r=>[h(labels[r.action]||r.action),h(status[r.verdict]||r.verdict),r.evaluation.score??"缺测",r.evaluation.cost.kept_path_edit_characters]),"openLocal")+
      details("问题与可编辑范围",report.diagnostics)+bar(btn("exportLocal","导出候选与证据"));
    act.openLocal(report.recommended);
  };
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
