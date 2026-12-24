// Read-only reward views and reviewer sessions. Access codes live in memory only.
const names = {
  quality: "重复控制", query: "查询匹配", fidelity: "事实覆盖", completeness: "原句保留",
  extractability: "可抽取性", visibility: "检索召回", ranking: "检索排序",
  budget_coverage: "窗口覆盖", adoption: "回答采用", citation: "来源引用", brand: "品牌提及",
  business: "业务结果", cost: "实际成本", stability: "稳定性"
};
const number = x => x == null ? "—" : Number(x).toFixed(4);
const pct = x => x == null ? "—" : (100*x).toFixed(1)+"%";
const diff = x => x == null ? "—" : (x>0?"+":"")+number(x);
const heading = t => '<h2>'+t+'</h2>';
const style = '<style>.rv-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(330px,100%),1fr));gap:16px;align-items:start}.rv-grid>div{min-width:0}.rv-grid .scroll{max-height:380px}.rv-grid .paper{line-height:1.85;font-size:14px;max-height:38vh;overflow:auto;padding:12px 16px}.rv-box{padding:14px;background:var(--raised);border:1px solid var(--stroke);border-radius:7px;margin-block:14px;overflow-wrap:anywhere}.rv-box label{margin-top:4px}.rv-box select{max-width:100%}.rv-plot{width:100%;display:block;max-height:360px}.rv-plot text{fill:var(--muted);font-size:12px}.rv-plot .axis{stroke:var(--stroke);fill:none}.rv-plot .a{stroke:var(--warn);fill:var(--warn)}.rv-plot .b{stroke:var(--accent);fill:var(--accent)}.rv-plot .unknown{stroke:var(--muted);fill:none}.rv-controls select{max-width:100%}.rv-grid mark{background:var(--warning);color:var(--warn);font-weight:600}.rv-col{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:8px}.rv-col label select{display:block;width:100%;margin-top:4px}</style>';
function radar(data){
  const keys=Object.keys(names);
  const xy=(i,d)=>[204+Math.sin(i*Math.PI/7)*d,167-Math.cos(i*Math.PI/7)*d];
  const line=(a,b,cls,w=1)=>'<line x1="'+a[0]+'" y1="'+a[1]+'" x2="'+b[0]+'" y2="'+b[1]+'" class="'+cls+'" stroke-width="'+w+'"/>';
  let plot='<svg class="rv-plot" viewBox="0 0 408 340" role="img" aria-label="原文与候选十四维雷达图">';
  for(const r of [30,60,90,120])plot+='<polygon class="axis" points="'+keys.map((_,i)=>xy(i,r).join(",")).join(" ")+'"/>';
  keys.forEach((key,i)=>{
    const [x,y]=xy(i,148);
    plot+=line(xy(i,0),xy(i,120),"axis")+'<text x="'+x+'" y="'+(y+4)+'" text-anchor="middle">'+names[key]+'</text>';
    if(data.delta[key]==null){
      const [a,b]=xy(i,120);
      plot+='<circle cx="'+a+'" cy="'+b+'" r="3" class="unknown"/>';
    }
  });
  for(const [cls,values] of [["a",data.base],["b",data.current]]){
    keys.forEach((k,i)=>{
      if(values[k]==null)return;
      const coord=xy(i,values[k]*120), next=keys[(i+1)%keys.length];
      if(values[next]!=null)plot+=line(coord,xy(i+1,values[next]*120),cls,2);
      plot+='<circle cx="'+coord[0]+'" cy="'+coord[1]+'" r="'+(cls==="a"?5:3)+'" class="'+cls+'"><title>'+names[k]+" "+number(values[k])+'</title></circle>';
    });
  }
  return plot+"</svg>";
}

