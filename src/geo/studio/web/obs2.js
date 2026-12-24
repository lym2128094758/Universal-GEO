export async function observePage(c){
 const {main,inspect,api,space,qs,bar,btn,primary,table,tag,h,act,hint,details,title,kv,$}=c;
 const d=await api("obs2"+qs());
 main.innerHTML=title("历史观测",btn("go","授权回答导入",11))+hint("仅展示研究元数据。历史回查、给定材料和合成样本分组统计。— 表示缺测。")+
 bar(primary("obAdd","导入八平台合成样本"),tag("本地 · 不访问网址"),btn("obExport","导出分组统计"))+
 '<label><input type="checkbox" id="obConfirm"> 我确认将 16 条合成记录写入当前研究项目</label><div id="obMsg"></div>'+
 d.datasets.map(name=>'<h2>'+h(name)+'</h2>'+table("日期|平台|产品|联网|条数|提及|引用|两项均已知|仅提及|仅引用|来源面板",d.stats.filter(x=>x.dataset===name).map(r=>[h(r.date),h(r.platform),h(r.product),h(r.online),r.n,r.mention,r.citation,r.paired_n,r.mention_only,r.citation_only,r.panel]))).join("")+
 details("按平台及日期查看域名与来源分布",d.stats)+details("逐条引用位置、来源序位和别名记录",d.items);
 inspect("来源边界",kv({快照:d.items.length,历史元数据:d.items.filter(x=>x.usage==="LOCAL_METADATA_ONLY").length,合成演练:d.items.filter(x=>x.usage==="SYNTHETIC").length})+hint("百题回查只保留已标注的提及与面板信息。单题试跑的来源顺序按原请求重建，禁止推断为平台随机收益。")+details("合成样本预览",d.fixture[0]));
 act.obAdd=async()=>{if(!$("#obConfirm").checked)throw Error("请先确认导入演练数据");const r=await api("obs2",{space,batch:d.fixture,confirmed:true});await observePage(c);$("#obMsg").innerHTML=tag("新增 "+r.added+" 条，跳过重复 "+r.duplicates+" 条")};
 act.obExport=()=>c.download("observations.json",d.stats)
}
