// Keep original data-k values when sorting. Hidden controls remain in the DOM.
export function tools9({download,go,sections}) {
  const root=document.documentElement;
  root.classList.toggle("dark",localStorage.getItem("geoTheme")==="dark");
  const grip=document.createElement("div");
  grip.id="grip9";grip.tabIndex=0;grip.role="separator";
  grip.setAttribute("aria-orientation","vertical");
  grip.setAttribute("aria-label","调整详情栏宽度");
  document.body.append(grip);
  let width=Number(localStorage.getItem("geoPanelWidth"))||300;
  function resize(v){
    width=Math.round(Math.max(245,Math.min(innerWidth*.39,v)));
    root.style.setProperty("--aside9",width+"px");
    grip.setAttribute("aria-valuenow",width);
    localStorage.setItem("geoPanelWidth",width);
  }
  resize(width);
  grip.onpointerdown=e=>{grip.setPointerCapture(e.pointerId);e.preventDefault()};
  grip.onpointermove=e=>{if(grip.hasPointerCapture(e.pointerId))resize(innerWidth-e.clientX)};
  grip.onkeydown=e=>{if(e.key==="ArrowLeft"||e.key==="ArrowRight"){e.preventDefault();resize(width+(e.key==="ArrowLeft"?20:-20))}};
  grip.ondblclick=()=>resize(300);
  window.addEventListener("resize",()=>resize(width));
  const palette=document.createElement("section");palette.popover="auto";palette.className="pages9";document.body.append(palette);
  palette.innerHTML='<label>跳转页面<input aria-label="输入页面名称" type="search" placeholder="搜索工作台页面"></label><div></div>';
  const input=palette.querySelector("input"),list=palette.querySelector("div");
  const open=()=>{input.value="";input.oninput();palette.showPopover();input.focus()};
  input.oninput=()=>{
    list.replaceChildren();
    sections.forEach((s,i)=>{if(s.includes(input.value.trim())){
      const b=document.createElement("button");b.textContent=s;b.onclick=()=>{palette.hidePopover();go(i)};list.append(b);
    }});
  };
  input.onkeydown=e=>{if(e.key==="Enter")list.firstElementChild?.click()};
  document.addEventListener("keydown",e=>{
    if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"&&!document.querySelector("dialog[open]")){e.preventDefault();open()}
  });
  document.addEventListener("click",e=>{if(e.target.closest(".navFind9"))open()});
  const collate=new Intl.Collator("zh-CN",{numeric:true});
  function wire(table){
    if(table.dataset.tools||table.closest("dialog")||table.querySelector("input,select,textarea"))return;
    const all=[...table.tBodies[0]?.rows||[]];if(all.length<10)return;
    table.dataset.tools="true";
    const head=[...table.tHead.rows[0].cells].map(t=>t.textContent);
    const values=new Map(all.map(r=>[r,[...r.cells].map(x=>x.innerText||x.textContent)]));
    const wrap=table.parentElement;
    const bar=document.createElement("div");bar.className="bar table9";
    bar.innerHTML='<input type="search" aria-label="筛选表格" placeholder="筛选当前表"><button>上一页</button><span aria-live="polite"></span><button>下一页</button><button title="保存当前筛选结果的可见字段">导出筛选结果</button>';
    wrap.before(bar);
    const [filter,back,label,next,save]=bar.children;
    let subset=all.slice(),page=0,sort=-1,direction=1;
    const size=20;
    function render(){
      const max=Math.max(1,Math.ceil(subset.length/size));
      page=Math.min(max-1,Math.max(0,page));
      const visible=new Set(subset.slice(page*size,page*size+size));
      for(const row of all)row.hidden=!visible.has(row);
      label.textContent=(page+1)+" / "+max+" · "+subset.length+" 行";
      back.disabled=page===0;next.disabled=page>=max-1;save.disabled=!subset.length;
      wrap.scrollTop=0;
    }
    function update(){
      const needle=filter.value.trim().toLowerCase();
      subset=all.filter(r=>values.get(r).some(v=>v.toLowerCase().includes(needle)));
      if(sort!==-1){
        subset.sort((a,b)=>direction*collate.compare(values.get(a)[sort],values.get(b)[sort]));
        for(const row of subset)table.tBodies[0].append(row);
      }
      page=0;render();
    }
    [...table.tHead.rows[0].cells].forEach((th,i)=>{
      const b=document.createElement("button");b.textContent=head[i];b.title="按此列排序";
      b.onclick=()=>{
        direction=i===sort?-direction:1;sort=i;
        for(const cell of table.tHead.rows[0].cells)cell.removeAttribute("aria-sort");
        th.setAttribute("aria-sort",direction===1?"ascending":"descending");update();
      };
      th.replaceChildren(b);
    });
    filter.oninput=update;back.onclick=()=>{page--;render()};next.onclick=()=>{page++;render()};
    save.onclick=()=>download("筛选结果.json",{columns:head,rows:subset.map(r=>values.get(r))});
    render();
  }
  const observer=new MutationObserver(changes=>{
    for(const c of changes)for(const node of c.addedNodes){
      if(node.nodeType!==1||node.tagName==="TR")continue;
      if(node.matches("table"))wire(node);
      else for(const t of node.querySelectorAll(".scroll>table"))wire(t);
    }
  });
  observer.observe(document.body,{subtree:true,childList:true});
}
