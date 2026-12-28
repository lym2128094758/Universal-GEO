"""Offline private viewer. Dataset text is escaped before display and never fetched."""

PAGE = r"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Universal GEO · 36 篇文章对照</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f2f5f4;color:#162928;font:15px/1.75 system-ui,"Microsoft YaHei",sans-serif}header{background:#103c37;color:white;padding:26px max(4vw,18px)}h1,h2,h3,p{margin:0 0 .55em}h1{font-size:clamp(23px,3.1vw,34px);letter-spacing:.01em}h2{font-size:21px}h3{font-size:16px}header p,header small{color:#d0e4da}small{color:#566c66}main{max-width:1660px;margin:auto;padding:20px max(3vw,16px)}.filter,.toolbar{display:flex;gap:12px;align-items:end;flex-wrap:wrap}.filter{padding:12px 0 18px}.filter label{display:grid;grid-template-columns:minmax(0,1fr);gap:4px;min-width:150px;flex:1}select,input,button{max-width:100%;padding:9px 12px;background:#fff;color:#17433c;border:1px solid #aec5bf;border-radius:6px;font:inherit;line-height:1.45}button{cursor:pointer}button:hover,button:focus,button.on{background:#145c50;color:#fff}button:disabled{opacity:.5;cursor:auto}.sheet{background:white;border:1px solid #d9e4e0;border-radius:11px;padding:19px;margin-bottom:16px;min-width:0}.columns{display:grid;grid-template-columns:1fr 1fr;gap:16px}.columns>*{min-width:0}.copy{font:16px/1.95 "Microsoft YaHei",sans-serif;white-space:pre-wrap;overflow-wrap:anywhere;max-height:545px;overflow:auto;padding-right:7px}.copy div{margin-bottom:10px}.del{background:#ffe9df}.add{background:#d9f4e8}.active,mark{background:#ffe99a;color:#132d2d}summary{cursor:pointer;color:#12544c;padding:8px 0;font-weight:600}details{border-top:1px solid #e1eae6;margin-top:9px}pre{font:14px/1.7 system-ui,sans-serif;white-space:pre-wrap;overflow-wrap:anywhere;max-height:400px;overflow:auto}table{width:100%;border-collapse:collapse;text-align:left}th,td{padding:9px 10px;border-bottom:1px solid #d9e4e0;vertical-align:top;overflow-wrap:anywhere}th{color:#365f59;font-weight:500}.scroll{overflow:auto}.scroll table{min-width:620px}b{color:#124f45}.label{display:inline-block;margin:0 8px 4px 0;background:#e0ede8;color:#18594e;border-radius:5px;padding:3px 7px}.chart{display:grid;grid-template-columns:115px 1fr 80px;gap:8px;align-items:center;margin-top:6px}.track{height:13px;background:#edf2f0;border-radius:3px}.ink{height:100%;border-radius:3px;background:#258574}.muted{color:#526761}.warn{color:#8f3c13}.gap{margin-top:18px}.metric{color:#c4e8dc;font-weight:500}.primary{background:#145c50;color:white}.fact{display:block;width:100%;margin-bottom:5px;text-align:left}.answers{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(250px,100%),1fr));gap:11px}.answer{padding:12px;background:#f3f7f6;border-radius:6px;min-width:0;overflow-wrap:anywhere}.answer p{font-size:14px}.small{font-size:13px}.copy small{margin-right:9px;user-select:none}.pad{padding:10px 0}
@media(max-width:800px){.columns{grid-template-columns:1fr}.sheet{padding:13px}.filter label{min-width:135px}.copy{max-height:360px}.chart{grid-template-columns:100px 1fr 62px}}
</style></head><body>
<header><small>UNIVERSAL GEO　/　V4 · 本机研究档案</small><h1>36 篇文章的改稿与引用对照</h1>
<p id="summary"></p><small>仅限本机　·　原始资料和模型回执未获再分发授权　·　机器判断不能代替人工批准</small></header>
<main><div class="filter">
<label>文章、问题或原文<input id="search" type="search" placeholder="输入编号或关键词"></label>
<label>主题<select id="sector"></select></label><label>观测结果<select id="outcome"></select></label><label>存在的操作<select id="op"></select></label>
<button id="reset">清空筛选</button></div>
<div class="toolbar"><button id="prev">上一篇</button><select id="list" aria-label="文章"></select><button id="next">下一篇</button><small id="total"></small></div>
<div id="content" class="gap"></div></main>
<script type="application/json" id="payload">%%PAYLOAD%%</script>
<script>
"use strict";
const $=id=>document.getElementById(id),data=JSON.parse($("payload").textContent),rows=data.rows,stats=data.stats;
const esc=x=>String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const names={NO_OP:"原稿",rawPlain:"普通润色",rawGEO:"普通 GEO",rawE06:"固定短答",V4:"V4 最终稿"};
const pretty=x=>"<pre>"+esc(typeof x==="string"?x:JSON.stringify(x,null,2))+"</pre>";
const detail=(name,x)=>"<details><summary>"+esc(name)+"</summary>"+pretty(x)+"</details>";
const tag=x=>'<span class="label">'+esc(x)+'</span>';
const options=items=>items.map(([k,v])=>'<option value="'+esc(k)+'">'+esc(v)+'</option>').join("");
const group=(key,list)=>$(key).innerHTML=options([["","全部"],...list]);
const all=Object.keys(names);let subset=rows,idx=0,selected="rawE06";
$("summary").textContent=stats.hidden_questions+" 个留出问题 · "+stats.candidates+" 份 V4 候选（含原稿） · "+stats.reviews+" 对 CPU 机器评审";
group("sector",Object.entries(stats.sectors).map(([x,n])=>[x,x+" · "+n]));
group("outcome",Object.entries(stats.tags).map(([x,n])=>[x,x+" · "+n]));
const ops=new Map(rows.flatMap(x=>Object.entries(x.candidate).map(([k,c])=>[k,c.name+" · "+k])));
group("op",Array.from(ops));
function filter(){
 const q=$("search").value.trim().toLowerCase(),a=$("sector").value,b=$("outcome").value,c=$("op").value;
 subset=rows.filter(x=>(!q||[x.id,x.original,...x.visible,...x.questions.map(y=>y.question)].join(" ").toLowerCase().includes(q))&&(!a||x.sector===a)&&(!b||x.tags.includes(b))&&(!c||Object.hasOwn(x.candidate,c)));
 idx=0;selected=c?"op/"+c:"rawE06";$("list").innerHTML=options(subset.map((x,i)=>[i,x.id+"　"+x.sector+"　"+x.original.slice(0,18)+"…"]));render();
}
function chart(){
 const n=subset.reduce((a,x)=>a+x.questions.length,0);
 return all.map(k=>{const r=subset.reduce((a,x)=>a+x.stats[k+"_strict"],0);return '<div class="chart"><span>'+names[k]+'</span><div class="track"><div class="ink" style="width:'+100*r/n+'%"></div></div><b>'+r+' / '+n+'</b></div>'}).join("");
}
function lines(text,spans,left,needle){
 const src=text.split("\n"),mark=new Set();
 for(const s of spans){let [a,b]=left?s.slice(1,3):s.slice(3,5);for(let p=a;p<b;p++)mark.add(p)}
 return src.map((line,i)=>{let s=esc(line);if(needle&&line.includes(needle))s=s.replace(esc(needle),()=>"<mark>"+esc(needle)+"</mark>");return '<div class="'+(mark.has(i)?left?"del":"add":"")+'"><small>'+(i+1)+'</small>'+s+'</div>'}).join("");
}
function vote(x,arm){
 const r=x.reviews[arm];if(!r)return '<p class="muted">此方案未另作盲评。下方可对照普通 GEO 和固定短答的独立意见。</p>';
 return '<p><b>'+esc(r.status)+'</b> · '+(r.roles.E.disagreement?"角色存在分歧":"角色结论一致")+'</p><div class="scroll"><table><thead><tr><th>角色</th><th>结论</th><th>判断依据</th><th>建议</th></tr></thead><tbody>'+["A","B","C","D","E"].map(k=>{let z=r.roles[k];return '<tr><td>'+k+'</td><td>'+esc(z.status)+'</td><td>'+esc(z.reason)+'</td><td>'+esc(z.advice)+'</td></tr>'}).join("")+'</tbody></table></div>'+detail("证据区间、置信标记和十八维检查",r);
}
function compare(x){
 const k=selected,u=x.candidate[k.startsWith("op/")?k.slice(3):k==="rawE06"?"E06":k==="V4"?x.strategy:""],changed=x.original!==x.options[k];
 const same=all.find(a=>x.options[a]===x.options[k]),verdict=x.audit[k];
 $("risk").innerHTML=(changed?tag("全文有变动"):tag("与原文相同"))+(u?tag(u.eligible?"可进入研究比较":"未获比较资格")+tag(u.risk):"")+(verdict?tag("整稿 "+verdict[2])+tag("关系 "+verdict[1]):"")+((k==="rawGEO"||k==="rawPlain")?tag(x.states[k==="rawGEO"?"A2":"A1"]):"");
 $("left").innerHTML=lines(x.original,x.diff[k],true);$("right").innerHTML=lines(x.options[k],x.diff[k],false);
 $("checks").innerHTML=detail("逐行差异区间（从零计，右端不含）",x.diff[k])+detail("核验与选择记录",u||verdict||"原文基线")+detail("实际编辑指令或程序操作",x.instructions[k]||u?.prompt||"程序保留原稿，无模型改写。");
 $("reviews").innerHTML=vote(x,k)+((k!=="rawGEO"&&k!=="rawE06")?'<details><summary>普通 GEO 机器意见</summary>'+vote(x,"rawGEO")+'</details><details><summary>固定短答机器意见</summary>'+vote(x,"rawE06")+'</details>':"");
 $("tested").textContent=names[k]?"下方展示五组同题实测。":same?"本候选与已测的「"+names[same]+"」逐字相同。":"此候选没有独立作答记录。下方仅显示五组实测。";
}
function locate(x,s){
 $("left").innerHTML=lines(x.original,x.diff[selected],true,s);const pos=$("left").querySelector("mark");if(pos)pos.scrollIntoView({block:"center"});
}
function render(){
 $("prev").disabled=idx===0;$("next").disabled=idx>=subset.length-1;$("total").textContent=subset.length+" / 36 篇";
 if(!subset.length){$("content").innerHTML='<div class="sheet">没有符合条件的文章。零例不代表风险为零。当前没有真人金标用于确认误阻。</div>';return}
 $("list").value=String(idx);const x=subset[idx];if(!x.options[selected])selected="rawE06";
 $("content").innerHTML='<div class="columns"><section class="sheet"><h2>'+esc(x.id+" · "+x.sector)+'</h2>'+x.tags.map(tag).join("")+'<p class="gap"><b>最终选择　'+esc(x.strategy)+'</b></p><p>'+esc(x.reason)+'</p>'+detail("候选排序和其他决策规则",x.rules)+'</section><section class="sheet"><h3>筛选范围内的严格引用</h3>'+chart()+'<small>每个留出问题计一次。组间可能使用相同文本和模型回执。仅展示个案，不能估算平台效果。</small></section></div>'+
 '<section class="sheet"><h2>可见问题与原文证据</h2>'+x.diagnosis.map((d,j)=>'<button class="fact" data-evidence="'+j+'"><b>'+esc(d.query)+'</b>　'+esc(d.intent)+' · '+esc(d.span?.join("–")||"未定位")+'<br>'+esc(d.evidence||"待补证")+'</button>').join("")+
 '<details><summary>原文事实与条件 · '+x.facts.length+' 个句段，点击原句定位</summary>'+x.facts.map((f,j)=>'<button class="fact" data-fact="'+j+'">'+esc(f.text)+'</button>'+detail("抽取字段 · 未经独立授权核实",f)).join("")+'</details></section>'+
 '<section class="sheet"><div class="toolbar"><h2>全文对读</h2><select id="variant" aria-label="候选方案">'+options(Object.keys(x.options).map(k=>[k,names[k]||x.candidate[k.slice(3)].name+" · "+k.slice(3)]))+'</select></div><p class="gap" id="risk"></p><div class="columns"><section><h3>原文　<small>粉色为原段</small></h3><div class="copy" id="left"></div></section><section><h3>所选方案　<small>绿色为改后段落</small></h3><div class="copy" id="right"></div></section></div><div id="checks"></div></section>'+
 '<section class="sheet"><h2>机器复核</h2><p class="muted">A 事实、C 自然度使用同一家族的两次独立请求。B 为双向语义推断，D 为确定性核验，E 按规则仲裁。转审保留争议。</p><div id="reviews"></div></section>'+
 '<section class="sheet"><h2>留出问题与模型引用</h2><p id="tested"></p>'+x.questions.map((r,j)=>'<div class="gap"><h3>'+esc((j+1)+"　"+r.question)+'</h3><button class="fact" data-ref="'+j+'">原文依据 · '+esc(r.reference)+'</button><div class="answers">'+all.map(a=>{const z=r.results[a];return '<div class="answer"><b>'+names[a]+'</b><p>'+tag(z.correct?"回答正确":"回答未通过")+tag(z.adopted?"严格引用":"未严格引用")+'</p><p>'+esc(z.answer||"未作答")+'</p><small>所引片段 · '+esc(z.source||"无编号")+' '+esc(z.role)+'</small><p>'+esc(z.quote||"无引文")+'</p>'+detail("证据原块及原始回答",{来源:z.source_text,响应:z.raw,命中目标:z.target,完整事实:z.fact,逐字可查:z.exact})+'</div>'}).join("")+'</div></div>').join("")+'</section>';
 $("variant").value=selected;$("variant").onchange=()=>{selected=$("variant").value;compare(x)};
 document.querySelectorAll("[data-evidence]").forEach(b=>b.onclick=()=>locate(x,x.diagnosis[b.dataset.evidence].evidence));
 document.querySelectorAll("[data-fact]").forEach(b=>b.onclick=()=>locate(x,x.facts[b.dataset.fact].text));
 document.querySelectorAll("[data-ref]").forEach(b=>b.onclick=()=>locate(x,x.questions[b.dataset.ref].reference));
 compare(x);
}
$("search").oninput=filter;["sector","outcome","op"].forEach(k=>$(k).onchange=filter);
$("list").onchange=()=>{idx=Number($("list").value);render()};$("prev").onclick=()=>{idx--;render()};$("next").onclick=()=>{idx++;render()};
$("reset").onclick=()=>{["sector","outcome","op","search"].forEach(k=>$(k).value="");filter()};filter();
</script></body></html>"""
