// The server rebinds every decision to an active article, project and revision.
export function supervised(c, activePlan, ready, edit) {
  const {act,h,pre,btn,bar,hint,details,primary,area,select,api,doc,space,rev,$}=c;
  const labels={noop:"保留原稿",conclusion_lead:"结论前置",structured_summary:"摘要",direct_answer:"原题直答",faq:"多题问答",definition:"定义句",parameter_table:"参数对照",term_normalization:"统一术语",self_contained:"补齐主体",condition_exception:"适用限制",source_binding:"来源归属",step_list:"步骤列表",joint_restructure:"联合调整"};
  const why={FOCUS:"按问题分段，只在原句边界加入空行。请核对相邻句的限定关系。",MOVE:"将一条与问题重合的原句前移。请检查顺序、指代、时间与例外是否仍然成立。",noop:"原稿用作比较基准。",conclusion_lead:"把能回答问题的原句提前，便于先看结论。",structured_summary:"从正文抽取重点，便于快速核对。",direct_answer:"让原题与答案紧邻，减少指代不清。",faq:"把多个问题分别对应到原句，便于逐题查证。",definition:"明确术语和定义之间的关系。",parameter_table:"把同一对象的不同条件、数值和单位并排列出。",term_normalization:"统一全称和简称，避免混淆主体。",self_contained:"补出指代的对象，使段落可以单独阅读。",condition_exception:"把适用条件和例外放在对应结论附近。",source_binding:"让出处紧跟所依据的陈述。",step_list:"分开展示原有步骤，不改变先后顺序。",joint_restructure:"组合两处结构调整，需要逐项核对证据。"};
  const state=x=>({UNCHANGED:"未修改",REVIEW_REQUIRED:"需要复核",HARD_BLOCK:"存在阻断，须修改后重核"}[x]||x);
  let data=null,checked=null,base=0,rawModel="";
  const box=$("#bt5");
  const options=()=>({mode:["faithful","deep","authorized"][$("#b5Mode").selectedIndex],selection:["auto","single","multi","full"][$("#b5Select").selectedIndex]});
  const request=async(action,extra={})=>{
    ready();
    const task=activePlan().task,opts=options();
    const z=await api("flow/supervised",{space,name:doc.name,revision:rev,task,action,...opts,...extra});
    ready();
    if(activePlan()?.task!==task||JSON.stringify(options())!==JSON.stringify(opts))throw Error("计划或优化方式已改变，请重新操作");
    return z;
  };
  function reset(){
    data=checked=null;base=0;rawModel="";
    box.innerHTML='<h3>分步优化与复核</h3>'+hint("先生成计划，再选择优化方式。程序只生成草稿，不自动发布。")+
      bar(select("b5Mode",["原文保真","深度语义","授权资料增强"]),select("b5Select",["自动推荐","单策略","多策略","完整证据"]),primary("b5Run","生成改稿和证据"))+
      '<section id=b5Result></section>';
    for(const el of [$("#b5Mode"),$("#b5Select")])el.onchange=()=>{$("#b5Result").replaceChildren();checked=data=null};
  }
  function show(r){
    checked=r;
    $("#b5Body").value=r.text;
    $("#b5State").textContent=state(r.state)+(r.items.length?" · "+r.items.length+" 处差异":"");
    $("#b5Proof").innerHTML=hint(why[r.mechanism]||"请逐项核对改动与原文的对应关系，尤其是主体、数值和适用条件。")+
      (r.proof?.clause_alerts||[]).map(a=>'<div role="alert"><strong>'+h(a.message)+'，请对照原句修正。</strong><p>原文　'+h(a.before||"未找到对应限定")+'</p><p>改稿　'+h(a.after||"限定可能被删去")+'</p></div>').join("")+
      (r.evidence||[]).map(e=>hint("原文依据 · "+e.text)).join("")+details("核验结果和依据",r.proof||{原因:r.reasons,位置:r.spans,证据:r.evidence})+
      r.items.map((x,i)=>'<div class="bar"><label>第 '+(i+1)+' 处 '+select("b5Choice"+i,["暂不采纳","接受","拒绝"])+'</label><del>'+h(x.source_text||"（新增）")+'</del><mark>'+h(x.candidate_text||"（删除）")+'</mark></div>').join("")+
      (r.items.length?btn("b5Apply","按选择重组并复核"):"");
  }
  act.b5Run=async()=>{
    const z=await request("optimize");data=z;checked=null;
    if(z.stopped){$("#b5Result").innerHTML=hint(z.stopped);return}
    $("#b5Result").innerHTML=pre(z.human_plan)+hint(z.missing.join(" "))+details("文章结构和保留要求",z.article)+
      z.evidence.map(x=>details(x.question+" · "+(x.quotes.length?"查看原文证据":"证据待补"),x)).join("")+
      bar(...z.candidates.map((x,i)=>btn("b5Pick",(labels[x.mechanism]||x.mechanism)+(i?(x.matches_plan?" · 推荐策略":" · 其他备选"):"")+" · "+state(x.state),i)))+
      details("查看完整原稿",z.original)+bar(btn("r1Options","按原句生成保真方案"))+'<section id=r1List aria-live=polite></section>'+bar(btn("b5Local","调用本机模型生成全文"))+'<section id=b5Model></section>'+
      (z.web_slots.length?'<h4>网页版模型 · 只交接下方授权原句</h4><select id=b5Slot>'+z.web_slots.map(x=>'<option value="'+h(x.slot)+'">'+h(x.text)+'</option>').join("")+'</select>'+bar(btn("b5Copy","复制专业指令"))+area("b5Prompt","",4)+'<label>粘贴单句改稿或 JSON</label>'+area("b5Raw","",3)+btn("b5Paste","把回贴放回原文并核验"):hint("未授权外发或没有可交接原句。"))+
      '<label>候选全文，可手动修改</label>'+area("b5Body","",9)+bar(primary("b5Check","重新核验全文"),btn("b5Undo","放弃修改"),btn("b5Submit","转入正式待审编辑器"))+
      '<p id=b5State role=status></p><div id=b5Proof></div><details id=b5Archive><summary>审核员隔离草稿</summary><label>项目审核码<input id=b5Code type=password autocomplete=off></label>'+bar(btn("b5Save","保存隔离版本"),btn("b5History","恢复隔离版本"))+'<div id=b5Past></div></details>';
    $("#b5Body").oninput=()=>{checked=null;$("#b5Proof").replaceChildren();$("#b5State").textContent="正文已改变，请重新核验。"};
    if($("#b5Slot"))$("#b5Slot").onchange=()=>{$("#b5Raw").value=$("#b5Prompt").value=""};
    show(z.candidates.find(x=>x.reviewable)||z.candidates[1]||z.candidates[0]);
  };
  act.r1Options=async()=>{
    const docState=data,z=await request("evidence_options");
    if(docState!==data)throw Error("文章已更新，请重新生成");
    const names={MOVE:"原句前移",FOCUS:"问题分段"},rows=Object.values(z.options);
    $("#r1List").innerHTML=hint(z.suggestion==="ORIGINAL"?(rows.length?"建议保留原文，现有方案未通过核验。":"没有找到可以独立调整的完整句子。请检查问题是否点明主体，或保留原稿。"):"建议复核："+names[z.suggestion]+"。原句来自正文，关键词重合不能证明答案正确。")+
      bar(...rows.map((r,i)=>btn("r1Choose",names[r.mechanism]+" · "+state(r.state),i)));
    act.r1Choose=i=>{if(docState!==data)throw Error("方案已过期");show(rows[Number(i)])};
  };
  act.b5Pick=i=>show(data.candidates[Number(i)]);
  act.b5Undo=()=>show(data.candidates[0]);
  const current=()=>$("#b5Body").value;
  const fresh=()=>{if(!checked||checked.text!==current())throw Error("请先重新核验修改后的正文")};
  const update=async(action,extra={})=>{const raw=current(),r=await request(action,{raw,...extra});if(current()!==raw)throw Error("文章已变化，请重核");show(r);return r};
  act.b5Check=()=>update("recheck");
  act.b5Apply=async()=>{fresh();const items=checked.items.map((x,i)=>({id:x.id,decision:["hold","accept","reject"][$("#b5Choice"+i).selectedIndex]}));await update("decide_items",{items})};
  act.b5Submit=async()=>{const r=await update("recheck");if(r.state!=="REVIEW_REQUIRED")throw Error("请选择有修改且未阻断的候选");edit(r.text)};
  act.b5Local=async()=>{const before=current(),z=await request("local_generation",{confirm:true});if(z.status!=="complete"){$("#b5Model").innerHTML=hint(z.reason);return}rawModel=z.text;$("#b5Model").innerHTML=details("本机模型原始改稿","");$("#b5Model pre").textContent=rawModel;if(before===current())show(z)};
  act.b5Copy=async()=>{const slot=$("#b5Slot").value,z=await request("web_instruction",{slot});if(slot!==$("#b5Slot").value)throw Error("原句选择已变化");$("#b5Prompt").value=z.instruction;await navigator.clipboard.writeText(z.instruction)};
  act.b5Paste=async()=>{const slot=$("#b5Slot").value,raw=$("#b5Raw").value,z=await request("paste_web",{slot,raw});if(slot!==$("#b5Slot").value||raw!==$("#b5Raw").value)throw Error("回贴已变化");$("#b5Model").innerHTML=details("网页回贴原文",raw);show(z)};
  const code=()=>{const k=$("#b5Code").value;$("#b5Code").value="";return k};
  act.b5Save=async()=>{const z=await update("save_review",{code:code(),base});base=z.base;$("#b5State").textContent="已保存隔离草稿 v"+base+"，未批准，未发布。"};
  act.b5History=async()=>{const z=await request("past_reviews",{code:code()});base=z.base;$("#b5Past").innerHTML=bar(...z.versions.map((x,i)=>btn("b5Read","读取 v"+x.revision,i)))||hint("没有隔离草稿");act.b5Read=async i=>{$("#b5Body").value=z.versions[i].text;await act.b5Check()}};
  reset();return reset;
}
