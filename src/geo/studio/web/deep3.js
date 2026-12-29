import {supervised} from "./bt5.js";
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

  const engine=document.createElement("section");
  kbox.before(engine);
  const ek="geo.engine."+JSON.stringify([space,doc.name]), send=(action,extra={})=>api("flow/engine",{space,name:doc.name,revision:rev,action,...extra});
  engine.innerHTML='<h2>文章优化 · 本地计划</h2>'+hint("先保存文章，填写上方至少两个问题。只用原文事实。改稿先核验。仅分段可直接确认，原句问答需项目审核员批准。")+
   bar(select("eGoal",["保留限定并突出答案","梳理适用边界","核对数值和工况","用明确主体表述"]),'<label>保护段号<input id=eProtect placeholder="如 1,3"></label>')+
   details("核对段号（按非空行）",doc.text.split("\n").filter(x=>x.length).map((x,i)=>[i+1,x]))+
   '<label><input type=checkbox id=eGrant>我确认有权向外部模型提供选定原句和目标问题，且已检查隐私。系统不会自动发送。</label>'+
   bar(primary("ePlan","分析并生成计划"),btn("eOpen","恢复上次计划"),btn("labOpen","策略实验室"),primary("v4Run","第四代 · 比较候选"),primary("bt2Run","事实与优化组件"))+'<section id="bt5"></section><details id="bt4Review"><summary>语义改稿与逐题证据 · 项目审核员</summary><label>项目核验码<input type=password autocomplete=off id=bt4Code></label>'+bar(btn("bt4Run","查看语义候选"),btn("bt4Past","查看待审版本"),btn("bt4Close","关闭并清空"))+'<section id=bt4Out></section></details><div id=v4Panel></div><div id=labPanel></div><div id=eActions></div><div id=eTicket></div><div id=eResults></div><div id=eNote role=status></div>';
  let plan,ticket,step;
  const note=s=>{$("#eNote").textContent=s},task=()=>({task:plan.task}),payload=()=>({...task(),slots:ticket.slots,digest:ticket.digest});
  const remember=()=>sessionStorage.setItem(ek,plan.task);
  const reset5=supervised(c,()=>plan,ready4,text=>{editState=null;$("#eResults").innerHTML=editor(text);$("#eBody").value=text;bindDraft();$("#eResults").scrollIntoView({block:"start"})});
  function drawPlan(){
    reset5();
    act.bt4Close();$("#labPanel").replaceChildren();run3=null;$("#v4Panel").replaceChildren();v4=null;inspect("文章优化计划",hint("版本 "+plan.revision+" · "+plan.state)+details("目标问题",plan.queries));
    ticket=null;step=null;$("#eResults").replaceChildren();$("#eTicket").replaceChildren();
    $("#eActions").innerHTML=hint("版本 "+plan.revision+" · "+plan.state+" · "+(plan.external?"允许最小片段交接":"仅本机处理")+" · "+plan.reasons.join("，"))+
     (plan.diagnosis?details("段落、句子和问题定位",plan.diagnosis):"")+
     (plan.state==="OPEN"&&plan.actions.length?plan.actions.map((u,i)=>'<label><input type=checkbox class=eSlot checked value="'+h(u.slot)+'">第 '+(i+1)+' 步 · '+h(u.operation)+' · '+h(u.query)+'</label>'+c.pre(u.text)+hint(u.why+" · "+u.cost+" 字 · "+u.risk)+details("定位和事实限制",{字节:u.bytes,条件:u.locks})).join("")+bar(select("eMode",["保真","语义","结构"]),select("eStyle",["专业","简洁","分段","结构化","修订"]),primary("eTicket","确认所选动作"),btn("eKeep","保留原稿")):"")+
     (["SAVED_LAYOUT","SAVED_REVIEWED"].includes(plan.state)?bar(btn("eFinal","导出版本记录"),select("eFmt",["docx","md","txt"]),btn("eDownload","导出确认稿"),btn("eRestore","恢复原稿")):"")+
     (plan.state!=="REVOKED"?btn("eRevoke","撤销此任务授权"):"");
    engine.querySelectorAll(".eSlot").forEach(x=>x.onchange=()=>{ticket=null;$("#eTicket").replaceChildren();$("#eResults").replaceChildren()});
  }
  act.ePlan=async()=>{
   if(dirty||!rev||current!==rev)throw Error("请先保存并重新打开当前版本");
   const protect=value("eProtect").split(/[,，\s]+/).filter(Boolean).map(Number);
   plan=await send("plan",{purpose:value("eGoal"),external:$("#eGrant").checked,protect,queries:value("dq").split("\n").map(s=>s.trim()).filter(Boolean)});
   remember();drawPlan();note("原稿始终保留。取消动作后请重新确认。");
  };
  act.eOpen=async()=>{
   const key=sessionStorage.getItem(ek);if(!key)throw Error("此窗口没有保存的任务");
   const x=await send("reopen",{task:key});plan=x.plan;drawPlan();
   if(plan.state==="OPEN"){
     $("#dq").value=plan.queries.join("\n");
     $("#v4Panel").innerHTML=bar(btn("v4History","查看第四代历史与反馈"))+'<div id="v4Past"></div>';
   }
   if(x.history.length)$("#eResults").innerHTML=details("各版候选与检查记录",x.history);
   if(plan.state==="OPEN"){const draft=await send("get_revision",task());if(draft.body){$("#eResults").insertAdjacentHTML("beforeend",editor(draft.body.text));presentDraft(draft)}}
   note("已恢复计划。重新确认槽位后可以继续核验。");
  };
  act.eTicket=async()=>{
   const slots=Array.from(engine.querySelectorAll(".eSlot:checked"),x=>x.value);
   ticket=await send("ticket",{...task(),slots,mode:value("eMode"),style:value("eStyle")});$("#eResults").replaceChildren();
   $("#eTicket").innerHTML=bar(primary("eRun","确定性执行"),btn("eLocal","本机千问执行"))+
    '<h3>单槽或多槽指令</h3>'+c.pre(ticket.instruction)+
    (plan.external?bar(btn("eCopy","复制指令"),btn("eFile","导出交接单"))+details("JSON 原句示例（可用 json 围栏包裹）",ticket.example)+details("纯文本示例（槽号和正文以制表符分隔）",ticket.example.map(x=>x.slot+"\t"+x.text).join("\n"))+
     '<label>从本机导入返回文件<input type=file id=eInput accept=".md,.json,.txt"></label><label>粘贴结果或修改后再次核验</label>'+area("eRaw","",5)+bar(primary("ePaste","核验回贴"),btn("eShow","隔离预览全文"))+'<section id=eIsolate></section>':hint("只供本地查看。未授权或发现隐私风险，无法导出、复制或回贴。"));
   if($("#eInput"))$("#eInput").onchange=async()=>{const f=$("#eInput").files[0];if(f&&f.size<=64000)$("#eRaw").value=await f.text();else note("文件过大")};
  };
  act.eCopy=async()=>{const t=await send("export",{...payload(),mode:value("eMode"),style:value("eStyle")});await navigator.clipboard.writeText(t.instruction);note("已复制，发送前请再次核对原句。")};
  act.eFile=async()=>download("GEO-交接单.json",await send("export",{...payload(),mode:value("eMode"),style:value("eStyle")}));
  act.eShow=()=>{$("#eIsolate").innerHTML=hint("未经批准的全文，仅供比对")+c.pre(plan.retained)+c.pre(value("eRaw"))};
  let latestFeedbackIndex=0;
  const feedbackBox=()=>'<h3>记录复核意见</h3>'+hint("只记录当前版本的意见，不改变审批或策略，不进入训练。")+
   bar(select("eReason",["保留原文","人工重写","退回","复核争议","拒绝","平台反馈","实验观测"]),"请勿填写个人信息")+area("eComment","",2)+btn("eLog","登记反馈");
  act.eLog=async()=>{
    const v=await api("flow/engine-feedback",{space,name:doc.name,task:plan.task,revision:plan.revision,step:step.step,index:latestFeedbackIndex,kind:value("eReason"),note:value("eComment")});
    note(v.duplicate?"该意见已经登记":v.status);
  };
  const compare=async(action,extra={})=>{
    note("正在本机核验…");
    try{step=await send(action,{...payload(),...extra})}catch(e){note("未组装，原稿不变。"+e.message);throw e}
    $("#eResults").innerHTML='<h3>完整对照 · 第 '+step.step+' 版</h3>'+hint("GE-02 显示 256 预算下的词面覆盖差，不能代表回答正确率。")+
     hint("影子预测 · "+(step.shadow.state==="SHADOW"?"仅供研究，未改变任何审批":"保留原稿 · "+step.shadow.reason))+
     (step.shadow.rows?table("候选|预测收益|排序分|影子资格",step.shadow.rows.map(y=>[h(step.options[y.index].method),y.gain==null?"—":y.gain.toFixed(3),y.rank==null?"—":y.rank.toFixed(3),h(y.reason)]))+hint("分组验证平均绝对误差 "+step.shadow.uncertainty.toFixed(3)+"。预测值是正确与严格引用的平均变化，不是实测结果。"):"")+
     table("方法|状态|整稿核验|操作",step.options.map((v,i)=>[btn("eView",v.method,i),h(v.status),h(v.wp13),v.status==="LAYOUT_ONLY"?btn("eSave","确认仅分段并保存",i):v.status==="REVIEW_REQUIRED"?btn("eReview","提交复核",i):"保留原稿"]))+'<div id=eDiff></div>';
    act.eView(0);note("点击方法查看全文和逐段修改。");
  };
  let editState=null;
  function editor(text){
    return '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(275px,1fr));gap:16px"><section><h3>原稿</h3>'+c.pre(plan.retained)+'</section><section><h3>待审稿</h3>'+area("eBody",text,14)+'</section></div><div id=eLines></div>'+
      bar(btn("eReset","恢复全文"),btn("eDraft","保存草稿并重新核验"),btn("eLoad","读取最新草稿"),btn("ePreview","导出待审稿"))+
      '<div id=eState role=status></div><label>审核理由<input id=eReviewReason></label><label>项目审核码<input type=password autocomplete=off id=eCode></label><label><input type=checkbox id=eConfirm>已核对全文、问题前提和每处事实依据</label>'+bar(btn("eReturn","退回修订"),btn("eApprove","审核通过并保存新版本"));
  }
  function bindDraft(){
    const box=$("#eBody"),original=plan.retained.split("\n");
    const update=()=>{const lines=box.value.split("\n");$("#eConfirm").checked=false;
      $("#eLines").innerHTML=lines.map((x,i)=>x===original[i]?"":'<p>第 '+(i+1)+' 行 <del>'+h(original[i]||"")+'</del> <mark>'+h(x)+'</mark> '+(lines.length===original.length?btn("eLine","恢复本行",i):"")+'</p>').join("")+details("完整待审预览",box.value);
      $("#eState").textContent="当前内容需重新核验。";
    };
    box.oninput=update;update();
    act.eLine=i=>{const lines=box.value.split("\n");lines[i]=original[i];box.value=lines.join("\n");update()};
    act.eReset=()=>{box.value=plan.retained;update()};
  }
  function presentDraft(x){
    editState=x;if(!x.body){note("尚未保存草稿");return}
    $("#eBody").value=x.body.text;bindDraft();
    $("#eState").textContent="修订 "+x.revision+" · "+({PENDING:"可提交人工复核",RETURNED:"已退回",BLOCKED:"禁止保存",INSUFFICIENT_EVIDENCE:"证据不足，不能批准"}[x.body.status]||x.body.status)+" · "+x.body.reason;
  }
  act.eLoad=async()=>presentDraft(await send("get_revision",task()));
  act.eDraft=async()=>presentDraft(await send("revise",{...task(),base:editState?.revision||0,text:$("#eBody").value}));
  function saveFile(name,blob){const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000)}
  act.ePreview=()=>saveFile("待审核草稿.md",new Blob(["待审核草稿\n\n",$("#eBody").value],{type:"text/plain"}));
  async function decide(action){
    if(!editState?.body||editState.body.text!==$("#eBody").value)throw Error("请先保存草稿并重新核验");
    const code=$("#eCode").value;$("#eCode").value="";
    const x=await send(action,{...task(),base:editState.revision,digest:editState.body.digest,confirm:$("#eConfirm").checked,reason:value("eReviewReason"),code});
    if(x.body.status==="APPROVED"){plan=(await send("reopen",task())).plan;drawPlan();note("已保存新版本，可导出或恢复。")}else presentDraft(x);
  }
  act.eApprove=()=>decide("approve_revision");act.eReturn=()=>decide("return_revision");
  act.eDownload=async()=>{const fmt=value("eFmt"),x=await send("approved",{...task(),format:fmt});saveFile("已确认-v"+x.revision+"."+fmt,new Blob([Uint8Array.from(atob(x.file),c=>c.charCodeAt(0))]))};

  let v4=null,focus4=0, v4Route="flow/engine-v4";
  const local4=(action,more={},route=v4Route)=>api(route,{space,name:doc.name,revision:rev,task:plan.task,action,...more});
  function ready4(){
    if(!plan||plan.state!=="OPEN")throw Error("请先分析并生成计划");
    if(JSON.stringify(value("dq").split("\n").map(x=>x.trim()).filter(Boolean))!==JSON.stringify(plan.queries))
      throw Error("问题已变化，请重新分析并生成计划");
  }

  let review4=null,base4=0;
  act.bt4Close=()=>{review4=null;base4=0;$("#bt4Code").value="";$("#bt4Out").replaceChildren();$("#bt4Review").open=false};
  const reviewCall=async(action,more={})=>{
    ready4(); const task=plan.task,code=$("#bt4Code").value;
    const r=await local4(action,{code,...more},"flow/engine-bt2");
    if(!$("#bt4Review")?.open||plan?.task!==task||$("#bt4Code").value!==code)throw Error("会话已变化");
    return r;
  };
  const drawReview=(x,versions=[])=>{
    review4=x;
    $("#bt4Out").innerHTML=hint("仅供本机复核。保存到隔离区不会改变原文，也不会签审或发布。")+
    (x.graph?table("用户问题|判断与原因|原文证据",x.graph.bindings.map(b=>[h(b.question),h(b.status+" · "+b.reason),h(b.spans.map(r=>[...x.original].slice(...r).join("")).join(" / ")||"尚缺证据")]))+details("声明、条件及来源",x.graph.facts):"")+
    bar(...x.candidates.map((r,i)=>btn("bt4Pick",r.mechanism+" · "+r.state,i)))+
    '<h3>完整原文</h3>'+body4(x.original)+'<div id=bt4Why></div><label>可编辑的待审全文</label>'+area("bt4Body","",9)+
    bar(btn("bt4Check","逐项核验"),btn("bt4Save","保存隔离草稿"),btn("bt4Reject","放弃修改，恢复原文"))+
    (x.instruction?'<h3>已授权的单片段交接</h3>'+body4(x.instruction)+btn("bt4Copy","复制交接指令")+area("bt4Return","",4)+btn("bt4Paste","核对回贴并预览全文"):hint("本次不提供对外指令。"))+'<div id=bt4CheckResult></div>';
    act.bt4Pick(versions.length?0:Math.max(0,x.candidates.findIndex(r=>r.eligible&&r.text!==x.original)));
  };
  act.bt4Run=async()=>{const z=await reviewCall("semantic");base4=z.base;drawReview(z.body)};
  act.bt4Pick=i=>{const r=review4.candidates[i];$("#bt4Body").value=r.text;$("#bt4Why").innerHTML=details("策略、位置和风险",{方式:r.mechanism,位置:r.spans,状态:r.state,原因:r.reasons});$("#bt4CheckResult").replaceChildren()};
  act.bt4Reject=()=>{$("#bt4Body").value=review4.original;$("#bt4CheckResult").replaceChildren();$("#bt4Why").replaceChildren()};
  act.bt4Copy=async()=>{const z=await reviewCall("semantic");if(!z.body.instruction||z.body.instruction!==review4.instruction)throw Error("授权已变化");await navigator.clipboard.writeText(z.body.instruction)};
  const inspectEdit=async(web,save)=>{
    const el=$(web?"#bt4Return":"#bt4Body"),raw=el.value;
    const z=await reviewCall(save?"semantic_save":"semantic_check",{raw,origin:web?"web":"local",...(save?{base:base4}:{})});
    if(el.value!==raw)throw Error("内容已变化，请重新核验");
    if(save)base4=z.base;
    $("#bt4Body").value=z.body.text;
    $("#bt4CheckResult").innerHTML=hint((save?"已保存隔离版本 "+base4+" · ":"")+z.body.status+" · "+z.body.whole+" · "+z.body.reason)+details("逐段修改与独立证明",{差异:z.body.diff,证明:z.body.proof});
  };
  act.bt4Check=()=>inspectEdit(false,false);act.bt4Save=()=>inspectEdit(false,true);act.bt4Paste=()=>inspectEdit(true,false);
  act.bt4Past=async()=>{const z=await reviewCall("semantic_history");if(!z.versions.length)throw Error("尚无隔离草稿");base4=z.base;drawReview({original:plan.retained,candidates:z.versions.map(v=>({mechanism:"版本 "+v.revision,state:v.body.status,text:v.body.text,reasons:v.body.proof.reasons}))},z.versions)};
  const at4=()=>({run:v4.run,index:focus4});
  const number4=n=>(n>0?"+":"")+n.toFixed(3);
  const body4=s=>'<pre style="max-height:30em;white-space:pre-wrap;overflow-wrap:anywhere"><span>'+h(s)+'</span></pre>';
  function componentPanel(z) {
    if (!z.facts) return "";
    const state={complete:"完整可答", partial:"证据不完整",unanswerable:"未找到证据",conflict:"证据冲突",expired:"证据已过期",false_premise:"问题前提不成立",authorization_required:"缺少授权"};
    const grounded={anchored:"已定位",review:"需复核",conflict:"冲突",expired:"过期"};
    const locate=span=>'<span>'+h(span.join(" – "))+'</span> '+btn("locate","查看原文位置",span[0]);
    const entries=z.facts.facts;
    const semantic=z.relations?'<details id="bt3Relations"><summary>自然语言关系与限定 · '+z.relations.facts.length+' 条</summary>'+
      table("主体|原文关系|客体|语气和来源|证据位置",z.relations.facts.map(x=>[
        h(x.subject||"待确认"),h(x.verb||x.predicate),h(x.object||"需核对"),
        h([x.modality,x.attribution,grounded[x.review_state]||x.review_state].filter(Boolean).join(" · ")),locate(x.source_span)]))+
      table("目标问题|支持程度|证据范围",z.semantic_bindings.map(x=>[
        h(x.question),h(x.complete_proof?"充分":"须人工核对 · "+x.reason),x.spans.map(locate).join(" ")||"暂无定位"]))+'</details>':"";
    const attempts=[...(z.attempts||[]),...(z.legacy_attempts||[])].filter(x=>!["AUTO_PASS","ALIAS"].includes(x.state));
    const review={REVIEW_CONFLICT:"目标题存在证据冲突",REVIEW_INCOMPLETE_QUERY:"目标题证据尚不充分",UNCHANGED:"保留原稿"};
    const warning=z.scope_review?'<p id="scopeWarning">'+h(review[z.scope_review]||"请核对证据归属与授权")+"。导读问句由原文派生，预览选稿须人工复核。</p>":"";
    return warning+semantic+(attempts.length?details("装配未通过记录",attempts.map(x=>({组件:x.ids,判定:x.state,原因:x.reason}))):"")+'<details id="bt2Facts"><summary>原文事实与关系 · '+entries.length+' 条</summary>'+
      table("事实|主体与属性|条件与时效|状态|原文位置",entries.map(x=>[
        h(x.text),h([x.subject,x.predicate].filter(Boolean).join(" · ")||"待确认"),
        h([...x.condition,...x.scope,x.valid_from,x.valid_until].filter(Boolean).join(" · ")||"未识别"),
        h(grounded[x.review_state]||x.review_state),locate(x.source_span)]))+
      details("关系观察",z.facts.edges.map(x=>({关系:x.kind,区间:x.source_span,状态:x.proven?"已验证":"来源观察"})))+'</details>'+
      '<details id="bt2Bindings"><summary>问题与证据</summary>'+
      table("问题|可答性|证据区间|跨片段风险",z.query_bindings.map(x=>[
        h(x.question),h(state[x.status]||x.status),
        x.spans.map(locate).join(" ")||"未定位",x.boundary_risk||x.context_dependency?"需复核":"低"]))+'</details>'+
      '<details id="bt2Components" open><summary>可用组件 · '+z.components.length+' 项</summary>'+
      (z.components.length?
        table("选择|组件|目标问题|原文位置|单独生成",z.components.map((x,n)=>[
          '<label><input class="bt2Pick" type="checkbox" value="'+n+'"> 选用</label>',
          h(x.label+" · "+x.template),h(x.questions.join("；")||"整稿整理"),
          x.ranges.map(locate).join(" "),btn("bt2Single","生成该组件",n)]))+
        bar(primary("bt2Assemble","组合所选组件"))
        :hint("当前没有符合来源和区间要求的组件。"))+'</details>';
  }
  function show4(data){
    v4=data;
    const z=data.body;
    $("#v4Panel").innerHTML='<h2>'+(z.facts?"事实驱动优化":"第四代引擎")+' · 第 '+data.run+' 次比较</h2>'+
      hint("系统建议 · "+z.reason)+
      table("问题|意图|原文位置 · 从零计|证据原句",z.diagnosis.map(x=>[h(x.query),h(x.intent),x.span?h(x.span.join(" – ")):"未定位",h(x.evidence||"待补证")]))+
      componentPanel(z)+
      hint("下表比较可见问题的本地检索变化。正数表示改善。整稿和操作核验都通过后，改稿仍须单独审核。")+
      table("选择方案|资格|操作核验|整稿|最弱题变化|平均变化|编辑成本",z.candidates.map((x,i)=>[
        btn("v4View",(x.id===z.selected_id?"推荐 · ":"")+x.name,i),h(x.label),h(x.proof.state),x.wp13?"通过":"未通过",number4(Math.min(...x.scores)),number4(x.scores.reduce((a,b)=>a+b,0)/x.scores.length),x.cost.toFixed(3)]))+
      bar(btn("v4Export","导出比较记录"),btn("v4History","历史反馈与策略变化"))+
      '<section id="v4Pair"></section><section id="v4Past"></section>';
    const selected=z.candidates.findIndex(x=>x.id===z.selected_id);
    act.v4View(Math.max(0,selected));$("#v4Panel").scrollIntoView({block:"start"});
  }
  act.v4Run=async()=>{
    if(!plan)await act.ePlan();ready4();
    v4Route="flow/engine-v4";
    const data=await local4("run");
    if(v4Route==="flow/engine-v4")show4(data);
  };
  act.bt2Run=async()=>{
    if(!plan)await act.ePlan();ready4();
    v4Route="flow/engine-bt2";
    const data=await local4("run");
    if(v4Route==="flow/engine-bt2")show4(data);
  };
  const assemble2=async indices=>{
    ready4();
    if(v4Route!=="flow/engine-bt2"||!v4?.body.components)throw Error("请先分析事实与组件");
    if(indices.length<1||indices.length>3)throw Error("请选择一至三个组件");
    const ids=indices.map(i=>v4.body.components[i]?.id);
    const key=plan.task;
    const out=await local4("assemble",{components:ids});
    if(plan?.task===key&&v4Route==="flow/engine-bt2")show4(out);
  };
  act.bt2Assemble=()=>assemble2(Array.from($("#bt2Components").querySelectorAll(".bt2Pick:checked"),x=>Number(x.value)));
  act.bt2Single=i=>assemble2([Number(i)]);
  act.v4View=i=>{
    focus4=Number(i);
    const z=v4.body,x=z.candidates[focus4],changed=x.changed;
    if(x.restricted){
      $("#v4Pair").innerHTML='<h3>'+h(x.name)+' · '+h(x.label)+'</h3>'+details("全部资格原因",x.failures)+
        (x.level===2?'<label for="v4ReviewCode">项目审核码</label><input type="password" id="v4ReviewCode" autocomplete="off">'+btn("v4Inspect","核验身份并查看"):"");
      return;
    }
    inspect("第四代 · "+x.name,hint("当前比较 "+v4.run+" · "+(x.eligible?"可参加排序":"仅展示风险"))+
      hint(x.id===z.selected_id?z.reason:"此方案未被选中。点击推荐项查看最终选择。")+
      (x.derived_question?hint("原文导读题 · "+x.derived_question):"")+
      "<h3>原文证据定位</h3>"+z.diagnosis.map(q=>hint(q.query)+(q.span?hint(q.evidence)+btn("locate","定位原句",q.span[0]):hint("没有定位到原句。"))).join("")+
      details("核验摘要",{操作:x.proof.state,整稿:x.wp13,依据:x.gate_reason}));
    $("#v4Pair").innerHTML='<h3>'+h(x.name)+' · '+h(x.risk)+'</h3>'+
      '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(260px,100%),1fr));gap:14px"><section><h3>完整原稿</h3>'+body4(z.original)+'</section><section><h3>完整候选</h3>'+body4(x.text)+'</section></div>'+
      (changed?table("原文行|改前|改后",x.diff.map(d=>[d.source_lines[1]<d.source_lines[0]?"新增":h(d.source_lines.join("–")),body4(d.before),body4(d.after)])):hint("当前方案保留全文。"))+
      table("跨问题影响|原分|改后|变化",z.diagnosis.map((q,j)=>[h(q.query),q.baseline.toFixed(3),x.search[j].value.toFixed(3),number4(x.scores[j])]))+
      details("事实、区间、操作证明与风险",{区间:x.ranges,证明:x.proof,整稿:x.wp13,关系:x.gate,原因:x.gate_reason,身份:x.identity,组件:x.component_ids,指令:x.instruction})+
      bar(x.eligible?btn("v4Sim","模拟四种检索"):"",x.eligible&&changed?btn("v4Judge","运行本机机器评审"):"",x.draft?primary("v4Draft","保存并核验草稿"):"")+
      hint("机器建议不授予保存权限。选择本机千问时，使用下方计划中已勾选的原句。")+
      bar(plan.actions.length?btn("v4Local","本机千问试改所选原句"):"",x.external?btn("v4Copy","复制网页模型指令"):"")+
      (plan.external?'<details id="v4Transfer"><summary>网页模型回贴与全文核验</summary><div id="v4Instruction"></div><label for="v4Raw">粘贴槽数组或完整候选正文</label>'+area("v4Raw","",5)+bar(x.external?btn("v4Paste","核验槽数组"):"",btn("v4Full","核验候选全文"))+'</details>':hint("未获外发授权。可继续本机比较。"))+
      '<div role="status" id="v4Review"></div><div id="v4Trial"></div><details id="v4Feedback"><summary>记录当前方案的反馈</summary>'+
      select("v4Kind",["退回","保留原文","复核争议","实验观测"])+'<label for="v4Memo">说明 · 请勿填写个人信息</label>'+area("v4Memo","",2)+btn("v4Note","登记反馈")+'<div role="status" id="v4Receipt"></div></details>';
  };
  const capture4=async(action,extra={})=>{
    ready4();const panel=$("#v4Pair"),id=focus4,run=v4.run,route=v4Route;
    const result=await local4(action,{...at4(),...extra},route);
    if(!panel.isConnected||id!==focus4||run!==v4.run||route!==v4Route)throw Error("已切换候选，请在历史中查看结果");
    return result;
  };
  act.v4Inspect=async()=>{
    const box=$("#v4ReviewCode"),code=box.value;
    box.value="";
    const r=await capture4("inspect",{code});
    $("#v4Pair").innerHTML='<h3>'+h(r.name)+' · '+h(r.label)+'</h3>'+body4(r.text)+
       details("证据和改动",{证明:r.proof,区间:r.ranges,失败:r.failures});
  };
  act.v4Copy=async()=>{
    const ticket4=await capture4("handoff");
    $("#v4Transfer").open=true;$("#v4Instruction").innerHTML=body4(ticket4.instruction)+details("返回格式",ticket4.example);
    await navigator.clipboard.writeText(ticket4.instruction);note("指令已复制。发送前请再次检查原句和问题。");
  };
  act.v4Paste=async()=>show4(await capture4("paste",{raw:value("v4Raw")}));
  act.v4Full=async()=>{ready4();show4(await local4("full",{raw:value("v4Raw")}))};
  act.v4Local=async()=>{ready4();await act.eTicket();await act.eLocal();$("#eResults").scrollIntoView()};
  act.v4Draft=async()=>{
    ready4();const job=plan.task,run=v4.run,i=focus4;
    const existing=await send("get_revision",task());
    if(plan.task!==job||v4.run!==run||i!==focus4)throw Error("方案已切换，请重新选择");
    if(existing.body&&!confirm("保存新修订？上个草稿版本会留档。"))return;
    const draft=await capture4("draft",{base:existing.revision||0});
    $("#eResults").innerHTML=editor(draft.body.text);
    presentDraft(draft);$("#eResults").scrollIntoView({block:"start"});
  };
  act.v4Judge=async()=>{
    const box=$("#v4Review");box.textContent="正在本机分别核对事实、上下文和自然度…";
    try{
      const event=await capture4("judge"),r=event.evaluation;
      box.innerHTML='<h3>机器意见 · '+h(r.status)+'</h3>'+hint("A 和 C 同属千问家族，B 使用本机语义模型，D 执行程序校验，E 按规则仲裁。NOT_RUN 表示未执行。")+
        table("评审|结论|理由|建议",["A","B","C","D","E"].map(k=>{const q=r.roles[k];return [k,h(q.status),h(q.reason),h(q.advice)]}))+details("十八维检查与运行信息",r)+(event.shadow_event?details("策略影子记录 · 未入训，未晋级",event.shadow_event):"");
    }catch(e){box.textContent="未能取得评审结果。";throw e}
  };
  act.v4Sim=async()=>{
    const r=await capture4("simulate");
    $("#v4Trial").innerHTML=hint("同题、同预算 256，比较四种本地检索下的词面覆盖。未调用回答模型，不能推算引用率。")+
      table("模拟引擎|问题|原文|候选|变化",r.measures.map(x=>[h(x.engine),h(x.question),x.before.toFixed(3),x.after.toFixed(3),number4(x.after-x.before)]))+
      (r.answers?'<h3>本机模拟回答与引用</h3>'+hint("仅引用 GE-02 检索命中且可绑定的原句。未证问题保留拒答。")+
        table("方案|问题|逐字答案|引用位置",Object.entries(r.answers).flatMap(([kind,rows])=>rows.map(x=>[
          kind==="original"?"原稿":"候选",h(x.question),h(x.answer||"未获充分证据"),x.citation?h("检索片段 "+x.citation.slice+" · "+x.citation.span.join(" – ")):"无"]))):"");
  };
  act.v4Note=async()=>{
    const r=await capture4("feedback",{kind:value("v4Kind"),note:value("v4Memo")});
    $("#v4Receipt").textContent=r.duplicate?"已登记过这条意见":"已登记，未进入训练。";
  };
  act.v4History=async()=>{
    ready4();const z=await local4("history");
    $("#v4Past").innerHTML="<h3>本计划的策略选择记录</h3>"+
      table("比较|方式|推荐策略|依据",z.runs.map(x=>[btn("v4Read","恢复 "+x.run,x.run),h(x.method),h(x.selected),h(x.reason)]))+
      "<h3>当前计划反馈</h3>"+table("时间|方案|处置|意见",z.feedback.map(x=>[h(x.at),h(x.method),h(x.kind),h(x.note)]))+
      "<h3>项目策略暂停记录</h3>"+table("策略|版本|状态|时间",z.profiles.map(x=>[h(x.strategy),x.revision,x.paused?"已暂停":"启用",h(x.at)]))+
      details("已归档的机器评审",z.evaluations)+details("历史模拟",z.simulations);
    $("#v4Past").scrollIntoView();
  };
  act.v4Read=async n=>{ready4();show4(await local4("read",{run:Number(n)}))};
  act.v4Export=async()=>{ready4();download("第四代引擎-资格记录.json",await local4("export",{run:v4.run}))};


  const lab=(action,opts={})=>api("flow/strategy-lab",{space,name:doc.name,revision:rev,task:plan.task,action,...opts});
  let run3=null;
  const labIds=()=>Array.from($("#labPanel").querySelectorAll(".labPick:checked")).sort((a,b)=>Number(a.dataset.order)-Number(b.dataset.order)).map(x=>Number(x.value));
  function labRow(x){
    return ['<label><input class=labPick type=checkbox value="'+x.id+'"> '+h(x.name)+'</label>',h(x.recommended?"建议试验":x.available?"可预览":"不可执行"),h(x.reason),h(x.requires.length?"需先执行 "+x.requires.join("、"):"无"),h(String(x.cost)),details("依据与操作",{目标:x.goal,正式操作:x.atoms,研究预览:x.research,风险:x.risk,版本:x.version,状态:x.lifecycle,收益:"待实测，尚无人工结论"})];
  }
  act.labOpen=async()=>{
    if(!plan)await act.ePlan();
    const d=await lab("diagnose");run3=null;
    $("#labPanel").innerHTML='<h2>策略实验室</h2>'+hint("按勾选顺序最多选择三项。实验只产生待审稿，不会改写原文。可在上方调整问题并重新分析。")+
      details("查看结构与原文事实",d.structure)+details("正式依赖与冲突",d.edges)+
      table("策略|建议|依据或缺口|前置|相对成本|详情",d.cards.map(labRow))+
      '<div id=labOrder role=status></div><label>每类最多定位几处'+select("labWidth",["1","2","3"])+'</label>'+
      bar(primary("labRun","执行所选"),btn("labAuto","自动推荐并比较"),btn("labAll","枚举单项"),btn("labHistory","历史实验"))+
      (plan.external?bar(select("labStyle",["单项","分段","整篇","逐轮","修复"]),btn("labCompile","编译并复制专业指令")):hint("外部交接未授权。可继续使用确定性比较。"))+
      (plan.actions.length?bar(btn("labModel","打开本机千问与回贴区")):"")+
      '<div id=labNote role=status></div><div id=labHist></div><div id=labResult></div>';
    let n=0;for(const el of $("#labPanel").querySelectorAll(".labPick"))el.onchange=()=>{el.dataset.order=++n;const a=labIds();$("#labOrder").textContent=a.length>1&&a.includes(18)?"策略冲突，保留原稿不能与编辑同时执行":"顺序 "+a.map(i=>d.cards[i-1].name).join(" → ")};
    $("#labPanel").scrollIntoView({block:"start"});
  };
  function showLab(r){
    run3=r;const z=r.body;
    $("#labResult").innerHTML='<h3>实验 '+r.revision+' · '+h(z.reason)+'</h3>'+hint('生成 '+z.raw+' 份，去重后 '+z.rows.length+' 份。下表是本地检索代理分数，负数表示退化。引用和人工采用尚未观测。')+
     details("原稿逐题基线",z.base||[])+details("组合中止原因",z.failures||[])+
     table("方案|结构证明|整稿|平均变化|非目标探针|比较",z.rows.map((x,i)=>[h(x.op),h(x.gate.shadow),h(x.gate.wp13),x.gain.toFixed(4),x.non_target==null?"无":x.non_target.toFixed(4),btn("labView","查看全文",i)]))+
     bar(btn("labExport","导出本机实验报告"),btn("labChosen","查看推荐版本"),btn("eKeep","结束任务并保留原稿"))+'<div id=labPair></div>';
    if(z.rows.length)act.labView("0");
  }
  act.labView=i=>{
    const x=run3.body.rows[Number(i)];
    $("#labPair").innerHTML='<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(265px,1fr));gap:12px"><section><h3>原稿</h3>'+c.pre(plan.retained)+'</section><section><h3>候选稿</h3>'+c.pre(x.text)+'</section></div>'+
     table("问题|原稿|候选|变化",x.search.map((y,j)=>[h((j>=plan.queries.length?"非目标探针 · ":"")+y.query),run3.body.base[j].value.toFixed(4),y.value.toFixed(4),x.changes[j].toFixed(4)]))+
     details("风险、证据和分步核验",x.gate)+details("排名和必要原句覆盖",x.search)+
     (x.gate.shadow!=="BLOCK"&&x.gate.wp13==="PASS"?btn("labReview","保留为草稿并提交复核",i):hint("整稿或证据门禁阻断。仅可比较。"))+'<div id=labStatus role=status></div>';
  };
  act.labChosen=()=>{$("#labPair").innerHTML=c.pre(run3.body.chosen)};
  const trial3=async mode=>showLab(await lab("run",{mode,ids:mode==="manual"?labIds():[],width:Number(value("labWidth"))}));
  act.labRun=()=>trial3("manual");act.labAll=()=>trial3("enumerate");act.labAuto=()=>trial3("auto");
  act.labHistory=async()=>{$("#labHist").innerHTML=table("记录|去重方案|结果",(await lab("history")).map(x=>[btn("labRead","恢复 "+x.revision,x.revision),x.count,h(x.reason)]))};
  act.labRead=async i=>showLab(await lab("read",{run:Number(i)}));
  act.labExport=async()=>download("策略实验-待审.json",await lab("export",{run:run3.revision}));
  act.labReview=async i=>{const r=await lab("review",{run:run3.revision,index:Number(i),base:0});$("#labStatus").textContent="草稿 "+r.revision+" · "+r.body.status+"。尚未批准。已有草稿请在修订区读取。"};
  act.labModel=async()=>{await act.eTicket();$("#eTicket").scrollIntoView()};
  act.labCompile=async()=>{
    const slots=Array.from(engine.querySelectorAll(".eSlot:checked"),x=>x.value);
    const t=await lab("compile",{ids:labIds(),slots,style:value("labStyle")});
    await navigator.clipboard.writeText(t.instruction);
    $("#labNote").innerHTML=hint("已复制，模型返回后请在下方交接区按槽核验。")+c.pre(t.instruction)+details("返回格式示例",t.example);
    await act.eTicket();
  };

  act.eRun=()=>compare("deterministic");act.eLocal=()=>compare("local");act.ePaste=()=>compare("paste",{raw:value("eRaw")});
  act.eView=i=>{latestFeedbackIndex=Number(i);const v=step.options[i];$("#eDiff").innerHTML=hint("待审预览 · "+v.why)+table("问题|原稿|候选|变化",v.queries.map(q=>[h(q.query),q.before.toFixed(3),q.after.toFixed(3),q.delta.toFixed(3)]))+details("逐处差异和依据",v.patches.map(z=>({修改前:z.before,修改后:z.after,字节:z.bytes,证据:z.evidence})))+editor(v.text)+feedbackBox();editState=null;bindDraft()};
  act.eReview=async i=>{await send("review",{...payload(),step:step.step,index:Number(i)});note("已提交待审，未批准、未保存")};
  act.eSave=async i=>{if(confirm("仅插入换行，确认保存新版本？")){plan=await send("save_layout",{...payload(),step:step.step,index:Number(i)});drawPlan();note("已确认排版，可导出或恢复。")}};
  act.eFinal=async()=>download("GEO-已确认排版.json",await send("approved",task()));
  act.eRestore=async()=>{await send("restore",task());await c.refresh()};
  act.eKeep=async()=>{plan=await send("retain",task());drawPlan();note("已保留原稿")};
  act.eRevoke=async()=>{await send("revoke",task());sessionStorage.removeItem(ek);engine.replaceChildren();inspect("计划已撤销",hint("已停止交接和历史回读。"));engine.textContent="任务已撤销，不再允许交接或取回。"};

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