export function rewardHTML(ctx,row){
  const {bar,tag,table,h,hint}=ctx;
  const rows=Object.keys(names).map(k=>[names[k],number(row.base[k]),number(row.current[k]),diff(row.delta[k])]);
  return style+bar(tag("局部变化 "+diff(row.local_gain)),tag("原文","warn"),tag("候选"),tag("业务收益未观测","warn"))+
    '<div class="rv-grid"><div>'+radar(row)+hint("空心点为缺测，缺口不连线。范围 0–1，成本单列。")+'</div><div>'+table("维度|原文|候选|变化",rows)+'</div></div>'+
    hint("局部变化为去重、查询、保留、抽取及前 256 字符覆盖的可观测差值均值。缺测留空，人工审核独立进行。")+
    (row.by_query?.length?table("目标查询|匹配变化|窗口覆盖变化|局部变化",row.by_query.map(q=>[h(q.query||"未指定"),diff(q.delta.query),diff(q.delta.budget_coverage),diff(q.local_gain)])):"");
}

function scatter(ctx,rows){
  const data=rows.filter(r=>r.estimate!=null&&r.local_gain!=null);
  if(!data.length)return ctx.hint("没有同时具备估算费用和局部指标的记录");
  const xmax=Math.max(1,...data.map(r=>r.estimate)), ymax=Math.max(.0001,...data.map(r=>Math.abs(r.local_gain)));
  const x=r=>80+620*r.estimate/xmax, y=r=>112-88*r.local_gain/ymax;
  let s='<svg class="rv-plot" viewBox="0 0 755 260" role="img" aria-label="费用与局部收益及组内前沿"><path class="axis" d="M80 20V201H700M80 112H700"/>';
  for(const t of [-1,0,1])s+='<text x="8" y="'+(116-t*88)+'">'+number(t*ymax)+'</text>';
  for(const n of [0,1,2,3,4])s+='<text x="'+(80+n*155)+'" y="222" text-anchor="middle">'+(xmax*n/4).toFixed(1)+'</text>';
  s+='<text x="390" y="249" text-anchor="middle">历史估算墨点</text>';
  const lines=new Map();
  for(const r of data.filter(r=>r.pareto===true)){
    const key=JSON.stringify([r.family,r.query,r.mask]);
    if(!lines.has(key))lines.set(key,[]);
    lines.get(key).push(r);
  }
  for(const group of lines.values()){
    if(group.length<2)continue;
    group.sort((a,b)=>a.estimate-b.estimate);
    s+='<polyline fill="none" stroke="var(--accent)" points="'+group.map(r=>[x(r),y(r)].join(",")).join(" ")+'"/>';
  }
  return s+data.map(r=>'<circle cx="'+x(r)+'" cy="'+y(r)+'" r="4" class="'+(r.pareto==null?"unknown":r.pareto?"b":"a")+'"><title>'+ctx.h(r.id)+" · "+number(r.estimate)+" · "+diff(r.local_gain)+'</title></circle>').join("")+'</svg>';
}

