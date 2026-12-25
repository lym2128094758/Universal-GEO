export async function restorePage(c){
 const {main,inspect,api,bar,btn,primary,table,tag,h,act,hint,details,title,kv,$}=c;
 const d=await api("dr2");
 const staging=d.import_staging;
 const stagingView=staging?.status==="OK"
   ? kv({"暂存文件":staging.files,"暂存字节":staging.bytes,"超过 24 小时":staging.review_files,"无法核对":staging.skipped})+
     hint("超过 24 小时的文件建议核对。暂存文件与原件和备份分开保存。")
   : hint("暂存目录状态暂不可读");
 main.innerHTML=title("备份与恢复",tag("独立临时库"))+hint("备份包含本机所有项目、对象、实验与配置。请勿外发。恢复演练创建新库，核对后只移除本次验证库，保留已还原文件。")+
 bar(primary("drBackup","创建完整快照"),btn("go","刷新",23),tag("可用 "+d.free_mib+" MiB"))+
 '<label><input id="drCheck" type="checkbox"> 确认仅在本机备份或演练</label><section id="drStatus"></section><h2>可用快照</h2>'+
 table("创建时间|迁移|表|记录|对象|实验文件|操作",d.copies.map((r,i)=>[h(r.created),h(r.version),r.tables,r.rows,r.objects,r.runs,r.error?h(r.error):btn("drRestore","隔离恢复",i)]))+
 '<section id="stagingStatus"><h2>导入暂存检查</h2>'+stagingView+"</section>";
 inspect("一致性检查",hint("数据库使用一致性快照，重建到同版本迁移后逐表比对，并核对序列、对象、配置与实验文件。后台任务正在执行时请稍后重试。"));
 async function run(action,id){
 if(!$("#drCheck").checked)throw Error("请先确认本机操作");
 const status=$("#drStatus");
 const controls=Array.from(main.querySelectorAll("[data-act=drBackup],[data-act=drRestore],#drCheck"));
 controls.forEach(e=>e.disabled=true);
 status.innerHTML=hint("隔离核对中，请等待…");
 try{
 const r=await api("dr2",{action,id,confirm:true});if(!status.isConnected)return;await restorePage(c);
 $("#drStatus").innerHTML="<h2>"+(r.verified==="MATCH"?"恢复核对一致":"已完成备份")+"</h2>"+kv({数据表:r.tables,记录:r.rows,文章版本:r.article_versions,任务:r.jobs,实验:r.experiments,对象:r.objects,配置文件:r.configs})+details("完整结果",r);
 inspect("本次运行",hint(r.verified?"已移除临时验证库。原数据库未被替换。":"请选择刚创建的快照进行独立恢复。")+btn("drExport","保存核对记录"));
 act.drExport=()=>c.download("recovery.json",r)
 }catch(e){status.innerHTML=hint("操作未完成");throw e}
 finally{controls.forEach(e=>e.disabled=false)}
 }
 act.drBackup=()=>run("backup");act.drRestore=i=>run("restore",d.copies[i].id)
}
