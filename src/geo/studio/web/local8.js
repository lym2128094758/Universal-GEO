export async function localPage(c){
 const {main,api,inspect,title,btn,primary,area,field,bar,act,space,value,hint,tag,details,table,h,$}=c;
 const names={embedding:"向量编码",similarity:"语义相似度",reranker:"候选重排",dedup:"文本去重",ner:"实体抽取",classification:"分类",nli:"句对推断",llm:"本地问答",ocr:"图片与 PDF 识别"};
 main.innerHTML=title("本机推理",btn("go","返回模型目录",12))+hint("正在探测本机硬件与可用权重…");
 const info=await api("models8");
 if(!main.querySelector("[data-act=go][data-k='12']"))return;
 const choices=Object.keys(names).map(k=>'<option value="'+k+'">'+names[k]+'</option>').join("");
 main.innerHTML=title("本机推理",bar(btn("go","返回模型目录",12),btn("localFree","释放模型与缓存")))+
  hint("仅运行本机模型。重排使用双编码器余弦分数，句对推断使用本地提示分类。能力探测不代表推理成功。")+
  '<label>任务<select id="localTask">'+choices+'</select></label><div id="localEntry"></div>'+
  bar(primary("localRun","在本机运行"),btn("localStop","取消任务"))+'<section id="localResult" aria-live="polite"></section><h2>后端与可用性</h2>'+
  table("任务|后端|探测",Object.entries(info.capabilities).map(([k,x])=>[h(names[k]||k),h(x.backend),tag(x.available?"可试运行":"不可用")]));
 inspect("硬件与配置",info.recommendations.map(x=>hint(x.tier+" · "+x.profile)).join("")+details("设备",info.hardware)+details("推理库",info.backends));
 const box=$("#localResult"),stop=main.querySelector("[data-act=localStop]"),task=$("#localTask");
 let request=null;
 const languages=info.backends.ocr_languages||[];
 function dataURL(file){
   return new Promise((resolve,reject)=>{
     const reader=new FileReader();
     reader.onload=()=>resolve(reader.result.split(",")[1]);
     reader.onerror=()=>reject(Error("文件读取失败"));
     reader.readAsDataURL(file);
   });
 }
stop.disabled=true;task.value="similarity";
 task.onchange=()=>{
   const q={similarity:"目标问题",reranker:"目标问题",nli:"待检验的假设",classification:"类别 · 用 | 分隔"};
   $("#localEntry").innerHTML=task.value==="ocr"
    ?'<label>选择 PNG 或 PDF<input type="file" accept="image/png,application/pdf,.pdf" id="localImage"></label>'+
      '<label>PDF 页码<input type="number" id="ocrPage" min="1" max="2147483647" value="1"></label>'+
      '<label>识别语言<select id="ocrLanguage">'+languages.map(lang=>'<option value="'+h(lang)+'"'+(lang==="zh-Hans-CN"?" selected":"")+'>'+h(lang)+'</option>').join("")+'</select></label>'+
      hint("每次识别指定的一页。PNG 不使用页码。识别后请对照原页核对数字、日期和限定词。")
    :
    (q[task.value]?field("localQuery",q[task.value]):"")+'<label>输入文本 · 每行一条</label>'+area("localInputs","",4);
   if(["reranker","nli"].includes(task.value)){
     $("#localEntry").insertAdjacentHTML("beforeend",'<label>执行后端<select id="localBackend"><option value="default">默认 · '+(task.value==="nli"?"本地提示分类":"向量余弦重排")+'</option><option value="dedicated">专用 ONNX · 缺少权重时停止</option></select></label>');
   }
   box.innerHTML="";
 };task.onchange();
 act.localRun=async()=>{
   const type=task.value;
   let texts,pdf,query=value("localQuery")||"";
   if(type==="ocr"){
     const file=$("#localImage").files[0];
     if(!file)throw Error("请先选择 PNG 或 PDF");
     query=value("ocrLanguage");
     if(!query)throw Error("本机未检测到可用识别语言");
     const isPDF=file.type==="application/pdf"||file.name.toLowerCase().endsWith(".pdf");
     if(isPDF){
       if(file.size>12_000_000)throw Error("请选择 12 MB 以内的 PDF");
       const page=Number(value("ocrPage"));
       if(!Number.isInteger(page)||page<1||page>=2**31)throw Error("请输入正整数页码");
       pdf={data:await dataURL(file),page};
     }else{
       if(file.size>3_000_000)throw Error("请选择 3 MB 以内的 PNG");
       texts=[await dataURL(file)];
     }
     if(!task.isConnected||task.value!==type||$("#localImage")?.files[0]!==file
       ||value("ocrLanguage")!==query||(pdf&&Number(value("ocrPage"))!==pdf.page))return;
   }else texts=value("localInputs").split("\n").filter(x=>x.trim());
   request=crypto.randomUUID();task.disabled=true;stop.disabled=false;
   const start=Date.now(),tick=()=>box.textContent="本机加载或推理中 · "+Math.floor((Date.now()-start)/1000)+" 秒";tick();const timer=setInterval(tick,1000);
   try{
     const r=await api("models8",{space,request,action:"infer",backend:value("localBackend")||"default",task:type,query,texts,pdf});
     box.innerHTML=r.status==="CANCELLED"?hint("任务已取消"):bar(tag(type==="ocr"?"待人工复核":r.status),tag(r.ms+" ms"))+
       (r.source?hint("来源 PDF · 第 "+r.source.page+" 页"):"")+c.pre(r.output)+
       details("执行信息",r.source?{...r.info,原件摘要:r.source.source_sha256,页面摘要:r.source.page_sha256}:r.info);
   }catch(e){box.innerHTML=hint("未完成 · "+e.message);throw e}
   finally{clearInterval(timer);request=null;stop.disabled=true;task.disabled=false}
 };
 act.localStop=async()=>{if(request)await api("models8",{action:"cancel",space,request})};
 act.localFree=async()=>{await api("models8",{space,action:"unload"});box.innerHTML=hint("本机推理缓存已清空")};
}