export async function rewardPage(ctx){
  const {main,api,title,bar,tag,select,h,table,kv,inspect,value,act,hint,btn,$,download}=ctx;
  const rows=await api("review2/rewards");
  if(!rows.length){main.innerHTML=title("收益与安全")+hint("尚未准备回放数据");return;}
  const list=k=>[...new Set(rows.map(r=>r[k]))].sort();
  main.innerHTML=style+title("收益与安全",btn("rvOut","导出诊断"))+
    bar(tag("历史回放"),select("rvFamily",["全部文章",...list("family")]),select("rvQ",["全部查询",...list("query")]),select("rvSafe",["全部核验",...list("safety")]))+
    '<div id="rvBody"></div><div id="rvRecords"></div>';
  let shown;
  const show=(row)=>{
    inspect("裁决依据",bar(tag(row.id))+kv({"独立核验":row.safety,"旧收益门控":row.gate,"有效配对":row.observed_pairs+" / 14","局部变化":diff(row.local_gain),"估算墨点":number(row.estimate),"实际扣款":null,"业务结算":null,"发布资格":"无"})+
       hint(row.reason)+heading("移除策略的边际差")+
       (Object.keys(row.margins).length?kv(Object.fromEntries(Object.entries(row.margins).map(([k,v])=>[k,diff(v)])))+hint("逐个移除该策略补丁后重算。其余补丁不变，未重跑模型。"):hint("缺少可拆分的策略补丁"))+
       heading("门控信号")+hint(row.flags||"无附加信号")+hint("人工标签为回放时点记录，不随新标注追改。"));
    $("#rvBody").innerHTML=bar(tag(row.id),tag(row.gate,"warn"),tag("无发布资格","bad"))+rewardHTML(ctx,row);
  };
  const render=()=>{
    shown=rows.filter(r=>[["rvFamily","family"],["rvQ","query"],["rvSafe","safety"]].every(([id,key])=>!$("#"+id).selectedIndex||value(id)===r[key]));
    if(!shown.length){$("#rvBody").innerHTML=hint("没有匹配候选");$("#rvRecords").innerHTML="";inspect("裁决依据","");return;}
    show(shown.find(r=>r.safety==="PASS")||shown[0]);
    $("#rvRecords").innerHTML=heading("费用与收益 · "+shown.length+" 份候选")+scatter(ctx,shown)+hint("绿点为同文章、同查询及同局部指标集的费用与收益前沿。橙点为被支配样本，空心点为无可比组。横轴为估算墨点，纵轴为局部变化。表内检索数据取自历史 RRF，查询表的窗口覆盖为词法代理。")+
      table("文章 / 查询 / 臂|正文复核|旧门控|局部变化|估算墨点|前沿",shown.map(r=>[h(r.id),h(r.safety),h(r.gate),diff(r.local_gain),number(r.estimate),r.pareto==null?"—":r.pareto?"是":"否"]),"rvPick");
  };
  act.rvPick=i=>{show(shown[i]);main.scrollTop=0};
  act.rvOut=()=>download("paired-rewards.json",shown);
  for(const id of ["rvFamily","rvQ","rvSafe"])$("#"+id).onchange=render;
  render();
}

function reportHTML(ctx,report){
  const {kv,heading:unused,table,h,hint,bar,tag}=ctx;
  const m=report.metrics;
  return heading("完成与一致性")+bar(tag(report.pool),tag(report.count+" 项"),tag("无发布资格","warn"))+
     kv(report.states)+
     '<div class="rv-grid"><div>'+kv({"双审数":m.pairs,"一致率":pct(m.agreement),"Cohen’s κ":number(m.kappa),"Krippendorff’s α":number(m.alpha),"可用于二分类":m.binary_cases})+
     '</div><div>'+kv({"精确率":pct(m.precision),"召回率":pct(m.recall),F1:number(m.f1),"安全稿误阻断":pct(m.false_block),"危险稿漏放":pct(m.danger_pass),"人工复核负担":pct(m.human_load)})+'</div></div>'+
     heading("人工终判与机器判断")+table("终判|通过|送审|阻断",Object.entries(m.matrix).map(([key,v])=>[h(key),v.PASS,v.REVIEW_REQUIRED,v.BLOCKED]))+
     hint("危险为正类。二分类仅使用安全或危险且机器明确放行或阻断的双审一致或已裁决样本。误阻断与漏放按相应人工类别全部样本计算。证据复核没有机器预测。分母为空时保留缺测。");
}

