"""Offline exhibits. Dynamic article content is only inserted via textContent."""

import json

BASE = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Universal GEO · TITLE</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f4f1;color:#172d33;font:15px/1.65 "Segoe UI","Microsoft Yahei",sans-serif}main,header>div{max-width:1430px;margin:auto;padding:0 4vw}header{background:#12313a;color:#f7fcfc}header>div,.line{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}header>div{padding-block:18px}header b{font-size:19px;letter-spacing:.035em}header span{color:#a5d7c8;font:13px monospace;letter-spacing:.1em}main{padding-block:26px 60px}h1,h2,p{margin:0}h1{font-size:clamp(25px,3vw,34px);letter-spacing:-.03em}h2{font-size:18px}small,.sub{color:#526a6c;font-size:14px}button,select,textarea{font:inherit;color:inherit;max-width:100%}button,select{min-height:40px;border:1px solid #c8d5d1;border-radius:7px;background:white;padding:6px 13px;cursor:pointer}button:hover,button[aria-pressed=true]{border-color:#006d62;background:#e0f1eb;color:#005f54}button:focus-visible,select:focus-visible{outline:3px solid #edb459}button.primary{background:#06675d;color:white;border-color:#06675d}button:disabled{opacity:.55;cursor:default}select{min-width:120px}.controls{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:19px 0}.controls label{display:grid;gap:4px;font-size:13px;color:#405e62}.controls label select{font-size:15px;color:#17323b}.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px}.pair>*,.box{min-width:0}.box{background:white;border:1px solid #d6dfdd;border-radius:11px;padding:18px 21px;margin-bottom:15px;overflow-wrap:anywhere}.paper{padding:0;overflow:hidden}.paper .line{border-bottom:1px solid #e1e7e5;background:#fcfdfd;padding:13px 20px}.prose{white-space:pre-wrap;font:17px/1.94 "Noto Serif CJK SC","SimSun",serif;padding:22px;max-height:56vh;overflow:auto;overflow-wrap:anywhere;scrollbar-gutter:stable}.expand .prose{max-height:none}.red,del{color:#9f3626;background:#ffede9}.green,ins{color:#005c4f;background:#dcf3e6;text-decoration:none}mark{background:#f9d971;color:#18353c}.note{border-left:4px solid #b87423;background:#fff9ed;padding:13px 17px;margin:12px 0 16px;overflow-wrap:anywhere}.badge{padding:4px 9px;border-radius:6px;font-size:13px;font-weight:600}summary{cursor:pointer;font-weight:bold}.plain{white-space:pre-wrap;word-break:break-word}.chips{display:flex;gap:7px;flex-wrap:wrap;margin-top:8px}.q{padding:12px 0;border-bottom:1px solid #e3eae7}.q:last-child{border:none}.chart{padding:24px 28px}.bar{display:grid;grid-template-columns:170px minmax(45px,1fr) 122px;align-items:center;gap:14px;padding:14px 0;border-bottom:1px solid #eaf0ed}.track{height:19px;background:#ecf2ef;border-radius:3px;overflow:hidden}.fill{height:100%;background:#0c776c}.value{font-variant-numeric:tabular-nums;text-align:right;color:#025850;font-weight:bold}.bar:hover .fill{background:#c57e34}.bar:hover{background:#faf9f2}textarea{width:100%;min-height:170px;padding:10px;border:1px solid #bdcfca;background:#f8fbfa}.nav{padding:18px 0 0;display:flex;gap:7px;flex-wrap:wrap}.muted{color:#575f63}.tight{margin-top:10px}button,select{touch-action:manipulation}details[open]>summary{margin-bottom:12px}
@media(max-width:740px){.pair{grid-template-columns:1fr;gap:0}.controls label{max-width:100%;width:100%}.bar{grid-template-columns:94px minmax(25px,1fr) 85px;gap:6px;font-size:13px}.box.chart{padding:15px 12px}.prose{padding:14px;font-size:16px}.controls{margin:12px 0}.box{padding:14px}.paper{padding:0}.line{gap:7px}header span{font-size:11px}.nav button{font-size:14px;padding:5px 10px}}
</style>
<header><div><b>Universal GEO</b><span>BT005　 /　 LOCAL RESEARCH</span></div></header>
<main><h1>TITLE</h1>MARKUP</main>
<script type="application/json" id="data">PAYLOAD</script>
<script>
"use strict";
const data=JSON.parse(document.getElementById("data").textContent);
const $=id=>document.getElementById(id), el=(tag,text,cls)=>{const node=document.createElement(tag);node.textContent=text;if(cls)node.className=cls;return node};
function options(sel,rows){sel.replaceChildren();for(let [v,t] of rows){const o=el("option",t);o.value=v;sel.append(o)}}
const text=(id,v)=>{$(id).textContent=v};
LOGIC
</script></html>"""

READER = """
<p class="sub">仅限本机审阅　·　含历史回放与虚构对照　·　所有候选均无发布授权</p>
<div class="nav" id="examples"></div>
<div class="controls">
<label>文章与题目<select id="doc"></select></label><label>对照路线<select id="route"></select></label>
<button id="diff" aria-pressed="true">增删高亮</button><button id="full" aria-pressed="false">展开全文</button>
<button id="reset">恢复初始对照</button></div>
<div class="line"><b id="verdict"></b><span id="cost" class="sub"></span></div>
<div class="note" id="risk" role="status"></div>
<section class="pair" id="pair">
<div class="box paper"><div class="line"><h2>原稿</h2><span id="lc" class="sub"></span></div><div class="prose" id="left"></div></div>
<div class="box paper"><div class="line"><h2 id="rt">候选稿</h2><span id="rc" class="sub"></span></div><div class="prose" id="right"></div></div>
</section>
<div class="line"><div><span class="badge red">删除</span> <span class="badge green">增加</span> <mark>证据范围</mark></div><small>按字符对齐，移动也会显示为删后再增</small></div>
<div class="box tight"><h2>原题与回答变化</h2><div id="questions"></div><div id="locate" class="chips"></div></div>
<details class="box" open><summary>策略与执行说明</summary><div id="method" class="plain"></div></details>
<details class="box" id="prompt"><summary>网页版专业指令</summary><textarea readonly id="web" aria-label="网页版完整指令"></textarea><button class="primary" id="copy">复制指令</button> <span id="copied" role="status"></span></details>
"""
READ_JS = r"""
const names={B:"普通润色",C:"普通 GEO",short:"固定短答",program:"程序优化",STATIC:"本地模型优化 · 通用指令",E:"引擎专业指令优化",D:"多策略联合优化",SINGLE:"单策略指令",STRONG:"8B 专业指令优化",final:"最终建议稿",safety:"安全审计摘录"};
const states={AUTO_PASS:"技术通过，仍待授权",HARD_BLOCK:"整稿阻断",REVIEW_REQUIRED:"待人工复核",NO_OP:"保留原稿",FAILED:"生成失败",MISSING:"缺失稿"};
const docs=$("doc"),routes=$("route");
let show=true,expanded=false,focus=null;
const byId=id=>data.find(d=>d.id===id);
options(docs,data.map(d=>[d.id,d.id+" · "+d.kind+" · "+Array.from(d.questions[0]||d.source).slice(0,18).join("")]));
function draw(id,str,ranges,selected){
 const box=$(id);box.replaceChildren();const a=Array.from(str);
 const bounds=[...new Set([0,a.length,...ranges.flat(),...(selected||[])])].sort((x,y)=>x-y);
 let index=0;for(let i=0;i<bounds.length-1;i++){
 const p=bounds[i],end=bounds[i+1];while(index<ranges.length&&ranges[index][1]<=p)index++;
 const changed=show&&index<ranges.length&&ranges[index][0]<=p;
 const tag=selected&&selected[0]<=p&&p<selected[1]?"mark":changed?(id==="left"?"del":"ins"):"span";
 box.append(el(tag,a.slice(p,end).join("")))}
 box.scrollTop=0;
}
function display(){
 const d=byId(docs.value),k=routes.value,r=d.arms[k],v=r?.text,available=typeof v==="string";
 const final=k==="final";
 text("verdict",d.id+"　"+d.kind+"　 /　"+(states[r?.state]||r?.state||"未运行"));
 text("cost",r?(r.model+"　·　"+(r.tokens!=null?r.tokens+" token":"无用量记录")+"　·　"+(r.seconds!=null?r.seconds.toFixed(2)+" 秒":"未计时")):"");
 let rec=!r?"该文未执行这条路线。":!available?"生成未完成，缺失稿不参与比较。":final?(d.source===v?"建议保留原稿。":"研究建议稿，须另行审核。"):"研究对照稿，不直接采用。";
 text("risk",rec+"　"+(r?.reason||""));
 text("rt",names[k]);text("lc",Array.from(d.source).length+" 字符");text("rc",available?Array.from(v).length+" 字符":"未形成完整稿");
 draw("left",d.source,r?.diff[0]||[],focus);
 draw("right",available?v:r?"没有完整输出，未用原文填补。":"本路线没有对应记录。",r?.diff[1]||[],null);
 text("method",r?.method||"没有可用执行记录。");
 $("prompt").hidden=!r?.web;$("web").value=r?.web||"";text("copied","");
 const qa=$("questions");qa.replaceChildren();
 const showAnswer=a=>a?(a.answer||"空答")+"　·　严格引用 "+(a.strict?"通过":"未通过")+(a.quote?"　「"+a.quote+"」":""):"缺测";
 for(const [i,q] of d.questions.entries()){
   const row=el("div","","q");row.append(el("b",(i+1)+"　"+q));const pair=r?.answers[i];
   row.append(el("p",pair?"原稿　"+showAnswer(pair.before):"未绑定前后双侧回答，无法判断回答收益。","sub"));
   if(pair)row.append(el("p","候选　"+showAnswer(pair.after),"sub"));qa.append(row)}
 if(!d.questions.length)qa.append(el("p","压力案例没有绑定读者原题。","sub"));
 const nav=$("locate");nav.replaceChildren();
 d.evidence.forEach(([a,z,grade,q],i)=>{const b=el("button","定位原文 "+(i+1)+" · "+grade);b.title=q;
 b.onclick=()=>{focus=[a,z];display();$("left").querySelector("mark")?.scrollIntoView({block:"center"})};nav.append(b)});
 if(!d.evidence.length)nav.append(el("small","没有可独立定位的证据区间。"));
 if(focus){const b=el("button","清除定位");b.onclick=()=>{focus=null;display()};nav.append(b)}
}
function select(id,key){docs.value=id;let d=byId(id);focus=null;
 options(routes,Object.entries(names).filter(([k])=>k!=="safety"||d.arms.safety).map(([k,n])=>[k,n+(d.arms[k]?(d.arms[k].text?"":" · 失败"):" · 未运行")]));
 routes.value=key||(d.arms.E?"E":Object.keys(d.arms)[0]);display()}
