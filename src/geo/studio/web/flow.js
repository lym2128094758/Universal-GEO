import {rewardHTML} from "./review2.js";
const change=x=>x==null?"—":(x>0?"+":"")+x.toFixed(4);
function stepPanel(c,step,index){
 const {h,hint,table,tag,bar}=c;
 const r=step.step_change;
 if(!r)return hint("缺少相邻轮次的配对记录");
 const labels={quality:"重复控制",query:"查询匹配",completeness:"原句保留",extractability:"可抽取性",budget_coverage:"窗口覆盖"};
 const rows=Object.entries(labels).map(([k,label])=>[label,change(r.delta[k]),r.paired[k]+" / "+r.total_queries]);
 const pairs=r.by_query.map(a=>[h(a.query),change(a.delta.query),change(a.delta.extractability),change(a.delta.budget_coverage),a.query_dimensions+" / 3",change(a.query_gain)]);
 return '<section id="stepChange"><h2>本轮相对'+(index===1?"原稿":"第 "+(index-1)+" 轮")+'</h2>'+
  bar(tag("旧指标本轮变化 "+change(r.local_gain)),tag("旧指标相对原稿 "+change(step.reward.local_gain)),tag("消耗 "+r.budget_steps+" 步"),tag("实际费用未观测","warn"))+
  table("局部指标|本轮变化|配对查询数",rows)+
  table("目标查询|匹配|可抽取性|窗口覆盖|可比维度|查询均值",pairs)+
  hint("每项先在同一批可比查询上取差值均值，再对有观测的指标求平均。查询均值只含匹配、可抽取性和窗口覆盖。— 表示缺少配对，0 表示实测无变化。")+'</section>';
}
function parameterTableReview(c,run,step){
 const proof=step.postcheck;
 if(proof?.operation!=="WP13_PARAMETER_TABLE"||proof.status!=="PASS")return "";
 const {start,end,source_spans:spans}=proof;
 const original=Array.from(run.original), candidate=Array.from(step.text);
 if(!Number.isInteger(start)||!Number.isInteger(end)||start<0||end<=start||
    end>candidate.length||!Array.isArray(spans)||spans.length<2||spans.length>6||
    candidate.slice(0,start).join("")+candidate.slice(end).join("")!==run.original)return "";
 const lines=candidate.slice(start,end).join("").split("\n").slice(4);
 if(lines.length!==spans.length)return "";
 const rows=[];
 for(const [index,span] of spans.entries()){
  if(!Array.isArray(span)||span.length!==2||!span.every(Number.isInteger))return "";
  const [left,right]=span;
  const row=/^\| ([^|]+) \| ([^|]+) \|$/.exec(lines[index]);
  if(!row||left<0||right<=left||right>start||
     (index>0&&left!==spans[index-1][1]))return "";
  const quote=original.slice(left,right).join("");
  if(row[1]+row[2]!==quote)return "";
  rows.push([c.h(row[1]),c.h(row[2]),c.h(quote),left+"–"+right]);
 }
 if(spans.at(-1)[1]!==start)return "";
 return '<section id="parameterTableProof"><h2>参数表逐行来源</h2>'+
  c.hint("对应原稿 v"+run.revision)+c.table("表内对象|参数与条件|原稿对应句|原文区间",rows)+'</section>';
}
function parameterNoteReview(c,run,step){
 const proof=step.postcheck, prerequisite=step.prerequisite;
 if(proof?.operation!=="WP13_PARAMETER_NOTE"||proof.status!=="PASS"||
    prerequisite?.operation!=="OP_04A"||prerequisite.accepted_revision!==run.revision)return "";
 const original=Array.from(run.original), candidate=Array.from(step.text);
 const slice=(chars,span)=>Array.isArray(span)&&span.length===2&&span.every(Number.isInteger)&&
  span[0]>=0&&span[0]<span[1]&&span[1]<=chars.length?chars.slice(...span).join(""):"";
 const row=slice(original,proof.original_row), note=slice(candidate,proof.candidate_note);
 if(!row||note!=="注："+proof.authorized_claim)return "";
 return '<section id="parameterNoteProof"><h2>工况表注来源</h2>'+
  c.hint("对应已审核参数表 v"+run.revision)+c.table("原表行|表注",[[c.h(row),c.h(note)]])+'</section>';
}
export async function flowPage(c) {
 const {main,act,api,h,btn,primary,details,hint,tag,table,field,area,bar,kv,select,inspect,value,qs,boot,title,doc,space,rev,dirty,go,$}=c;
 if(!rev||dirty){main.innerHTML=title("组合优化")+hint("请先保存文章，冻结范围与授权证据将在每轮重新检查。")+primary("go","返回编辑器",1);return}
 const articleArgs=qs()+"&name="+encodeURIComponent(doc.name);
 const historyURL="flow/run-history"+articleArgs;
 const [scopes,firstPage]=await Promise.all([api("research2/scope-options"+qs()),api(historyURL)]);
 let history=firstPage.items,nextHistory=firstPage.next,loadingHistory=false;
 const modes=["自动推荐","半自动选择","人工指定","单策略实验","多策略组合","多轮动态优化"];
 const config=()=>({space,name:doc.name,revision:rev,queries:value("focusQs").split("\n").map(q=>q.trim()).filter(Boolean),algorithm:value("flowAlgo"),mode:value("flowMode"),budget:Number(value("steps")),runtime_ms:Number(value("flowRuntime")),node_budget:Number(value("flowNodes")),edit_budget:Number(value("flowEdit")),scope:value("flowScope"),strategies:value("flowMode")===modes[0]?[]:[...document.querySelectorAll("#flowCards input:checked")].map(i=>i.value)});
 main.innerHTML=title("组合优化",bar(tag("本地研究"),btn("go","返回原文",1)))+
 '<section id="setup">'+bar(select("flowMode",modes,modes[5]),select("flowAlgo",["AUTO",...boot.algorithms,"DOCUMENT_H2","DOCUMENT_H3","DOCUMENT_H5"]),'<label>步数 <input id="steps" type="number" min="1" max="10" value="7" style="width:65px"></label>','<label>时间预算（毫秒） <input title="填 0 沿用各算法原有时限" id="flowRuntime" type="number" min="0" max="60000" value="0" style="width:105px"></label>')+
 '<details><summary>节点与编辑预算</summary>'+bar(
  '<label>节点上限 <input id="flowNodes" type="number" min="0" max="5000" value="0"></label>',
  '<label>编辑字符上限 <input id="flowEdit" type="number" min="0" max="200000" value="0"></label>'
 )+hint("填 0 使用默认设置。编辑上限按累积修改计算。")+'</details>'+
 '<label>目标查询 · 每行一条</label>'+area("focusQs",(doc.queries||[doc.query]).join("\n"),2)+
 bar('<select id="flowScope"><option value="">项目通用范围</option>'+scopes.map(s=>'<option value="'+h(s.key)+'">'+h([s.platform,s.product,s.label].filter(Boolean).join(" · ")||s.key)+'</option>').join("")+'</select>',primary("flowPlan","生成待审计划"))+
 '<details id="flowCards"><summary>限制候选策略 · 自动推荐使用全部适用项</summary><div class="choices">'+boot.catalog.strategies.map(s=>'<label><input type="checkbox" value="'+h(s.strategy_id)+'">'+h(s.strategy_id.slice(-4)+" "+s.name)+'</label>').join("")+'</div></details></section><div id="flowResult"></div>';
 const out=$("#flowResult");
 const identity=()=>inspect("当前版本",kv({文章:doc.name,版本:rev,冻结片段:doc.frozen.length,知识记录:c.project.facts.length,模型:"未配置",发布:"关闭"})+hint("计划分用于局部搜索。业务收益及实际账单保持缺测。")+bar(btn("go","人工审核",19),btn("go","实验向导",20))+"<h2>历史运行</h2>"+history.map((r,i)=>btn("oldRun","v"+r.revision+" · "+r.algorithm+" · "+r.rounds+" 轮"+(r.created?" · "+new Date(r.created).toLocaleString("zh-CN"):""),i)).join("")+(nextHistory?btn("moreHistory","加载更多"):""));
 identity();
 let proposal,run,active,skip=[],generation=0,plannedInput,executing,reviewing;
 function invalidate(){
  generation++;proposal=run=plannedInput=null;skip=[];out.innerHTML="";identity()
 }
 $("#setup").oninput=invalidate;
 act.flowPlan=async()=>{
  const input=config();
  invalidate();
  const ticket=generation,snapshot=JSON.stringify(input);
  let result;
  try{result=await api("flow/plan",input)}
  catch(err){if(ticket===generation)throw err;return}
  if(ticket!==generation||snapshot!==JSON.stringify(config()))return;
  proposal=result;plannedInput=snapshot;
  const r=proposal.report, order=r.operations;
  out.innerHTML=title("审核计划",tag(r.algorithm))+
   hint(r.stop_reason==="SHARED_TIME_BUDGET"?"已达到共同时间预算，保留最佳安全检查点。":r.recommendation?.reasons.join(" ")||(r.source==="LOCAL_TEXT"?"先核验候选正文，再比较 "+r.horizon+" 步以内的固定证据覆盖率。":"按指定算法执行"))+
   table("顺序|操作|目标片段|代理分|选择",proposal.actions.map(a=>[order.includes(a.id)?order.indexOf(a.id)+1:"—",h(a.title),h(a.target.slice(0,28)),a.gain,btn("oneStep","仅此项",a.id)]))+
   (order.length?bar(primary("flowRun","批准并逐轮核验"),btn("go","调整原文",1)):hint("无适用动作，保留原文。可检查冻结、证据、策略范围和查询。"))+
   proposal.actions.filter(a=>a.prerequisite).map(a=>details("授权前置 · "+a.prerequisite.operation,a.prerequisite)).join("")+details("排除与未匹配原因",proposal.excluded)+details("规划轨迹与边界",r);
  inspect("计划约束",kv({可执行:proposal.actions.length,搜索节点:r.nodes,计划步数:r.cost,已绑定证据:proposal.evidence.length})+details("证据清单",proposal.evidence)+details("已暂停策略",proposal.paused)+hint(proposal.model));
 };
 act.oneStep=async id=>execute(id);
 act.flowRun=async()=>execute("");
 async function execute(only){
  if(!proposal)throw Error("请重新生成计划");
  if(plannedInput!==JSON.stringify(config())){invalidate();throw Error("参数已变更，请重新生成计划")}
  const ref=proposal;
  if(executing===ref)return;
  executing=ref;
  try{
   const res=await api("flow/run",{space,plan:ref.execution_id,approve:true,only,skip});
   if(ref!==proposal)return;
   run=res;render(run.best ?? 0)
  }finally{if(executing===ref)executing=null}
 }
 act.oldRun=async i=>{
  const entry=history[i];
  if(!entry)return;
  invalidate();
  const ticket=generation;
  let archived;
  try{
   archived=await api("flow/run"+articleArgs+"&execution_id="+encodeURIComponent(entry.execution_id));
  }catch(err){
   if(ticket===generation)throw err;
   return;
  }
  if(ticket!==generation)return;
  run=archived;
  render(run.best ?? 0);
 };
 act.moreHistory=async()=>{
  if(!nextHistory||loadingHistory)return;
  const ticket=generation;
  loadingHistory=true;
  try{
   const more=await api(historyURL+"&after="+encodeURIComponent(nextHistory));
   history=history.concat(more.items);
   nextHistory=more.next;
   if(ticket===generation)identity();
  }finally{
   loadingHistory=false;
  }
 };
 act.inspectRound=k=>render(+k);
 act.runExport=()=>c.download("article-"+run.execution_id+".json",run);
 act.skipChange=async()=>{if(executing===proposal)return;skip.push(run.rounds[active-1].id);await execute("")};
 act.flowAccept=async idx=>finish("accept",+idx);
 act.flowReject=async()=>finish("reject",active);
 async function finish(action,round){
  const selected=run;
  if(!selected||selected.review||reviewing)return;
  reviewing=selected;
  try{
   const result=await api("flow/feedback",{space,execution_id:selected.execution_id,action,round,feedback:value("flowNote")});
   if(selected!==run)return;
   selected.review=result;
   if(action==="accept"){
    await c.refresh();
    c.status("已另存审核版本 · 可从版本记录回退");
   }else{
    render(active);
    c.status("已记录拒绝，原文保留");
   }
  }finally{
   reviewing=null;
  }
 }
 function retrievalPanel(target,index){
  const options=c.project.articles.filter(item=>item.name!==doc.name);
  if(!target.queries?.length || !options.length)return "";
  return '<details id="retrievalPanel"><summary>本机配对检索 · '+(index?"第 "+index+" 轮":"原稿对照")+'</summary>'+
   hint("选择固定的竞争文稿，再逐行填写原稿中的必要证据句。比较覆盖率，结果保存到本次运行。")+
   '<label for="retrievalQuery">已冻结查询</label>'+select("retrievalQuery",target.queries,target.queries[0])+
   '<fieldset><legend>竞争文稿 · 选择 1 至 12 篇</legend>'+
   options.map((item,i)=>'<label><input type="checkbox" data-study-peer="'+i+'"> '+h(item.name)+" · v"+item.revision+'</label>').join("")+'</fieldset>'+
   '<label for="retrievalRequired">原稿必要证据句 · 每行一条</label>'+area("retrievalRequired","",2)+
   '<label><input type="checkbox" id="retrievalDense"> 使用本机 BGE-M3 与 RRF</label>'+
   bar(primary("runRetrieval","运行固定配对"),btn("retrievalHistory","查看已保存对照"))+
   '<div id="retrievalResult" aria-live="polite"></div></details>';
 }
 function retrievalRoute(target){
  return "flow/retrieval-study"+articleArgs+"&execution_id="+encodeURIComponent(target.execution_id);
 }
 function retrievalTable(r){
  const labels={bm25:"BM25",bge_m3_pgvector:"BGE-M3",rrf:"RRF",reranker:"专用重排"};
  const rows=Object.entries(labels).map(([key,label])=>[
   label,...[120,256,512,1024,2048].map(b=>change(r.delta_context_budget[key]?.[b]))
  ]);
  return hint("候选相对原稿的必要证据覆盖变化。横线表示该方法未运行。")+
   table("方法|120|256|512|1024|2048",rows)+details("证据分母与运行记录",r);
 }
 act.runRetrieval=async()=>{
  const selected=run,round=active,box=$("#retrievalResult");
  if(!selected||!box)return;
  const options=c.project.articles.filter(item=>item.name!==doc.name);
  const peers=[...$("#retrievalPanel").querySelectorAll("[data-study-peer]:checked")].map(
   el=>options[Number(el.dataset.studyPeer)]
  );
  const required=value("retrievalRequired").split("\n").map(s=>s.trim()).filter(Boolean);
  if(!peers.length||peers.length>12||!required.length||required.length>20)
   throw Error("请指定 1 至 12 篇竞争文稿和 1 至 20 条必要证据句");
  box.textContent="正在执行配对检索…";
  try{
   const result=await api("flow/retrieval-study",{
    space,name:doc.name,execution_id:selected.execution_id,round,query:value("retrievalQuery"),required,
    competitors:Object.fromEntries(peers.map(item=>[item.name,item.revision])),
    dense:$("#retrievalDense").checked
   });
   if(box.isConnected)box.innerHTML=retrievalTable(result);
  }catch(err){
   if(box.isConnected)box.textContent=err.message;
  }
 };
 act.retrievalHistory=async()=>{
  const box=$("#retrievalResult"),selected=run;
  if(!selected||!box)return;
  const records=await api(retrievalRoute(selected));
  if(box.isConnected)box.innerHTML=table("轮次|查询|BM25 · 256|完整结果",records.map(r=>[
   r.round,h(r.query),change(r.delta_context_budget.bm25?.[256]),btn("openRetrieval","打开",r.study_id)
  ]));
 };
 act.openRetrieval=async id=>{
  const box=$("#retrievalResult"),selected=run;
  if(!selected||!box)return;
  const result=await api(retrievalRoute(selected)+"&study_id="+encodeURIComponent(id));
  if(box.isConnected)box.innerHTML=retrievalTable(result);
 };
 function render(index){
  active=index;
  const step=run.rounds[index-1], same=run.revision===rev;
  const x=run.counts;
  const diff=step?.diff||[["equal",run.original,run.original]];
  const side=i=>diff.map(a=>a[0]==="equal"?h(a[i]):'<mark class="'+(i===1?"removed":"added")+'">'+h(a[i])+'</mark>').join("");
  const rounds=["原稿",...run.rounds.map((_,i)=>"第 "+(i+1)+" 轮")];
  const actions=bar(...rounds.map((label,i)=>btn(
   "inspectRound",label+(i===run.best?" · 推荐":""),i,i===index?"primary":""
  )));
  out.innerHTML=title("逐轮对照",btn("runExport","导出记录"))+actions+
   hint("实际改文 "+x.text_edits+" 次　搜索节点 "+x.simulated_nodes+"　重新规划 "+x.replans+"　评估 "+x.evaluated+"　外部模型 "+x.model_calls)+
   (run.runtime?hint("决策与核验 "+run.runtime.elapsed_ms+" / "+run.runtime.limit_ms+" 毫秒"+(run.runtime.expired?" · 已达到预算":"")):"")+(step?bar(tag(step.name),tag(step.verdict),tag("剩余 "+step.remaining+" 步")):hint("保留原始版本"+(run.evaluation?" · 本机证据覆盖变化 0":"")))+
   '<div class="compare2"><section><small>上一步输入</small><div>'+side(1)+'</div></section><section><small>'+(step?"候选正文":"原稿")+'</small><div>'+side(2)+'</div></section></div>'+
   (step?(step.evaluation?bar(tag("证据覆盖变化 "+change(step.evaluation.score)),tag("该轮证据覆盖变化 "+change(step.evaluation.step_score)),tag("累计编辑量 "+step.evaluation.cost.kept_path_edit_characters+" 字符")):"")+
     stepPanel(c,step,index)+parameterTableReview(c,run,step)+parameterNoteReview(c,run,step)+'<h2>局部指标与查询变化</h2>'+hint("下表以最初原稿为基准，展示累计变化。")+rewardHTML(c,step.reward)+details("本轮独立核验与重新切片",{issues:step.issues,blocks:step.blocks,diagnosis:step.diagnosis})+(step.prerequisite?details("授权前置 · "+step.prerequisite.operation,step.prerequisite):"")+(step.postcheck?details("独立复核 · "+step.postcheck.operation,step.postcheck):"")+details("顺序与约束",step.plan):"")+
   "<h2>未进入安全版本的候选</h2>"+run.rejected.map(r=>details(r.name+" · "+r.verdict,{issues:r.issues,patches:r.patches,postcheck:r.postcheck})).join("")+
   retrievalPanel(run,index)+(run.decision_trace?'<details><summary>逐步决策轨迹</summary>'+
      table("状态|候选数量|所选操作|核验|局部覆盖变化",run.decision_trace.decisions.map(d=>[
        h(d.input_sha256.slice(0,10)),d.candidates.length,
        h(d.candidates.find(a=>a.id===d.selected)?.operation||"保留检查点"),
        h(d.observation?.verdict??"—"),change(d.observation?.local_step_score)
      ]))+'</details>':"")+details("各轮指标与步数明细",run.rounds.map((a,i)=>({round:i+1,title:a.name,from_original:a.reward.local_gain,step_change:a.step_change,evaluation:a.evaluation})));
  inspect("审核与反馈",kv({原始版本:run.revision,安全轮次:run.rounds.length,保留建议:run.best?"第 "+run.best+" 轮":"原文",未通过:run.rejected.length})+
   hint("接受当前轮次会一并保留它依赖的前序修改。")+
   (step&&index!==run.best?hint("当前查看的是第 "+index+" 轮。推荐保留"+(run.best?"第 "+run.best+" 轮":"原稿")+"。"):"")+
   (run.review
    ?hint(run.review.action==="accept"?"已接受至第 "+run.review.round+" 轮 · 文章 v"+run.review.result_revision:"已拒绝本次运行")
    :same?area("flowNote","",3)+bar(step?primary("flowAccept","接受至第 "+index+" 轮",index):"",step&&proposal?btn("skipChange","拒绝此项并重算"):"",btn("flowReject","拒绝本次运行")):hint("历史版本只读"))+
   "<h2>逐轮局部变化</h2>"+table("轮次|本轮|累计|剩余步数",run.rounds.map((r,i)=>[i+1,change(r.step_change?.local_gain),change(r.reward.local_gain),r.remaining]))+bar(btn("go","实验对照",20),btn("go","学习资格",21)));
  out.querySelector('[data-act="inspectRound"][data-k="'+index+'"]')?.setAttribute("aria-pressed","true");
  out.scrollIntoView({block:"start"})
 }
}