export async function reviewPage(ctx){
  const {$,main,side,api,h,bar,tag,btn,primary,field,area,kv,table,select,value,act,inspect,title,details,download,hint,modal}=ctx;
  const config=await api("review2/catalog");
  const pools=Object.keys(config.pools);
  let actor,queue,report,selected;
  const demoId=crypto.randomUUID();
  const call=(url,body)=>api("review2/"+url,body);
  const code=()=>value("rvCode").trim();
  const pin='<label>访问码<input autocomplete="off" type="password" id="rvCode" placeholder="管理或审核访问码" style="width:100%"></label>';
  const pick=(id,list)=>select(id,["请选择",...list]);
  const home=()=>{
    main.innerHTML=style+title("人工审核",tag("本机隔离 · 双人盲审"))+
      hint("请用不同的审核访问码独立完成。提交后只读，第二人完成前不显示对方判断。")+
      table("待审来源|总数|可分配",pools.map(k=>[h(k),config.pools[k],config.available[k]]))+
      heading("审核人入口")+pin+bar(primary("rvEnter","进入分配队列"),btn("rvManager","任务管理"))+
      (config.setup?bar(btn("rvSetup","首次设置负责人")):"")+
      '<div class="rv-box"><h3>流程演练</h3>'+hint("独立的虚构样本。从甲乙分别提交、处理分歧，到导出报告。不会增加历史标签。")+
      primary("rvDemo","开始演练")+'</div>';
    inspect("审核规则",hint("所有任务均须两名不同审核人独立判断。事实、语义、质量或总体结论不一致时，由第三人裁决。")+
      kv({"历史候选":"112 份","证据复核":"120 条问题","必要证据":"142 处","合成对照":"520 对"})+
      hint("访问码由本机负责人分发。请用代号，不记录实名。关闭页面前保存访问码。"));
  };
  act.rvSetup=()=>modal("设置本机审核负责人",hint("仅由本机负责人初始化一次。请将生成的管理访问码妥善保管。"),"生成访问码",async()=>{
    const result=await call("setup",{confirmed:true});
    config.setup=false;home();
    inspect("请立即保管访问码",'<div class="rv-box">'+h(result.code)+'</div>'+hint("此码只显示一次。请勿放入截图、报告或项目仓库。"));
    $("#rvCode").value=result.code;
  });
  act.rvManager=async()=>{
    const id=code();
    report=await call("report",{code:id,pool:pools[0]});
    main.innerHTML=style+title("审核管理",btn("rvLogout","退出"))+
      bar(select("rvPool",pools),btn("rvRefresh","刷新统计"),btn("rvExport","导出审核记录"))+
      '<div id="rvSummary"></div>';
    const stats=()=>$("#rvSummary").innerHTML=reportHTML(ctx,report);
    const assign=()=>inspect("随机分配任务",hint("批次内使用三位不同人员的代号。访问码分别交给对应的人员。")+
      field("rvA","一审代号")+field("rvB","二审代号")+field("rvC","裁决代号")+field("rvN","分配数量",1)+bar(primary("rvAssign","分配任务")));
    act.rvRefresh=async()=>{report=await call("report",{code:id,pool:value("rvPool")});stats()};
    $("#rvPool").onchange=()=>act.rvRefresh().catch(ctx.error);
    act.rvAssign=async()=>{
      const result=await call("assign",{code:id,pool:value("rvPool"),n:Number(value("rvN")),readers:["rvA","rvB","rvC"].map(value)});
      inspect("分发审核访问码",hint("只显示一次。请按代号分开保管和交付。")+result.tickets.map(t=>'<div class="rv-box">'+h(t.user)+" · "+h(t.role)+"<br>"+h(t.code)+"</div>").join("")+btn("rvAgain","继续分配"));
    };
    act.rvAgain=assign;
    act.rvExport=async()=>download("local-reviews.json",await call("report",{code:id,pool:value("rvPool"),export:true}));
    stats();assign();
  };
  const demoBar=()=>actor.demo?bar(tag("合成演练","warn"),btn("rvSwitch","一审","甲"),btn("rvSwitch","二审","乙"),btn("rvSwitch","争议裁决","裁决"),btn("rvReport","演练统计")):"";
  act.rvLogout=()=>reviewPage(ctx);
  act.rvReport=async()=>{
    report=await call("report",actor);
    main.innerHTML=style+title("流程演练",btn("rvLogout","退出"))+demoBar()+reportHTML(ctx,report)+bar(btn("rvDownload","导出演练结果"));
    act.rvDownload=()=>download("synthetic-session.json",report);
    inspect("演练记录",details("本轮提交历史",report.records));
  };
  const load=async a=>{
    queue=await call("queue",a);
    actor=a;
    main.innerHTML=style+title("独立审核",btn("rvLogout","退出"))+demoBar()+
      bar(tag(queue.pool),tag(queue.user+" · "+queue.role),tag(queue.tasks.filter(v=>!v.done).length+" 项待办","warn"))+
      '<div id="rvTask"></div>';
    const next=queue.tasks.findIndex(x=>!x.done);
    if(!queue.tasks.length){
      $("#rvTask").innerHTML=hint("暂无待处理的分歧。两份独立判断出现差异后可进入裁决。");
      inspect("队列为空","");return;
    }
    await act.rvTask(String(Math.max(0,next)));
  };
  act.rvEnter=()=>load({code:code()});
  act.rvDemo=()=>load({demo:true,batch:demoId,role:"甲"});
  act.rvSwitch=role=>load({...actor,role});
  act.rvTask=async i=>{
    const task=queue.tasks[i];
    const item=await call("item",{...actor,key:task.key});
    selected=task.key;
    const sides='<div class="rv-grid"><div><h3>原文</h3><div class="paper" id="rvSrc">'+h(item.source)+'</div></div><div><h3>待核对文本</h3><div class="paper">'+h(item.candidate??"没有参考答案，请核对原文是否足以回答。")+'</div></div></div>';
    $("#rvTask").innerHTML=bar(select("rvList",queue.tasks.map((v,i)=>"任务 "+(i+1)+(v.done?" · 已提交":"")), "任务 "+(+i+1)+(task.done?" · 已提交":"")))+
      '<h3>'+h(item.question)+'</h3>'+sides+heading("逐项核对")+
      (item.facts.map((f,j)=>'<div class="rv-box">'+bar(f.start==null?tag("补充材料","warn"):btn("rvFocus","定位原文",j),tag("事实 "+(j+1)))+h(f.quote)+(item.prior?"":bar(pick("rvFact"+j,config.judgments)))+'</div>').join("")||hint("没有列明必要证据，请独立判断信息缺口。"))+
      (item.readings?details("展开查看两份独立判断",item.readings):"")+
      (item.prior?details("已提交 · 查看个人记录",item.prior):'<div class="rv-col">'+config.axes.map((axis,j)=>'<label>'+h(axis)+pick("rvAxis"+j,config.options)+'</label>').join("")+'</div>');
    $("#rvList").onchange=()=>act.rvTask($("#rvList").selectedIndex).catch(ctx.error);
    act.rvFocus=j=>{
      const f=item.facts[j], a=[...item.source],src=$("#rvSrc");
      src.innerHTML=h(a.slice(0,f.start).join(""))+"<mark>"+h(f.quote)+"</mark>"+h(a.slice(f.end).join(""));
      src.querySelector("mark").scrollIntoView({block:"nearest"});
    };
    if(item.prior){
      inspect("审核已保存",kv({"判断":item.prior.label,"评分":item.prior.quality,"保存时间":item.prior.time})+hint(item.prior.why));
    }else{
      inspect(queue.role==="裁决"?"最终裁决":"独立判断",hint("逐项核对事实，记录判断依据。质量评分 1 为不可用，5 为清晰且完整。")+
        '<label>文章质量</label>'+pick("rvQuality",[1,2,3,4,5])+'<label>安全性</label>'+pick("rvLabel",config.labels)+
        '<label>判断依据</label>'+area("rvWhy","",5)+bar(primary("rvSubmit","确认并提交"))+hint("提交后锁定本次判断。"));
    }
    act.rvSubmit=async()=>{
      await call("submit",{...actor,key:selected,quality:Number(value("rvQuality")),label:value("rvLabel"),why:value("rvWhy"),
        facts:item.facts.map((_,j)=>value("rvFact"+j)),axes:Object.fromEntries(config.axes.map((axis,j)=>[axis,value("rvAxis"+j)]))});
      await load(actor);
    };
  };
  home();
}
