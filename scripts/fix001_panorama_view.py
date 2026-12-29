"""Local-only FIX-13 article explorer. No remote fonts, tracking, scripts or assets."""

from scripts.v4_viewer import PAGE as BASE

PAGE = (
    BASE.split("</style>", 1)[0].replace("36 篇文章对照", "FIX-001 · 文章对照")
    + r"""
body{background:#f1f3f0;color:#1c3732;line-height:1.65}
header{padding:22px max(4vw,18px);background:#133e37}
header h1{margin:5px 0 8px;font-weight:600}header p{margin:0}
main{max-width:1590px;padding-top:12px}
label{font-size:13px;font-weight:600;min-width:0}
.filter label{min-width:125px}select,input,button{font-size:14px;min-width:0}
.filter label:first-child{flex:1.4}
.toolbar{align-items:center;gap:8px}#list{flex:1;max-width:640px}
.tabs{display:flex;flex-wrap:wrap;gap:7px;margin-bottom:10px}
.sheet{border-radius:8px;padding:18px 20px}
#article{display:grid;grid-template-columns:1.1fr 1fr;gap:14px}
#article>*{min-width:0}
#variant{flex:1;max-width:540px}
#risk{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:8px}
.indicator{display:inline-block;padding:4px 9px;background:#e7efea;border-radius:5px;font-size:13px}
.risk{background:#fff0dc;color:#86481d}.good{background:#d6f0e4;color:#11553e}
.chip{color:#536f68;font-size:13px}
.copy{white-space:pre-wrap;overflow-wrap:anywhere;max-height:470px;min-height:130px;line-height:1.92;font-size:16px;
  background:#f7f9f7;padding:12px;border:1px solid #deebe3;border-radius:6px}
.copy div{margin-bottom:0;min-height:1.92em}
.copy .focus{box-shadow:inset 3px 0 0 #cb802f;background:#fff0d6}
.copy small{display:inline-block;color:#647a70;font-size:11px;min-width:23px;text-align:right}
.scroll td:first-child{font-weight:600}.scroll td{max-width:420px}
.link{color:#0b5c4a;border:0;padding:4px 0;background:none;text-align:left}
.primary{background:#145c50;color:white}
.actions{display:flex;gap:14px;align-items:center;flex-wrap:wrap;margin:8px 0}
.answers{grid-template-columns:repeat(auto-fit,minmax(min(270px,100%),1fr))}
.answer{background:#f5f8f5;padding:14px}.answer p{margin:7px 0}
.answer blockquote{border-left:3px solid #9bbaad;padding-left:10px;margin:8px 0;white-space:pre-wrap}
#reason{margin-top:6px}.chart{grid-template-columns:125px minmax(16px,1fr) 66px}.chart b{text-align:right}
#scope-note{margin-top:10px}
h2{font-weight:600;margin-bottom:10px}h3{margin-bottom:6px}
summary{overflow-wrap:anywhere}pre{max-height:280px}
.title{font-size:19px;font-weight:600;overflow-wrap:anywhere}.muted{font-size:13px}
#rounds{margin-top:10px}.headrow{display:flex;justify-content:space-between;gap:20px;flex-wrap:wrap}
pre:first-child{margin-top:3px}.legend{font-size:13px;color:#45655c;padding:6px 0}
#read h3{font-weight:500;font-size:14px}.answer header{padding:0;background:none;color:#19554a}
#scope-note,.copy,.answer,.sheet{overflow-wrap:anywhere}
@media(max-width:850px){#article{grid-template-columns:1fr;gap:0}.sheet{padding:12px}.filter label{min-width:130px}.toolbar{flex-wrap:wrap}
#list{order:-1;flex-basis:100%}#variant{flex-basis:100%}.copy{max-height:360px}.chart{grid-template-columns:110px 1fr 56px}#copybar h2{width:100%;margin-bottom:0}.tabs button{padding:7px 9px}}
</style></head><body>
<header><small>UNIVERSAL GEO　/　FIX-001　·　本机研究档案</small>
<h1>从原句到引用，逐篇核对优化效果</h1><p id="headline"></p>
<small>全文、提示和模型回执仅供获授权研究人员在本机诊断。任何案例均未取得发布审批。</small></header>
<main><section class="filter">
<label>搜索文章或问题<input type="search" id="search" placeholder="输入编号、标题或关键词"></label>
<label>样本<select id="panel"></select></label><label>主题<select id="sector"></select></label>
<label>结果<select id="outcome"></select></label><label>候选资格<select id="level"></select></label>
<label>操作<select id="op"></select></label><button id="reset">清空筛选</button></section>
<section class="toolbar"><button id="prev">上一篇</button><select id="list" aria-label="文章"></select><button id="next">下一篇</button><small id="count"></small></section>
<div id="main" class="gap"></div>
<section class="sheet"><details id="rounds"><summary>附录 · 独立多轮编辑实验（不并入自然文章）</summary><div id="steps"></div></details></section>
</main><script type="application/json" id="payload">%%PAYLOAD%%</script><script>
"use strict";
const $=id=>document.getElementById(id),data=JSON.parse($("payload").textContent),rows=data.rows,stats=data.summary;
const esc=x=>String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const names={B0:"原稿",B1:"合规固定短答",rawGEO:"普通 GEO",R1:"冻结 V4-R1",B3:"简单规则",B8:"修复后 V4"};
const arms=Object.keys(names),levels=["L0 原始候选","L1 隔离研究","L2 允许转审","L3 可推荐","L4 已批准交付"];
const title=k=>names[k]||k;
const label=(x,t="")=>'<span class="indicator '+t+'">'+esc(x)+'</span>';
const options=arr=>arr.map(([k,v])=>'<option value="'+esc(k)+'">'+esc(v)+'</option>').join("");
const group=(key,arr)=>$(key).innerHTML=options([["","全部"],...arr]);
const pre=x=>"<pre>"+esc(typeof x==="string"?x:JSON.stringify(x,null,2))+"</pre>";
const details=(text,x)=>"<details><summary>"+esc(text)+"</summary>"+pre(x)+"</details>";
let subset=[],index=0,key="B8",role=0,change=0;
$("headline").textContent=stats.cases+" 篇文章 · "+stats.questions+" 个隐藏问题 · "+stats.candidates+" 份候选记录 · "+stats.reviews+" 组双向机审";
group("panel",[["F","自然分布"],["G","机会富集"]]);group("sector",Array.from(new Set(rows.map(x=>x.sector)),v=>[v,v]));
group("outcome",Object.entries(stats.categories).map(([v,n])=>[v,v+" · "+n]));
group("level",levels.map((v,i)=>[i,v]));
group("op",Array.from(new Map(rows.flatMap(x=>Object.values(x.candidates).map(c=>[c.operation,c.name+" · "+c.operation])))));
const filtered=()=>!!($("op").value||$("level").value);
function matches(c){return (!$("op").value||c.operation===$("op").value)&&(!$("level").value||String(c.qualification.level)===$("level").value)}
function allowed(x){return Object.keys(x.options).filter(k=>!filtered()||(k.startsWith("candidate:")&&matches(x.candidates[k.slice(10)])))}
function filter(){
 const q=$("search").value.trim().toLowerCase(),pa=$("panel").value,se=$("sector").value,res=$("outcome").value;
 subset=rows.filter(x=>(!pa||pa===x.panel)&&(!se||se===x.sector)&&(!res||x.tags.includes(res))&&(!q||[x.id,x.title,x.original,...x.visible,...x.questions.map(y=>y.question)].join(" ").toLowerCase().includes(q))&&allowed(x).length);
 index=0;key="B8";$("list").innerHTML=options(subset.map((x,j)=>[j,x.id+"　"+x.title+"　· "+x.sector]));render()
}
function chart(){
 const n=subset.reduce((s,x)=>s+x.questions.length,0);
 return arms.map(a=>{const h=subset.reduce((s,x)=>s+x.questions.filter(r=>r.results[a].adopted).length,0);return '<div class="chart"><span>'+names[a]+'</span><div class="track"><div class="ink" style="width:'+100*h/n+'%"></div></div><b>'+h+' / '+n+'</b></div>'}).join("")
}
function lines(t,delta,left,start=-1,end=-1){
 const mods=new Set();let p=0;
 for(const d of delta){let [a,b]=left?d.slice(1,3):d.slice(3,5);for(let i=a;i<b;i++)mods.add(i)}
 return t.split("\n").map((s,i)=>{const chars=Array.from(s),q=p+chars.length;
  const a=Math.max(0,start-p),b=Math.min(chars.length,end-p);
  const txt=a<b&&start>=0?esc(chars.slice(0,a).join(""))+"<mark>"+esc(chars.slice(a,b).join(""))+"</mark>"+esc(chars.slice(b).join("")):esc(s);
  p=q+1;return '<div class="'+(mods.has(i)?left?"del":"add":"")+'"><small>'+(i+1)+'</small>'+txt+'</div>'}).join("")
}
function locate(span){
 const x=subset[index];if(!span||span[0]<0)return;
 $("left").innerHTML=lines(x.original,x.diff[key],true,...span);
 const node=$("left").querySelector("mark");if(node)node.scrollIntoView({block:"center"})
}
function jump(step){
 const all=subset[index].diff[key];if(!all.length)return;
 change=(change+step+all.length)%all.length;
 for(const [col,at]of [["left",1],["right",3]]){
  const pane=$(col),row=pane.children[Math.min(all[change][at],pane.children.length-1)];
  pane.querySelectorAll(".focus").forEach(z=>z.classList.remove("focus"));if(row){row.classList.add("focus");pane.scrollTop=row.offsetTop-pane.firstElementChild.offsetTop-28}
 }
 $("position").textContent=(change+1)+" / "+all.length+" 处"
}
function vote(x){
 const labels={source:"原稿较好",edit:"候选较好",tie:"相当",unknown:"存疑"};
 const records=Object.entries(x.reviews);
 if(!records.length)return '<p>演练模式，未运行机审。</p>';
 return '<div class="scroll"><table><thead><tr><th>对照原稿</th><th>事实</th><th>表达</th><th>机审处置</th><th>范围</th></tr></thead><tbody>'+records.map(([a,r])=>'<tr><td>'+names[a]+'</td><td>'+labels[r.votes.fact.outcome]+'</td><td>'+labels[r.votes.style.outcome]+'</td><td>'+esc(r.status)+'</td><td>'+(r.spans.excerpt?"局部摘录":"完整正文")+'</td></tr>').join("")+'</tbody></table></div>'+records.map(([a,r])=>details(names[a]+" · 初评、交换复评、独立打分与待审原因",r)).join("")
}
function answers(x){
 const q=x.questions[role],t=q.results[key],a=arms.includes(key)?arms:[...arms,...(t?[key]:[])];
 $("ask").innerHTML='<div class="tabs">'+x.questions.map((r,i)=>'<button class="'+(i===role?"on":"")+'" data-ask="'+i+'">'+(i===0?"主隐题":"辅助隐题")+'</button>').join("")+'</div><h3>'+esc(q.question)+'</h3><button id="locate-ref" class="fact">原文依据 · '+esc(q.fact)+'</button><p class="chip">参考答案　'+esc(q.answers.join("、"))+'</p><p class="muted">'+(t?"当前方案有实测记录。相同提示可共用一次请求。":"当前候选没有独立作答，以下仅列六个实际对照。")+'</p><div class="answers">'+a.map(k=>{
 const r=q.results[k];
 return '<article class="answer"><h3>'+esc(k.startsWith("candidate:")?"所选候选":title(k))+'</h3>'+label(r.correct?"回答正确":"回答未通过",r.correct?"good":"risk")+" "+label(r.adopted?"严格引用":"未严格引用",r.adopted?"good":"risk")+'<p>'+esc(r.answer||"未作答")+'</p><blockquote>'+esc(r.quote||"无引文")+'</blockquote><small>来源 '+esc(r.source||"无编号")+'　'+esc(r.source_role||"未定位")+' · '+(r.hit?"证据命中":"证据未命中")+'</small>'+details("检索片段、来源与实际回执",x.receipts[r.local])+'</article>'}).join("")+'</div>';
 $("locate-ref").onclick=()=>locate(q.range);
 document.querySelectorAll("[data-ask]").forEach(b=>b.onclick=()=>{role=Number(b.dataset.ask);answers(x)})
}
function compare(x){
 const delta=x.diff[key],c=x.candidates[key.startsWith("candidate:")?key.slice(10):key==="B8"?x.selected:""];
 $("left").innerHTML=lines(x.original,delta,true);$("right").innerHTML=lines(x.options[key],delta,false);
 $("risk").innerHTML=label(delta.length?"正文有变动":"与原稿逐字相同")+(c?label(levels[c.qualification.level],c.qualification.level>=3?"good":"risk")+label("核验 "+c.risk)+label(c.substantive?"实质改动":"保留或排版"):"")+label("无交付审批","risk");
 const reasons=c?[...new Set([...(c.proof.reasons||[]),...Object.values(c.qualification.failures).flat()])]:[];
 $("checks").innerHTML='<p class="legend">'+esc(c?"风险与缺失项　"+(reasons.join(" · ")||"未发现待补项"):"对照组只显示独立核验结果，不能继承同文其他操作的权限。")+'</p>'+details("事实核验、资格及编辑区间",c||x.audits[key])+details("编辑指令与操作依据",x.instructions[key]||c?.prompt||c?.instruction||"按冻结版本保留原文。")+details("逐段差异坐标，零起始、右端不含",delta);
 $("position").textContent=delta.length?"共 "+delta.length+" 处":"无差异";
 $("up").disabled=$("down").disabled=!delta.length;change=-1;
 $("up").onclick=()=>jump(change<0?0:-1);$("down").onclick=()=>jump(1);
 answers(x)
}

function render(){
 $("list").value=index;$("count").textContent=(subset.length?index+1:0)+" / "+subset.length+" 篇";
 $("prev").disabled=index<=0;$("next").disabled=index+1>=subset.length;
 if(!subset.length){$("main").innerHTML='<section class="sheet">没有匹配的文章。请更换筛选条件。</section>';return}
 const x=subset[index],choices=allowed(x);role=0;
 if(!choices.includes(key))key=choices[0];
 $("main").innerHTML='<section class="sheet"><div class="headrow"><div class="title">'+esc(x.id+"　"+x.title)+'</div>'+label(x.panel==="F"?"自然分布":"机会富集")+'</div><div class="actions">'+label(x.sector)+label(x.supplement?"结果补例":"固定展示组")+x.tags.map(t=>label(t)).join("")+'</div><p id="reason">最终研究稿采用 '+esc(x.selected)+"。"+esc(x.reason)+'</p><div class="legend">设计问题 · 点击定位原文证据</div>'+x.diagnosis.map((d,i)=>'<button class="fact" data-diag="'+i+'">'+esc(d.query)+"　"+esc(d.intent)+'<br><small>'+esc(d.evidence||"未定位")+'</small></button>').join("")+
 details("问题诊断与候选决策",x.diagnosis)+'</section>'+
 '<section class="sheet" id="read"><div class="actions" id="copybar"><h2>全文对照</h2><select aria-label="选择方案" id="variant">'+options(choices.map(k=>[k,arms.includes(k)?title(k):"L"+x.candidates[k.slice(10)].qualification.level+" · "+x.candidates[k.slice(10)].name+" · "+k.slice(10)]))+'</select></div>'+
 '<div class="tabs">'+arms.filter(a=>choices.includes(a)).map(a=>'<button data-arm="'+a+'">'+names[a]+'</button>').join("")+'</div><div id="risk"></div><div class="actions"><button id="up">上处差异</button><button id="down">下处差异</button><small id="position"></small><small>左侧橙色为删除或替换，右侧绿色为新增或替换。</small></div>'+
 '<div id="article"><div><h3>原文 · '+Array.from(x.original).length+' 字符</h3><div class="copy" id="left"></div></div><div><h3 id="variant-title"></h3><div class="copy" id="right"></div></div></div><div id="checks"></div></section>'+
 '<section class="sheet"><details><summary>原文事实清单 · '+x.facts.length+' 条抽取记录</summary><p class="legend">数字为字符区间，起始位置为 0，终点不计入。未知属性保留 UNKNOWN。</p>'+x.facts.map((f,i)=>'<button class="fact" data-fact="'+i+'">'+esc(f.range.join("–")+"　"+f.text)+'</button>'+details("事实属性",f)).join("")+'</details></section>'+
 '<section class="sheet"><h2>隐藏问题与严格引用</h2><div id="ask"></div></section>'+
 '<section class="sheet"><h2>双向机审与独立打分</h2><p class="muted">同一模型的多次判断。仅列下表已执行的对照，其余候选未单独机审。</p>'+vote(x)+'</section>'+
 '<section class="sheet"><h2>当前筛选文章的严格引用</h2>'+chart()+'<p id="scope-note" class="muted">分母为当前文章所有隐藏题。展示组含主题配额与结果补例，不能由此推断总体效果。</p></section>';
 document.querySelectorAll("[data-diag]").forEach(b=>b.onclick=()=>locate(x.diagnosis[Number(b.dataset.diag)].span));
 document.querySelectorAll("[data-fact]").forEach(b=>b.onclick=()=>locate(x.facts[Number(b.dataset.fact)].range));
 const view=k=>{key=k;$("variant").value=key;$("variant-title").textContent=$("variant").selectedOptions[0].textContent+" · "+Array.from(x.options[key]).length+" 字符";
 document.querySelectorAll("[data-arm]").forEach(b=>b.classList.toggle("on",b.dataset.arm===key));compare(x);$("left").scrollTop=$("right").scrollTop=0};
 $("variant").onchange=()=>view($("variant").value);
 document.querySelectorAll("[data-arm]").forEach(b=>b.onclick=()=>view(b.dataset.arm));
 view(key)
}
$("steps").innerHTML='<p class="muted">合成压力用例，逐步重放并逆向恢复。展示路径不等于交付许可，不能据此判断自然收益。</p>'+data.rounds.map(r=>'<details><summary>'+esc(r.case)+" · "+r.steps.length+' 步</summary>'+pre(r.questions)+'<h3>原稿</h3>'+pre(r.original)+r.steps.map((s,i)=>'<h3>第 '+(i+1)+" 步 · "+esc(s.operation)+'</h3>'+pre(s.text)+details("预算、路径资格与核验",s.audit)).join("")+'</details>').join("");
$("list").onchange=()=>{index=Number($("list").value);render()};
$("prev").onclick=()=>{index--;render()};$("next").onclick=()=>{index++;render()};
const filters=["panel","sector","outcome","op","level"];
filters.forEach(k=>$(k).onchange=filter);$("search").oninput=filter;
$("reset").onclick=()=>{for(const k of [...filters,"search"])$(k).value="";filter()};filter();
function openCase(){const [id,a]=location.hash.slice(1).split("/");const i=rows.findIndex(r=>r.id===id);if(i<0||!arms.includes(a))return;$("reset").click();index=i;key=a;render()}
window.onhashchange=openCase;openCase()
</script></body></html>"""
)
