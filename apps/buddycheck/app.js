(() => {
  const KEY = "buddycheck.v1";
  const $ = (id) => document.getElementById(id);
  const today = () => new Date().toLocaleDateString("en-CA");
  const dateLabel = (value) => new Date(value + "T12:00:00").toLocaleDateString("zh-CN",{year:"numeric",month:"long",day:"numeric"});
  const uid = () => crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random().toString(16).slice(2);
  const load = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {accounts:[],logs:[],settings:{reminderEnabled:false,reminderTime:"09:00"}}; } catch { return {accounts:[],logs:[],settings:{reminderEnabled:false,reminderTime:"09:00"}}; } };
  let state = load();
  const save = () => localStorage.setItem(KEY, JSON.stringify(state));
  const escapeHtml = (s) => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const latest = (id, date=today()) => state.logs.find(x => x.accountId===id && x.date===date);
  const statusText = (s) => ({success:"已签到",pending:"待签到",failed:"未完成",disabled:"已停用"}[s] || "待签到");
  const statusPill = (s) => { const safe = ["success","pending","failed","disabled"].includes(s) ? s : "pending"; return '<span class="pill '+safe+'">'+statusText(safe)+'</span>'; };
  function toast(msg){const el=$("toast");el.textContent=msg;el.classList.add("show");setTimeout(()=>el.classList.remove("show"),2300);}
  function render(){
    const enabled=state.accounts.filter(a=>a.enabled);
    const done=enabled.filter(a=>latest(a.id)?.status==="success").length;
    const points=state.logs.reduce((n,l)=>n+(Number(l.points)||0),0);
    $("statAccounts").textContent=state.accounts.length;
    $("statDone").textContent=done;
    $("statDoneSub").textContent=enabled.length?Math.round(done/enabled.length*100)+"% 启用账号已完成":"暂无启用账号";
    $("statPending").textContent=Math.max(0,enabled.length-done);
    $("statPoints").textContent=points.toLocaleString("zh-CN");
    $("todayLabel").textContent=dateLabel(today());
    $("todayAccounts").innerHTML=enabled.length?enabled.map(card).join(""):'<div class="empty">还没有账号，先添加一个 WorkBuddy 国内版账号。</div>';
    const q=($("accountSearch")?.value||"").toLowerCase();
    const f=$("accountFilter")?.value||"all";
    const filtered=state.accounts.filter(a=>(a.name+" "+(a.note||"")).toLowerCase().includes(q)&&(f==="all"||(f==="enabled"?a.enabled:!a.enabled)));
    $("allAccounts").innerHTML=filtered.length?filtered.map(card).join(""):'<div class="empty">没有匹配的账号。</div>';
    $("recentLogs").innerHTML=table(state.logs.slice().sort(sortLogs).slice(0,7));
    $("allLogs").innerHTML=table(state.logs.slice().sort(sortLogs));
    $("reminderEnabled").checked=!!state.settings.reminderEnabled;
    $("reminderTime").value=state.settings.reminderTime||"09:00";
  }
  function card(a){
    const log=latest(a.id); const s=a.enabled?(log?.status||"pending"):"disabled";
    return '<article class="account-card"><div class="account-top"><div class="avatar">'+escapeHtml(a.name.trim().slice(0,1).toUpperCase()||"W")+'</div><div style="min-width:0"><div class="account-name">'+escapeHtml(a.name)+'</div><div class="account-note">'+escapeHtml(a.note||"WorkBuddy 国内版")+'</div></div>'+statusPill(s)+'</div><div class="card-meta"><span>今日：'+(log?escapeHtml(log.updatedAt||"已记录"):"尚无记录")+'</span><span>'+(Number(log?.points)||0)+' 积分</span></div><div class="card-actions"><button class="mini-btn" data-log="'+a.id+'">登记签到</button><button class="mini-btn" data-edit="'+a.id+'">编辑</button><button class="mini-btn danger" data-toggle="'+a.id+'">'+(a.enabled?"停用":"启用")+'</button></div></article>';
  }
  function sortLogs(a,b){return (b.date||"").localeCompare(a.date||"")||(b.updatedAt||"").localeCompare(a.updatedAt||"");}
  function table(logs){
    if(!logs.length)return '<div class="empty" style="padding:25px;color:#8b95a6;font-size:12px">暂无签到记录</div>';
    return '<table><thead><tr><th>日期</th><th>账号</th><th>状态</th><th>积分</th><th>备注</th></tr></thead><tbody>'+logs.map(l=>{const a=state.accounts.find(x=>x.id===l.accountId);return '<tr><td>'+escapeHtml(l.date)+'</td><td>'+escapeHtml(a?.name||"已删除账号")+'</td><td>'+statusPill(l.status)+'</td><td>'+Number(l.points||0)+'</td><td>'+escapeHtml(l.note||"—")+'</td></tr>';}).join("")+'</tbody></table>';
  }
  function openAccount(a){
    $("accountForm").reset();$("editId").value=a?.id||"";$("accountName").value=a?.name||"";$("accountNote").value=a?.note||"";$("accountEnabled").checked=a?.enabled??true;$("dialogTitle").textContent=a?"编辑账号":"添加账号";$("accountDialog").showModal();
  }
  function openLog(id){
    $("logForm").reset();$("logAccountId").value=id;$("logDate").value=today();$("logStatus").value=latest(id)?.status||"success";$("logPoints").value=latest(id)?.points??"";$("logNote").value=latest(id)?.note||"";$("logDialog").showModal();
  }
  function exportData(){
    const blob=new Blob([JSON.stringify({schema:"buddycheck.v1",exportedAt:new Date().toISOString(),...state},null,2)],{type:"application/json"});
    const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download="buddycheck-backup-"+today()+".json";a.click();URL.revokeObjectURL(a.href);toast("备份已导出");
  }
  $("accountForm").addEventListener("submit",e=>{e.preventDefault();const id=$("editId").value;const item={id:id||uid(),name:$("accountName").value.trim(),note:$("accountNote").value.trim(),enabled:$("accountEnabled").checked};if(!item.name)return;if(id)state.accounts=state.accounts.map(a=>a.id===id?item:a);else state.accounts.push(item);save();$("accountDialog").close();render();toast(id?"账号已更新":"账号已添加");});
  $("logForm").addEventListener("submit",e=>{e.preventDefault();const id=$("logAccountId").value,date=$("logDate").value;state.logs=state.logs.filter(l=>!(l.accountId===id&&l.date===date));state.logs.push({id:uid(),accountId:id,date,status:$("logStatus").value,points:Number($("logPoints").value)||0,note:$("logNote").value.trim(),updatedAt:new Date().toLocaleTimeString("zh-CN",{hour:"2-digit",minute:"2-digit"})});save();$("logDialog").close();render();toast("签到记录已保存");});
  document.addEventListener("click",e=>{
    const t=e.target.closest("[data-log],[data-edit],[data-toggle],[data-nav]");
    if(!t)return;
    if(t.dataset.log)openLog(t.dataset.log);
    if(t.dataset.edit)openAccount(state.accounts.find(a=>a.id===t.dataset.edit));
    if(t.dataset.toggle){const a=state.accounts.find(x=>x.id===t.dataset.toggle);if(a){a.enabled=!a.enabled;save();render();}}
    if(t.dataset.nav)navigate(t.dataset.nav);
  });
  function navigate(id){document.querySelectorAll(".view").forEach(v=>v.classList.toggle("hidden",v.id!==id));document.querySelectorAll(".nav-item").forEach(n=>n.classList.toggle("active",n.getAttribute("href")==="#"+id));history.replaceState(null,"","#"+id);}
  document.querySelectorAll(".nav-item").forEach(n=>n.addEventListener("click",e=>{e.preventDefault();navigate(n.getAttribute("href").slice(1));}));
  $("addAccount").onclick=()=>openAccount();$("addAccountTop").onclick=()=>openAccount();$("exportBtn").onclick=exportData;$("exportBtn2").onclick=exportData;
  $("accountSearch").addEventListener("input",render);$("accountFilter").addEventListener("change",render);
  $("clearHistory").onclick=()=>{if(confirm("确定清空所有签到记录？账号资料不会删除。")){state.logs=[];save();render();}};
  $("saveSettings").onclick=async()=>{state.settings={reminderEnabled:$("reminderEnabled").checked,reminderTime:$("reminderTime").value||"09:00"};save();render();if(state.settings.reminderEnabled&&"Notification"in window&&Notification.permission==="default"){const p=await Notification.requestPermission();if(p!=="granted"){toast("设置已保存，但浏览器通知权限未开启");return;}}if(state.settings.reminderEnabled&&(!("Notification"in window)||Notification.permission!=="granted")){toast("设置已保存；当前浏览器无法发送通知");return;}toast("提醒设置已保存");};
  $("notifyTest").onclick=async()=>{if(!("Notification"in window)){toast("当前浏览器不支持通知");return;}const p=await Notification.requestPermission();if(p==="granted")new Notification("BuddyCheck 提醒",{body:"这是签到提醒测试。"});else toast("请在浏览器设置中允许通知");};
  $("importBtn").onclick=()=>$("importFile").click();
  $("importFile").onchange=async e=>{const f=e.target.files[0];if(!f)return;try{const d=JSON.parse(await f.text());if(d.schema!=="buddycheck.v1"||!Array.isArray(d.accounts)||!Array.isArray(d.logs))throw Error("格式不正确"); if(d.accounts.some(x=>!x||typeof x.id!=="string"||typeof x.name!=="string"||typeof x.enabled!=="boolean")||d.logs.some(x=>!x||typeof x.accountId!=="string"||!/^\\d{4}-\\d{2}-\\d{2}$/.test(x.date)||!["success","pending","failed"].includes(x.status)||!Number.isFinite(Number(x.points||0))||Number(x.points||0)<0))throw Error("备份中包含无效账号或记录");if(!confirm("导入将覆盖当前浏览器中的账号和记录，是否继续？"))return;state={accounts:d.accounts,logs:d.logs,settings:d.settings||{reminderEnabled:false,reminderTime:"09:00"}};save();render();toast("备份已导入");}catch(err){alert("导入失败："+err.message);}finally{e.target.value="";}};
  function reminderLoop(){
    if(!state.settings.reminderEnabled||!("Notification"in window)||Notification.permission!=="granted")return;
    const now=new Date(),[h,m]=(state.settings.reminderTime||"09:00").split(":").map(Number);
    const stamp=today();if(now.getHours()===h&&now.getMinutes()===m&&localStorage.getItem("buddycheck.lastReminder")!==stamp){localStorage.setItem("buddycheck.lastReminder",stamp);new Notification("BuddyCheck 每日签到提醒",{body:"记得检查 WorkBuddy 各账号的今日签到状态。"});}
  }
  
  setInterval(reminderLoop,30000);
  if(location.hash)navigate(location.hash.slice(1));render();
})();