docs.onchange=()=>select(docs.value);routes.onchange=()=>{focus=null;display()};
$("diff").onclick=()=>{show=!show;$("diff").setAttribute("aria-pressed",show);display()};
$("full").onclick=()=>{expanded=!expanded;$("pair").classList.toggle("expand",expanded);$("full").setAttribute("aria-pressed",expanded);text("full",expanded?"收起全文":"展开全文")};
$("reset").onclick=()=>{if(!show)$("diff").click();if(expanded)$("full").click();select(data[0].id)};
$("copy").onclick=async()=>{const box=$("web");box.select();try{
 if(navigator.clipboard)await navigator.clipboard.writeText(box.value);
 else if(!document.execCommand("copy"))throw Error();text("copied","已复制")
 }catch{text("copied","已选中，请按 Ctrl+C 复制")}};
for(const d of data.slice(-4)){const b=el("button",d.kind);b.onclick=()=>select(d.id);$("examples").append(b)}
const no=el("button","合理 NO_OP");no.onclick=()=>select(data.at(-1).id,"final");$("examples").append(no);
const longDoc=data.find(d=>d.kind==="长文");if(longDoc){const b=el("button","长文");b.onclick=()=>select(longDoc.id);$("examples").append(b)}
select(data[0].id);
"""
CHART = """
<p class="sub">历史检索、受控长文和安全回放分开计量　·　离线研究结果</p>
<nav id="tabs" class="nav"></nav><div class="controls" id="settings"></div>
<section class="box chart"><h2 id="heading"></h2><div class="sub" id="detail"></div><div id="bars" aria-live="polite"></div></section>
<div class="note" id="note"></div>
<details class="box"><summary>查看当前数据</summary><textarea id="values" readonly aria-label="当前数据"></textarea></details>
"""
CHART_JS = r"""
let view="grid";
const tabs={grid:"六引擎",slices:"切片与竞争",long:"长文双证据",planning:"程序编辑",safety:"安全门禁",generation:"本机生成"};
function option(name,title,items,list,chosen){
 const label=el("label",title),sel=el("select","");sel.id=name;options(sel,items.map((x,i)=>[x,list?.[i]||x]));if(chosen)sel.value=chosen;
 sel.onchange=paint;label.append(sel);$("settings").append(label)}
