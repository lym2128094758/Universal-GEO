const options=(items,f)=>items.map((x,i)=>'<option value="'+i+'">'+f(x)+'</option>').join("");
export async function dslPage(c){
 const {main,api,qs,space,project,title,inspect,h,act,$,tag,value,bar,btn,primary,field,select,table,kv,details,hint,boot,error}=c;
 const d=await api("research2"+qs()),cards=boot.catalog.strategies;
 const arty=project.articles;
 if(!arty.length){main.innerHTML=hint("请先保存文章。")+btn("go","文章编辑",1);return}
 const fields=Object.keys(d.fields);
 const opts=options(cards,a=>h(a.strategy_id.slice(-4)+" "+a.name));
 const picker=(id,extra="")=>'<select id="'+id+'">'+extra+opts+'</select>';
 const article=arty.findIndex(r=>r.name===c.doc.name);
 main.innerHTML=title("策略实验室",tag("隔离研究区"))+bar('<select id="ra">'+options(arty,r=>h(r.name))+'</select>',picker("rp"),btn("go","策略库",3))+
 '<div class="pair">'+field("rq","目标查询",c.doc.query)+field("rn","候选名称","长文结构检查")+'</div>'+
 bar("前置",picker("req",'<option value="">无</option>'),"互斥",picker("exc",'<option value="">无</option>'))+
 '<h2>触发条件</h2><div id="ast"></div>'+bar(primary("sim","模拟判断"),btn("saveRule","保存隔离版本"))+
 '<div id="verdict"></div><h2>组合与冲突检查</h2>'+hint("单独试算所选操作，留空时检查父策略全部操作。仅在内存中运行，不保存组合或更改正文。")+
 field("sdkOps","操作编号 · 用逗号分隔","")+field("sdkTarget","可选目标原文","")+
 bar('<select id="sdkScope"><option value="">项目默认</option>'+options(d.scopes,x=>h(x.body.fields.platform+" · "+x.body.fields.industry))+'</select>',btn("sdkCheck","编译与模拟"))+
 '<section id="sdkResult"></section><h2>候选版本</h2>'+table("名称|版本|判断|操作",d.catalog.map((r,i)=>[h(r.body.title),r.revision,h(r.body.result),bar(btn("loadRule","载入",i),btn("compareRule","对比",i))]))+'<div id="compareRule"></div>';
 $("#ra").selectedIndex=Math.max(0,article);
 function leaf(){return {field:"ctx.char_count",op:"GE",value:100}}
 let ast={op:"AND",children:[leaf()]},serial=0,timer;
 function render(){
  let codes=[];
  function row(x,parent,i){
   const id=codes.push({x,parent,i})-1;
   const control=(list,v,k)=>'<select data-key="'+k+'" data-n="'+id+'">'+list.map(a=>'<option '+(a===v?"selected":"")+'>'+h(a)+'</option>').join("")+'</select>';
   if(x.children)return '<div class="logic">'+bar(control(["AND","OR"],x.op,"op"),btn("rLeaf","＋ 条件",id),btn("rGroup","＋ 分组",id),btn("rNot","NOT",id),parent?btn("rDel","移除",id):"")+x.children.map((y,j)=>row(y,x,j)).join("")+'</div>';
   if(x.child)return '<div class="logic">'+bar(tag("NOT"),btn("rNot","取消取反",id))+row(x.child,x,0)+'</div>';
   return bar(control(fields,x.field,"field"),control(["EQ","NE","GE","GT","LE","LT","BETWEEN","IN","NOT_IN"],x.op,"op"),'<input data-n="'+id+'" data-key="value" value="'+h(JSON.stringify(x.value))+'" aria-label="条件值">',btn("rNot","NOT",id),parent?.children?btn("rDel","移除",id):"")+hint(d.fields[x.field]?.kind+" · "+(d.fields[x.field]?.choices?.join(" / ")||"范围输入 [下限,上限]"));
  }
  $("#ast").innerHTML=row(ast,null,0);
  function swap(z,v){if(!z.parent)ast=v;else if(z.parent.children)z.parent.children[z.i]=v;else z.parent.child=v;render()}
  act.rLeaf=i=>{codes[i].x.children.push(leaf());render()};
  act.rGroup=i=>{codes[i].x.children.push({op:"OR",children:[leaf()]});render()};
  act.rNot=i=>swap(codes[i],codes[i].x.child||{op:"NOT",child:codes[i].x});
  act.rDel=i=>{const z=codes[i];z.parent.children.splice(z.i,1);render()};
  $("#ast").oninput=e=>{
   const k=e.target.dataset.key;if(!k)return;
   const x=codes[e.target.dataset.n].x;
   if(k==="value"){try{x.value=JSON.parse(e.target.value)}catch{x.value=e.target.value}}
   else{x[k]=e.target.value;render()}
   queue()
  };queue()
 }
 const queue=()=>{clearTimeout(timer);timer=setTimeout(()=>{if($("#ast"))run(false).catch(error)},360)};
 function card(){
  const a=cards[+value("rp")], hist=d.historical[a.strategy_id]||{};
  inspect(a.name,bar(tag(a.strategy_id),tag("v"+a.version))+hint(a.definition.mechanism_spec.summary)+
  kv({历史请求:hist.calls??"未知",估算墨点:hist.total_estimate?.toFixed(3)??"未知",观测收益:"未结算",研究状态:"候选隔离",失效时间:"按作用域"})+
  details("触发、禁用与输入特征",a.definition.conditions)+details("操作与约束",a.operation_ids)+details("依赖与冲突",a.definition.graph_relations)+details("策略证据",a.research_evidence)+details("本项目案例与失败",d.cases.filter(r=>r.strategy===a.strategy_id))+details("历史调用",hist.traces||[])+bar(btn("go","作用域",17),btn("go","组合优化",15)))
 }
 async function run(save){
  const item=arty[+value("ra")], v=++serial, name=value("rn").trim();
  const ids=k=>value(k)===""?[]:[cards[+value(k)].strategy_id];
  const base=d.catalog.find(a=>a.body.title===name)?.revision||0;
  try{
   const r=await api("research2/dsl",{space,name:item.name,revision:item.revision,parent:cards[+value("rp")].strategy_id,title:name,query:value("rq"),requires:ids("req"),excludes:ids("exc"),rule:ast,save,base});
   if(save){await dslPage(c);c.status("候选已保存 · 保持隔离");return}
   if(v!==serial||!$("#verdict"))return;
   $("#verdict").innerHTML=bar(tag(r.result),h(r.intent),tag("未启用","warn"))+table("字段|实际值|判断|解释",r.trace.map(t=>[h(t.field),h(t.value??"—"),h(t.truth),h(t.reason||t.operator+" "+JSON.stringify(t.expected))]))+details("条件冲突与原始规则",[r.conflicts,r.rule])
  }catch(e){if($("#verdict")&&v===serial)$("#verdict").innerHTML=hint(e.message);if(save)throw e}
 }
 act.sdkCheck=async()=>{
   const item=arty[+value("ra")],ids=k=>value(k)===""?[]:[cards[+value(k)].strategy_id];
   const spec={title:value("rn").trim(),parent:cards[+value("rp")].strategy_id,rule:ast,requires:ids("req"),excludes:ids("exc")};
   const ops=value("sdkOps").split(/[,，\s]+/).filter(Boolean);
   if(ops.length)spec.operations=ops;
   if(value("sdkTarget"))spec.target=value("sdkTarget");
   const panel=$("#sdkResult");panel.innerHTML=hint("正在检查依赖与反例…");
   try{
    const r=await api("research2/compile",{space,name:item.name,revision:item.revision,query:value("rq"),scope_id:value("sdkScope")===""?"":d.scopes[+value("sdkScope")].name,spec});
    panel.innerHTML=bar(tag(r.eligible?"编译通过":"存在阻断"),tag("隔离模拟"))+hint(r.order.join(" → ")||"无法生成操作顺序")+
      table("冲突|等级|说明",r.conflicts.map(x=>[h(x.kind),h(x.severity),h(x.detail)]))+
      table("相似策略|相似度|共有操作",r.similar.slice(0,8).map(x=>[h(x.strategy_id),h(x.score),h(x.shared_operations.join("、"))]))+
      details("执行与核验",r.simulation)+details("反例",r.examples)+details("授权与依赖",r.requirements);
   }catch(e){panel.innerHTML=hint("编译失败，请核对参数。");throw e}
 };
 act.sim=()=>run(false);act.saveRule=()=>run(true);
 act.loadRule=i=>{const a=d.catalog[i].body;ast=structuredClone(a.rule);$("#rn").value=a.title;$("#rp").value=cards.findIndex(s=>s.strategy_id===a.parent);$("#rq").value=a.query;
 for(const [id,arr] of [["req",a.requires],["exc",a.excludes]])$("#"+id).value=arr.length?cards.findIndex(s=>s.strategy_id===arr[0]):"";
 const j=arty.findIndex(x=>x.name===a.article);if(j>=0)$("#ra").selectedIndex=j;card();render()};
 act.compareRule=i=>{$("#compareRule").innerHTML='<div class="pair">'+c.pre(d.catalog[i].body.rule)+c.pre(ast)+'</div>'};
 for(const k of ["rp","req","exc","rq","rn"])$("#"+k).oninput=()=>{card();queue()};
 $("#ra").onchange=()=>{$("#rq").value=arty[+value("ra")].body.query||"";queue()};
 card();render()
}
export async function scopePage(c){
 const {main,inspect,api,qs,space,boot,field,bar,hint,h,tag,title,btn,primary,kv,value,details,modal,table,act,area}=c;
 const data=await api("research2"+qs()),cards=boot.catalog.strategies;
 const monitors=(await api("monitor7"+qs())).monitors;
 main.innerHTML=title("作用域与漂移",primary("addScope","新建作用域"))+hint("研究投影按平台、产品版本、行业、文体、意图、模型、策略版本和有效期隔离。工单审核不自动恢复策略。")+
 table("平台与产品|适用范围|策略|状态|待复核|操作",data.scopes.map((r,i)=>{const f=r.body.fields,p=r.body.profile;return [h(f.platform+" · "+f.product),h([f.industry,f.article_type,f.intent].join(" / ")),h(p.name),tag(p.paused?"隔离":"监测",p.paused?"bad":"tag"),p.tickets.filter(a=>a.status==="open").length,btn("openScope","查看",i)]}))+ '<section id="scopePanel"></section>';
 act.addScope=()=>modal("新建研究作用域",'<select id="scopeCard">'+options(cards,a=>h(a.name))+'</select><div class="pair">'+[["platform","平台","本地"],["product","产品与版本","研究版 v1"],["industry","行业","公共服务"],["article_type","文章类型","指南"],["intent","查询意图","步骤"],["model","执行模型","规则 v1"],["start","生效日",new Date().toISOString().slice(0,10)],["end","失效日","2030-01-01"]].map(([k,l,v])=>field(k,l,v)).join("")+'</div>'+field("bound","关联证据来源 · 逗号分隔"),"创建",async()=>{
 const fields=Object.fromEntries(["platform","product","industry","article_type","intent","model","start","end"].map(k=>[k,value(k)]));
 await api("research2/scope",{space,action:"create",strategy:cards[+value("scopeCard")].strategy_id,fields,sources:value("bound").split(/[,，]/).map(t=>t.trim())});await scopePage(c)});
 act.openScope=i=>{
  const r=data.scopes[i],p=r.body.profile;
  const send=async(action,extra)=>{await api("research2/scope",{space,key:r.name,base:r.revision,action,...extra});await scopePage(c);act.openScope(i)};
  c.$("#scopePanel").innerHTML=title(p.name,tag("v"+r.revision))+bar(btn("drift","合成漂移演练"),btn("customDrift","输入观测"),btn("riskHold","风险隔离"),btn("scopeCheck","重新验证"))+table("风险原因|状态|处理",p.tickets.map((x,j)=>[h(x.reason),tag(x.status),x.status==="open"?btn("ticketReview","复核",j):"已留痕"]))+details("事件记录",p.history);
  inspect("作用域详情",kv({平台:r.body.fields.platform,产品:r.body.fields.product,模型:r.body.fields.model,策略版本:p.version,有效至:r.body.fields.end,状态:p.status,暂停:p.paused?"是":"否"})+details("监测统计量",p.detectors)+details("关联证据",r.body.sources)+hint("研究演练仅影响所选本地投影。正式资格保持关闭。"));
  const monitor=monitors.find(m=>m.key===r.name);
  const request=async(action,extra={})=>{
    const res=await api("monitor7",{space,key:r.name,base:monitor?.revision||0,action,...extra});
    if(action==="replay"){inspect("事件回放",tag(res.replayed?"回放一致":"回放异常")+details("复算结果",res));return}
    await scopePage(c);act.openScope(i);
  };
  c.$("#scopePanel").insertAdjacentHTML("beforeend","<h2>证据衰减与监控</h2>"+hint("独立研究档案，按小时扫描。模拟样本不进入业务学习和策略晋级。")+
   (monitor?kv({事件:monitor.history,状态:monitor.status,已暂停:monitor.paused?"是":"否",有效样本:monitor.active_n,折算样本:monitor.effective_n??"未知",加权收益:monitor.weighted_gain??"未知",半衰期天数:monitor.half_life_days})+
    bar(btn("mScan","立即扫描"),btn("mSample","录入模拟样本"),btn("mReplay","核对回放"),btn("mPause","紧急暂停"))+
    details("风险和复核单",monitor):btn("mCreate","建立隔离监控")));
  act.mCreate=()=>request("create");act.mScan=()=>request("scan");act.mReplay=()=>request("replay");
  act.mPause=()=>modal("暂停研究监控",field("mReason","原因"),"确认暂停",()=>request("pause",{reason:value("mReason")}));
  act.mSample=()=>modal("合成样本",hint("每个值为一个观测收益，逗号分隔。")+area("mVals","",3)+field("mDays","有效天数","30"),"录入",()=>{
    const values=value("mVals").split(/[,，]/);
    if(values.some(v=>!v.trim()||!Number.isFinite(Number(v))))throw Error("每项必须是有效数字");
    return request("sample",{id:crypto.randomUUID(),gains:values.map(Number),days:Number(value("mDays"))});
  });
  act.drift=()=>send("scan",{signals:{reference:Array.from({length:60},(_,i)=>Math.sin(i)),observed:Array.from({length:60},(_,i)=>Math.sin(i)+(i>=20?2:0))}});
  act.riskHold=()=>send("scan",{signals:{fact_risk:true}});
  act.scopeCheck=()=>send("revalidate",{reason:"人工申请独立重新验证"});
  act.customDrift=()=>modal("输入两组损失序列",hint("分别填写至少 20 个用逗号分隔的值。")+area("refSeries","",3)+area("newSeries","",3),"监测",()=>send("scan",{signals:{reference:value("refSeries").split(",").map(Number),observed:value("newSeries").split(",").map(Number)}}));
  act.ticketReview=j=>modal("记录复核",c.select("scopeChoice",["accept","reject"])+field("scopeReason","复核依据"),"记录",()=>send("review",{ticket:p.tickets[j].id,decision:value("scopeChoice"),reason:value("scopeReason")}))
 }; if(data.scopes.length)act.openScope(0)
}
