// Project data, protocol and scores come only from the loopback API.
const num = x => x == null ? "—" : Number(x).toFixed(4);
const labels = {evidence_coverage:"证据覆盖率",target_rr:"目标倒数排名",tokens:"上下文 Token",safe_rate:"核验通过率",local_gain:"局部收益",
  sentence:"按句",paragraph:"按段",fixed:"固定窗口",bm25:"BM25",bge_m3_pgvector:"BGE-M3 本机",rrf:"本机 RRF",
  project:"本项目已保存文章",demo:"合成检索样本",queued:"排队中",running:"运行中",paused:"已暂停",cancelled:"已取消",failed:"失败",done:"已完成"};
const metricName = key => labels[key] || key;
const group = s => '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:4px 14px">'+s+'</div>';
function selectField(c,id,label,items,active){
  return '<label>'+label+'<select style="display:block;width:100%;margin-top:5px" id="'+id+'">'+items.map(k=>'<option value="'+c.h(k)+'" '+(k===active?'selected':'')+'>'+c.h(metricName(k))+'</option>').join('')+'</select></label>';
}
function blob(name,body,type){
  const a=document.createElement("a");
  a.href=URL.createObjectURL(new Blob([body],{type})); a.download=name; a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),3000);
}
// Embed the exact chart bitmap as a single PDF page without a remote renderer or fonts.
async function chartPDF(canvas){
  const w=canvas.width,h=canvas.height;
  const jpg=await new Promise(ok=>canvas.toBlob(ok,"image/jpeg",.97));
  const enc=new TextEncoder(),parts=[],offset=[];
  let len=0;
  function add(x){const b=typeof x==="string"?enc.encode(x):x;parts.push(b);len+=b.byteLength;}
  function begin(i){offset[i]=len;add(i+" 0 obj\n");}
  add("%PDF-1.4\n");
  begin(1);add("<< /Type /Catalog /Pages 2 0 R >>\nendobj\n");
  begin(2);add("<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n");
  const height=720*h/w;
  begin(3);add("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 720 "+height+"] /Resources << /XObject << /Plot 4 0 R >> >> /Contents 5 0 R >>\nendobj\n");
  begin(4);add("<< /Type /XObject /Subtype /Image /Width "+w+" /Height "+h+" /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length "+jpg.size+" >>\nstream\n");
  add(new Uint8Array(await jpg.arrayBuffer()));add("\nendstream\nendobj\n");
  const stream="q 720 0 0 "+height+" 0 0 cm /Plot Do Q\n";
  begin(5);add("<< /Length "+stream.length+" >>\nstream\n"+stream+"endstream\nendobj\n");
  const start=len;
  add("xref\n0 6\n0000000000 65535 f \n");
  for(const n of offset.slice(1))add(String(n).padStart(10,"0")+" 00000 n \n");
  add("trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n"+start+"\n%%EOF\n");
  return new Blob(parts,{type:"application/pdf"});
}
function plot(c,r){
  const series=Object.entries(r.summary.arms);
  const W=760,H=126+series.length*42;
  const canvas=document.createElement("canvas"); canvas.width=W*4; canvas.height=H*4;
  const g=canvas.getContext("2d"); g.scale(4,4);
  const svg=['<svg xmlns="http://www.w3.org/2000/svg" width="760" height="'+H+'" viewBox="0 0 760 '+H+'" style="max-width:100%;height:auto">'];
  function rect(x,y,w,h,fill){
    g.fillStyle=fill;g.fillRect(x,y,w,h);
    svg.push('<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+fill+'"/>');
  }
  function label(s,x,y,size=14,color="#23383d"){
    g.font=size+'px "Microsoft YaHei",sans-serif'; g.fillStyle=color;g.fillText(s,x,y);
    svg.push('<text x="'+x+'" y="'+y+'" font-family="Microsoft YaHei,sans-serif" font-size="'+size+'" fill="'+color+'">'+c.h(s)+'</text>');
  }
  rect(0,0,W,H,"#fcfcfb");
  label(metricName(r.summary.metric)+" · 文章族等权均值",22,32,18);
  label((r.dataset==="demo"?"合成样本":"项目文章")+" / 本地实测    实验臂 A 为参照    预注册 "+r.stamp.slice(0,12),22,56,12,"#51616e");
  const values=series.map(([,v])=>v.mean).filter(x=>x!=null),lo=Math.min(...values,0),hi=Math.max(...values,0);
  const px=v=>64+(v-lo)*440/(hi-lo||1);
  rect(px(0),68,1,series.length*42,"#aabcb8");
  series.forEach(([k,v],i)=>{
    const y=76+42*i;
    label(k,23,y+17);
    if(v.mean!=null)rect(Math.min(px(0),px(v.mean)),y,Math.abs(px(v.mean)-px(0)),21,i?"#14725d":"#687f8b");
    label(num(v.mean),522,y+17); label("n = "+v.n+"   缺失 "+v.missing,614,y+17,13);
  });
  label("n 为有效文章族数，缺失按查询计。仅供离线分析。",22,H-20,12);
  svg.push("</svg>");
  return {svg:svg.join(""),canvas};
}
function report(c,job){
  const {summary,rows,source,stamp}=job.result;
  const {h,btn,bar,table,details,hint,act,download,inspect}=c;
  act.lbAudit=async()=>{
    const r=await c.api("lab2/audit",{space:c.space,job:job.id});
    inspect("独立复算",'<div id="qcAudit">'+bar(c.tag(r.status),c.tag("样本 "+r.quality.status))+hint("核对预注册、逐行分母、排序和统计量。样本质量单独报告。")+details("设计错误",r.design_errors)+details("复算结果",r.audit)+details("完整检查",r)+"</div>");
  };
  const figure=plot(c,job.result);
  const series=Object.entries(summary.arms).map(([k,r])=>{
    const delta=summary.contrasts[k];
    return [k,r.n,num(r.mean),num(delta?.mean),delta?.ci_95?.map(num).join(" / ")||"—",num(delta?.holm),r.missing];
  });
  const heads=["Arm","Families",summary.metric,"Delta","95% CI","Holm p","Missing"];
  const printed=[heads,...series];
  const note=source+" / "+stamp;
  act.lbOut=async type=>{
    const name="GEO-"+job.id.slice(0,8)+"."+type;
    if(type==="json")return download(name,{registration:job.payload,result:job.result});
    if(type==="csv")return blob(name,"\ufeff"+[["Source","Registration",...heads],...series.map(v=>[source,stamp,...v])].map(v=>v.join(",")).join("\r\n"),"text/csv");
    if(type==="md")return blob(name,"# 文章族配对结果\n\n"+note+"\n\n"+[heads,heads.map(()=>"---"),...series].map(r=>"| "+r.join(" | ")+" |").join("\n")+"\n\n缺失项以破折号表示。局部评估不能结算平台收益。\n","text/markdown");
    if(type==="tex"){
      const esc=s=>String(s).replaceAll("_","\\_").replaceAll("%","\\%").replaceAll("—","--");
      return blob(name,"% "+note+"\n\\begin{tabular}{lrrrrrr}\n\\hline\n"+printed.map(v=>v.map(esc).join(" & ")+" \\\\").join("\n")+"\n\\hline\n\\end{tabular}\n","application/x-tex");
    }
    if(type==="svg")return blob(name,figure.svg,"image/svg+xml");
    if(type==="pdf")return blob(name,await chartPDF(figure.canvas),"application/pdf");
    return blob(name,await new Promise(ok=>figure.canvas.toBlob(ok)),"image/png");
  };
  act.lbRow=i=>{
    const row=rows[i];
    const checkpoint=row.selected_checkpoint==null?"":bar(
      c.tag(row.selected_checkpoint?"选第 "+row.selected_checkpoint+" 轮":"保留原稿"),
      c.tag("通过核验 "+row.safe_checkpoints+" 轮"),
      c.tag("证据覆盖变化 "+num(row.local_evaluation.score))
    );
    inspect("逐样本轨迹",checkpoint+details("核验结论",row.verification)+c.pre(row));
  };
  return '<h2>配对结果</h2>'+figure.svg+table("实验臂|文章族|均值|配对差|95% 区间|校正 p|缺失",series)+
    hint("按文章族配对。查询在族内平均。少于两对时不推断区间或显著性。未观测值显示为 —。")+
    bar(btn("lbAudit","独立复算"),...["csv","json","md","tex","png","svg","pdf"].map(x=>btn("lbOut",x.toUpperCase(),x)))+
    details("统计量与对照",summary)+details("行业分层",job.result.industry)+details("时间分层",job.result.epoch)+
    '<h2>样本轨迹</h2>'+hint("选择一行查看排序、上下文、正文变动与事实核验。")+
    table("文章族|问题|实验臂|预算使用|核验|主指标",rows.map(x=>[h(x.family.slice(0,12)),h(x.query_id.slice(0,10)),x.arm,x.tokens,c.tag(x.verification.status),num(x[summary.metric])]),"lbRow");
}
function jobTable(c,home,train){
  const {table,act,h,api,qs,space,bar,btn,tag,details,main,inspect,pre,hint,error}=c;
  const list=home.jobs.filter(x=>x.kind===(train?"lab2_train":"lab2_experiment"));
  const pending={paused:["resume","cancel"],failed:["retry","cancel"],queued:["pause","cancel"],running:["pause","cancel"]};
  const names={resume:"继续",retry:"重试",cancel:"取消",pause:"暂停"};
  const host=c.$("#lbResult");
  let current,sequence=0;
  async function open(id){
    const token=++sequence;
    const job=await api("jobs/"+id+qs());
    if(!host.isConnected||sequence!==token)return;
    current=id;
    const prog=job.checkpoint;
    const control=(pending[job.status]||[]).map(k=>btn("lbControl",names[k],k));
    const done=job.status==="done";
    host.innerHTML=bar(tag(metricName(job.status),done?"tag":"warn"),tag(id.slice(0,8)),
       prog?.total?tag(prog.done+" / "+prog.total):"",...control,
       train?"":btn("lbCopy","复制配置"),train?"":btn("lbCompare","与向导比较"))+
       (job.error?hint("上次失败类型为 "+job.error+"。请核对文章版本、资料授权和本地模型。"):"")+
       (done?(train?trained(c,home,job):report(c,job)):hint(prog?.phase||"此任务尚未产生完整结论。"))+
       details("冻结配置与预注册",job.payload)+details("队列事件",job.events);
    inspect("执行记录",c.kv({编号:id,尝试:job.attempt,状态:metricName(job.status),进度:prog?prog.done+" / "+prog.total:"排队中"})+
      (train?hint("模型仅在合成留出集运行，申请仅变更影子复核记录。"):pre(job.payload.config)));
    if(!train){
      act.lbCopy=()=>wizard(c,home,job.payload.config);
      act.lbCompare=()=>{
        const other=readStudy(c),frozen=job.payload.config;
        const keys=Object.keys(frozen).filter(k=>JSON.stringify(frozen[k])!==JSON.stringify(other[k]));
        inspect("配置差异",keys.length?keys.map(k=>details(k,{已注册:frozen[k],向导:other[k]})).join(""):hint("两份配置相同"));
      };
    }
    if(["running","queued"].includes(job.status)){
      setTimeout(()=>{if(host.isConnected&&sequence===token)open(id).catch(error);},750);
    }else if(!list.some(v=>v.id===id&&v.status===job.status)){
      const recent=await api("lab2/home"+qs());
      if(host.isConnected&&sequence===token){list.splice(0,list.length,...recent.jobs.filter(x=>x.kind===job.kind));draw();}
    }
  }
  act.lbControl=async action=>{await api("jobs/"+current+"/"+action,{space});await open(current);};
  act.lbOpen=async i=>{await open(list[i].id);host.scrollIntoView({block:"start"});};
  function draw(){
    c.$("#lbJobs").innerHTML=table("研究任务|编号|状态|尝试|创建时间",list.map(x=>[h(train?"合成训练 · "+x.seed:x.title),h(x.id.slice(0,8)),tag(metricName(x.status)),x.attempt,h(new Date(x.created).toLocaleString())]),"lbOpen");
  }
  draw();
  act.lbStart=async id=>{
    await open(id);
    if(host.isConnected){host.scrollIntoView({block:"start"});main.scrollTop=Math.max(0,main.scrollTop-10);}
  };
}

const lines=s=>s.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
const checked=s=>[...document.querySelectorAll(s+" input:checked")].map(x=>x.value);
function readStudy(c){
  const {value,$}=c;
  const query=lines(value("lbQueries"));
  const industry=Object.fromEntries([...document.querySelectorAll("#lbFamily [data-industry]")].filter(e=>e.value.trim()).map(e=>[e.dataset.industry,e.value.trim()]));
  return {dataset:value("lbData"),title:value("lbTitle"),hypothesis:value("lbHyp"),design:value("lbDesign"),
     families:checked("#lbFamily"),queries:query,strategies:checked("#lbStrategies"),
     algorithm:value("lbAlgo"),alternative:value("lbAlt"),model:value("lbModel"),challenger:value("lbChallenger"),
     split:value("lbSplit"),alternate_split:value("lbSplit2"),budget:Number(value("lbBudget")),
     rounds:Number(value("lbRounds")),seed:Number(value("lbSeed")),primary:value("lbMetric"),arms:checked("#lbArms"),
     industry,cutoff:value("lbCutoff"),authorized:$("#lbAuth").checked,preregister:$("#lbReg").checked};
}
function wizard(c,home,v={}){
  const {h,$,value,field,act,boot,project,primary,btn,api,space,bar,inspect,hint,details,tag,pre}=c;
  const select=(id,label,options,current)=>selectField(c,id,label,options,current);
  const text=(id,name,value)=>field(id,name,value);
  const box=(v,name,tick=false)=>'<label style="margin:5px 0"><input type="checkbox" value="'+h(v)+'" '+(tick?"checked":"")+'>'+h(name)+'</label>';
  const count=(id,name,n)=>'<label>'+name+'<input id="'+id+'" type="number" value="'+h(n)+'"></label>';
  const wizard=$("#lbSetup");
  wizard.innerHTML=group(select("lbData","数据集",["demo","project"],v.dataset)+select("lbDesign","实验设计",home.designs,v.design)+
    select("lbMetric","评价器 · 主指标",home.metrics,v.primary))+
    '<div id="lbFamily"></div>'+
    '<label>查询列表 · 每行一个，留空使用数据集已有查询'+c.area("lbQueries",(v.queries||[]).join("\n"),2)+'</label>'+
    '<details id="lbStratPanel"><summary>指定策略 · 正文实验留空时自动选择</summary><div id="lbStrategies">'+group(
      boot.catalog.strategies.map(s=>box(s.strategy_id,s.strategy_id.slice(-4)+" "+s.name,v.strategies?.includes(s.strategy_id))).join(""))+'</div></details>'+
    group(select("lbAlgo","正文规划器",[...boot.algorithms,"DOCUMENT_H2","DOCUMENT_H3","DOCUMENT_H5"],v.algorithm||"ROLLING_H2")+select("lbAlt","对照规划器",[...boot.algorithms,"DOCUMENT_H2","DOCUMENT_H3","DOCUMENT_H5"],v.alternative||"GREEDY")+
    count("lbRounds","正文预算 · 最多 10 步",v.rounds??3)+
    select("lbModel","本地检索模型",home.models,v.model)+select("lbChallenger","对照检索模型",home.models,v.challenger||"bge_m3_pgvector")+
    count("lbBudget","检索预算 · Token",v.budget??64)+
    select("lbSplit","切分方法",home.splits,v.split)+select("lbSplit2","对照切分",home.splits,v.alternate_split||"fixed")+
    count("lbSeed","随机种子",v.seed??42)+
    '<label id="lbCutLabel">时间分界 · UTC<input type="date" id="lbCutoff" value="'+h(v.cutoff)+'"></label>')+
    '<h2>预注册与实验臂</h2>'+group(text("lbTitle","实验名称",v.title||"检索预算与证据保留")+text("lbHyp","待检验假设",v.hypothesis||"切片方式影响预算内证据保留。"))+
    '<div id="lbArms"></div><label id="lbAuthLabel"><input type="checkbox" id="lbAuth"> 已获得所选文章的本地实验授权</label>'+
    '<label><input type="checkbox" id="lbReg"> 确认冻结配置与输入版本。仅在本机执行。</label>'+
    bar(btn("lbPreview","检查实验臂"),btn("lbQC","样本质控"),primary("lbRun","预注册并运行"));
  function family(){
    const demo=value("lbData")==="demo";
    const items=demo?boot.experiment.families.map(x=>[x.id,x.article.split("。")[0]]):project.articles.map(x=>[x.name,x.name+" · v"+x.revision]);
    $("#lbFamily").innerHTML=hint(demo?"查询可填 price 或 trial。检索实测，文章与金标均为合成。":"选择有研究授权的文章。跨行业实验需按篇填写行业。")+
      (items.length?group(items.map(([key,title])=>'<div>'+box(key,title,v.families?.length?v.families.includes(key):demo||c.doc.name===key)+
        (demo?"":'<input placeholder="行业" data-industry="'+h(key)+'" value="'+h(v.industry?.[key])+'">')+'</div>').join("")):hint("请先在项目中保存文章"));
    $("#lbAuthLabel").style.display=demo?"none":"block";
    $("#lbAuth").checked=false;
  }
  function design(){
    const d=value("lbDesign"),flow=["策略消融","算法对照","多轮对照","查询联合优化"].includes(d);
    for(const id of ["lbAlgo","lbRounds"])$("#"+id).parentElement.style.display=flow?"block":"none";
    $("#lbStratPanel").style.display=flow?"block":"none";
    if(!flow)$("#lbStrategies").querySelectorAll("input").forEach(e=>e.checked=false);
    $("#lbAlt").parentElement.style.display=d==="算法对照"?"block":"none";
    $("#lbChallenger").parentElement.style.display=d==="模型对照"?"block":"none";
    $("#lbSplit2").parentElement.style.display=(flow||["模型对照","模块消融"].includes(d))?"none":"block";
    $("#lbCutLabel").style.display=d==="时间外验证"?"block":"none";
    if(flow&&value("lbData")!=="project"){
      $("#lbData").value="project";family();
    }
    if(value("lbData")==="project"&&value("lbMetric")==="evidence_coverage")$("#lbMetric").value=flow?"local_gain":"tokens";
    if(!flow&&value("lbMetric")==="local_gain")$("#lbMetric").value="tokens";
  }
  family();design();
  wizard.onchange=e=>{
    if(e.target.id==="lbData"){family();$("#lbQueries").value="";}
    if(["lbData","lbDesign"].includes(e.target.id))design();
    if(!e.target.closest("#lbArms")&&!["lbReg","lbAuth"].includes(e.target.id))$("#lbArms").innerHTML="";
    if(e.target.id!=="lbReg")$("#lbReg").checked=false;
  };
  act.lbQC=async()=>{
    const r=await api("lab2/quality",{space,config:readStudy(c)});
    inspect("样本质控",'<section id="qcSamples">'+tag(r.status)+hint("按文章族检查模板、泄漏和样本独立性。未测量的项目保持未知。")+
      c.table("问题|等级",r.issues.slice(0,80).map(x=>[h(x.code),h(x.severity)]))+details("样本与分层",r)+"</section>");
  };
  act.lbPreview=async()=>{
    const config=readStudy(c);
    const arms=await api("lab2/prepare",{space,config:{...config,arms:[]}});
    $("#lbArms").innerHTML=bar(...arms.map(x=>box(x.id,"臂 "+x.id,!config.arms.length||config.arms.includes(x.id))));
    inspect("设计矩阵",tag(config.design)+hint("保留 A 臂与至少一个对照。完整、部分因子均须保留设计矩阵。")+
      arms.map(a=>details("臂 "+a.id,a)).join("")+pre(arms[0]));
  };
  act.lbRun=async()=>{
    const config=readStudy(c);
    if(!config.preregister)throw Error("请先确认预注册");
    const id=await api("lab2/run",{space,config});
    $("#lbReg").checked=false;
    await act.lbStart(id);
  };
  if(v.title){wizard.scrollIntoView({block:"start"});act.lbPreview().then(()=>{
    if(v.arms?.length)$("#lbArms").querySelectorAll("input").forEach(e=>e.checked=v.arms.includes(e.value));
  }).catch(c.error);}
}
export async function labPage(c){
  const {api,main,inspect,bar,btn,tag,title,details,table,act,h,hint,qs,space}=c;
  const home=await api("lab2/home"+qs());
  main.innerHTML=title("实验向导",bar(tag("本地配对研究"),btn("lbHistory","历史模型输出"),btn("lbRefresh","刷新")))+
    '<section id="lbSetup"></section><section id="lbResult"></section><h2>已注册实验</h2><div id="lbJobs"></div>';
  inspect("设计提示",hint("先选数据集和主指标，再检查各实验臂。项目文章默认按已保存查询处理。")+
    c.kv({执行模型:"确定性正文执行器",评价:"独立核验与本机检索",统计:"按文章族配对",外部请求:"关闭"})+
    '<h2>设计边界</h2>'+hint("部分因子采用三因素半分设计，主效应与二阶交互混杂。跨行业和时间外验证仅比较冻结算法的分层结果。")+
    details("历史回放核验分布",home.historic_verdicts));
  act.lbRefresh=()=>labPage(c);
  act.lbHistory=()=>{
    const list=home.history;
    if(!list.length){
      c.$("#lbResult").innerHTML=hint("本机缺少历史索引或指纹不符，已停用回放。请核对 BUILD-001 的原始清单和审计表。");
      return;
    }
    c.$("#lbResult").innerHTML=bar("<h2>只读历史回执</h2>",btn("lbReplay","逐稿核对回放"))+'<section id="replay18" aria-live="polite"></section>'+hint("单击记录，在右栏申请查看已留存的可见输出。不会生成新文章。")+
      table("文章族|查询|臂|核验|估算墨点",list.map(x=>[h(x.family),h(x.query),h(x.arm),h(x.recheck),h(x.estimated_ink)]),"lbOld");
    c.$("#lbResult").scrollIntoView();
    act.lbReplay=async()=>{
      const panel=c.$("#replay18");panel.innerHTML=hint("正在核对冻结账本和原始响应…");
      try{
        const r=await api("lab2/replay",{space,local_only:true});
        if(!panel.isConnected)return;
        panel.innerHTML=bar(tag("逐字一致 "+r.candidates+" 稿"),tag(r.requests+" 个相关请求"),btn("lbReplayExport","导出脱敏核对表"))+
          hint("共核对 "+r.ledger_rows+" 条账本。"+r.method.PATCHES+" 稿由补丁重建，"+r.method.DIRECT+" 稿直接比对。仅核对历史结果，不复用到其他文章，不结算。");
        act.lbReplayExport=()=>c.download("历史逐稿核对.json",r)
      }catch(e){panel.innerHTML=hint("未能核对原始回执，禁止重用。");throw e}
    };
    act.lbOld=i=>inspect("历史记录",c.pre(list[i])+btn("lbRaw","在本机查看留存输出",list[i].trace));
    act.lbRaw=async trace=>inspect("历史可见输出",c.pre(await api("lab2/visible",{space,local_only:true,trace})));
  };
  jobTable(c,home,false); wizard(c,home);
}
function trained(c,home,job){
  const {act,modal,field,api,space,numbers,bar,btn,table,details,h,hint,tag}=c;
  const r=job.result,s=r.shadow;
  act.lbSave=()=>c.download("GEO-synthetic-"+job.id.slice(0,8)+".json",r);
  act.lbShadow=async action=>{
    const now=await api("lab2/home"+c.qs());
    const name=action.startsWith("candidate")?job.id:"shadow";
    const base=now.reviews.find(x=>x.name===name)?.revision||0;
    modal("仅作本机研究复核",hint("仅记录操作者自述身份，不赋予正式启用资格。")+
      field("lbActor","复核人")+field("lbReason","审核依据"),"保存研究裁决",async()=>{
        await api("lab2/review",{space,job:job.id,actor:c.value("lbActor"),reason:c.value("lbReason"),action,base});
        await learnPage(c);
      });
  };
  return '<h2>开发集比较</h2>'+table("模型|指标|分数|版本",[...r.comparison,...r.ranking].map(x=>[x.algorithm,x.metric,num(x.score),h(x.run_id.slice(0,12))]))+
    '<h2>独立留出集 · '+h(s.model)+'</h2>'+numbers({样本:s.predictions.length,原基线MSE:num(s.mse.prediction),影子MSE:num(s.mse.shadow),真实训练:r.business_training_rows})+
    hint("前三种模型按开发集均方误差选模。排序模型仅比较同族样本的顺序，分数不可横比。")+
    bar(btn("lbShadow","选择影子版本","shadow"),btn("lbShadow","回退到此版本","rollback"),btn("lbSave","导出合成研究记录"))+
    details("参数与版本",r.models)+details("影子预测与模拟结果",s.predictions)+details("合成训练记录",r.records)+
    '<h2>策略发现 · 隔离区</h2>'+r.quarantine.map(x=>bar(tag(x.strategy_id),tag(x.name),tag("未启用","warn"))+
    c.kv({失败文章族:x.families,兼容父策略:x.compatible_parent,最相似策略:x.nearest_strategy,相似度:num(x.similarity),控制与反例:x.checks.passed?"通过":"未通过"})+
    details("生成的候选 DSL",x.definition)+details("反例执行与未完成任务",{checks:x.checks,tasks:x.test_tasks})+
    bar(btn("lbShadow","建议进入后续测试","candidate_approve"),btn("lbShadow","退回候选","candidate_reject"))).join("");
}
export async function learnPage(c){
  const {api,main,space,qs,title,tag,btn,primary,bar,act,inspect,hint,details,field,numbers,table,h,value}=c;
  const home=await api("lab2/home"+qs());
  const f=home.feedback;
  main.innerHTML=title("学习与发现",bar(tag("研究隔离区"),btn("lbRefresh","刷新")))+
    numbers({业务反馈:f.length,历史候选:home.history.length,真实入训:0,影子版本:home.reviews.filter(x=>x.name==="shadow").length})+
    '<h2>样本资格</h2>'+hint("业务反馈保留特征指纹与版本引用。历史候选仅作描述性分析。缺失真实观测、授权或倾向概率时禁止相应用途。")+
    table("执行|反馈|核验|局部收益|实际结果|排除原因",f.map(r=>[h(String(r.execution_id).slice(0,9)),h(r.action),h(r.verdict),num(r.local_delta),num(r.actual),h(r.screen.join(" · "))]),"lbFeedback")+
    details("历史核验分布",home.historic_verdicts)+'<h2>合成训练与影子评分</h2>'+
    hint("模拟 36 个文章族及 144 条反馈，按时间切分训练、开发与留出测试。只使用决策时已知的查询数和策略数。")+
    bar(field("lbSeed","随机种子",42),primary("lbTrain","建立快照并训练"))+
    '<section id="lbResult"></section><h2>训练历史</h2><div id="lbJobs"></div>';
  inspect("当前影子版本",home.shadow?c.kv({算法:home.shadow.model,测试集:home.shadow.set,基线:num(home.shadow.mse.prediction),影子:num(home.shadow.mse.shadow)}):hint("未选择影子版本。")+
    hint("选择训练记录查看指标、候选策略与反例。"));
  c.side.insertAdjacentHTML("beforeend","<h2>复核记录</h2>"+(home.reviews.map(x=>details(x.body.action+" · v"+x.revision,x.body)).join("")||hint("尚无复核记录")));
  jobTable(c,home,true);
  act.lbFeedback=i=>{
    const event=f[i], receipt=event.local_decision;
    inspect("反馈血缘",(receipt?c.kv({
      建议检查点:receipt.recommended_checkpoint||"原稿",
      接受检查点:receipt.accepted_checkpoint||"原稿",
      证据覆盖变化:num(receipt.observed_candidate_score),
      关联检索对照:receipt.retrieval_study_ids.length
    }):"")+c.pre(event));
  };
  act.lbRefresh=()=>learnPage(c);
  act.lbTrain=async()=>act.lbStart(await api("lab2/train",{space,seed:Number(value("lbSeed"))}));
}