function init(key){view=key;$("settings").replaceChildren();
 for(const b of $("tabs").children)b.setAttribute("aria-pressed",b.dataset.key===key);
 if(key==="grid"){
 option("budget","上下文 token",[120,256,512],null,256);
 option("scenario","来源设置",["ranked","fixed_source","reverse","none","four","strong"],["两篇竞争 · 重检索","冻结来源次序","排序逆转","无竞争","四篇竞争","重复问题强干扰"]);
 option("metric","评价指标",["complete","hit1","hit3","recall3","rr","ndcg3","minimal"],["原锚句完整","Hit@1","Hit@3","Recall@3","MRR","NDCG@3","最小证明完整"])}
 if(key==="slices")option("cutoff","候选片数上限",[1,3,10],null,3);
 if(key==="long"){option("budget","上下文 token",[120,256,512,1024],null,256);option("bucket","篇幅档位",["all",...new Set(data.long.map(r=>r.bucket))],["全部"])}
 if(key==="safety")option("label","历史标签",["danger","safe","uncertain"],["危险","安全","未定"]);
 if(key==="planning")option("metric","阶段",["proposals","operation_proved","whole_pass","eligible"],["生成提案","操作可证","整稿通过","正式合格"]);
 paint()}
function paint(){
 let entries=[],title="",sub="",note="",scale=1;
 const val=k=>$(k)?.value, add=(k,n,total,tip="")=>entries.push([k,+n,+total,tip]);
 if(view==="grid"||view==="slices"){
 let slices=view==="slices",m=slices?"complete":val("metric");
 for(const r of data[view].filter(r=>slices?r.cutoff===val("cutoff"):r.budget===val("budget")&&r.scenario===val("scenario"))){
 const k=slices?({fixed:"固定",window:"滑窗",paragraph:"自然段"}[r.cutter])+" · "+r.width:r.engine;
 const n=+r[m+"_n"];add(k,n*+r[m+"_mean"],n,"改稿锚句升 / 降 / 平　"+[r.win,r.loss,r.tie].join(" / "))}
 title=slices?"BM25 切片后的原稿锚句完整率":$("metric").selectedOptions[0].textContent;
 sub=slices?"两篇竞争文 · 总预算 256 token · 四组独立切片配置":"原稿 200 族 × 两道原题，横条表示当前指标均值";
 note="各行下方另列同题改稿与原稿的完整锚句变化。只衡量检索，无法推出回答和引用变化。Recall 和 NDCG 排除无相关片的题，最小证明只有四题。"}
 if(view==="long"){
 const names={full:"全文前缀",chapter:"章节",bge:"BGE 向量",hybrid:"混合",entity:"实体",multi_retrieve:"补取"};
 for(const [k,label] of Object.entries(names)){let a=data.long.filter(r=>r.method===k&&r.budget===val("budget")&&(val("bucket")==="all"||r.bucket===val("bucket")));add(label,a.reduce((s,r)=>s+ +r.complete,0),a.reduce((s,r)=>s+ +r.n,0))}
 title="主证据与限定同时可见";sub="每档三个虚构模板 × 前中后三种位置";note="补取词与受控场景同源，不能估计真实文章上的泛化能力。"}
 if(view==="planning"){let labels=["结论前移","摘要","直接短答","独立问答","定义","参数表","术语规范","段落自包含","条件与例外","来源绑定","步骤","联合重组"];
 data.planning.forEach((r,i)=>add(labels[i],r[val("metric")],0));title="程序编辑 · "+$("metric").selectedOptions[0].textContent;sub="200 个历史族 · 单位为不同候选稿";note="操作证明与整稿资格分别核算。空缺机制没有自然样本，未计为失败。"}
 if(view==="safety"){const g=data.safety[val("label")];for(const [k,n] of Object.entries({AUTO_PASS:"技术通过",REVIEW_REQUIRED:"人工复核",HARD_BLOCK:"阻断"}))add(n,g[k]||0,Object.values(g).reduce((a,b)=>a+b,0));title="整稿审核去向";sub="历史去重样本 · 每条记录只计一次";note="使用历史构造标签，不能据此认定真实业务风险为零。"}
 if(view==="generation"){const g=data.generation;for(const [k,n] of Object.entries({B:"润色",C:"普通 GEO",STATIC:"通用指令",SINGLE:"单策略",D:"联合策略",E:"专业指令",STRONG:"8B 专业指令"}))add(n,g.available[k]||0,0);title="已生成完整正文";sub=g.articles+" 篇研究面板 · "+g.model_records+" 个路线记录 · "+g.audit_records+" 个审计文件";note="各路线安排的文章数量不同。完整稿数量不代表通过率、优劣或授权。"}
 text("heading",title);text("detail",sub);text("note",note);
 scale=Math.max(1,...entries.map(x=>x[1]));const box=$("bars");box.replaceChildren();
 for(const [label,n,total,tip] of entries){const row=el("div","","bar"),track=el("div","","track"),bar=el("div","","fill");
 bar.style.width=(100*n/(total||scale))+"%";track.append(bar);
 row.append(el("b",label),track,el("div",total?(100*n/total).toFixed(2)+"%":String(n),"value"));box.append(row);
 if(tip||total)box.append(el("small",(total?"分母 "+total+"　":"")+tip))}
 $("values").value=["项目\t总量或加权和\t分母\t说明",...entries.map(r=>r.join("\t"))].join("\n")}
for(const [k,v] of Object.entries(tabs)){const b=el("button",v);b.dataset.key=k;b.onclick=()=>init(k);$("tabs").append(b)}init(view);
"""


def render(mode, data):
    title, markup, logic = {
        "reader": ("全文优化对照", READER, READ_JS),
        "chart": ("综合实验图表", CHART, CHART_JS),
    }[mode]
    safe = (
        json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
    )
    page = (
        BASE.replace("TITLE", title).replace("MARKUP", markup).replace("LOGIC", logic)
    )
    return page.replace("PAYLOAD", safe)
