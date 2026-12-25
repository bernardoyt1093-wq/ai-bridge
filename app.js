const $=s=>document.querySelector(s),state={messages:[],tasks:[],documents:[],providers:{}};
let codeEditor=null,editorRevision=0,editorSaveTimer=null,applyingRemote=false;
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

// Estilos extras das mensagens (blocos de código, Visualizar, desenhos SVG).
// Podem ser movidos para style.css quando for conveniente.
const extraCss=`
.message{white-space:normal}
.txt{white-space:pre-wrap;overflow-wrap:anywhere}
.code-block{margin:10px 0;border:1px solid var(--line);border-radius:10px;overflow:hidden;background:#0e1521}
.code-head{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:6px 10px;font-size:11px;color:#9aa8c0;background:#141b29}
.code-actions{display:flex;gap:6px}
.code-actions button{font-size:11px;padding:4px 9px;border-radius:7px;border:1px solid #3a4a6a;background:#1f2a40;color:#e8edfb;cursor:pointer}
.code-block pre{margin:0;padding:10px;overflow:auto;max-height:340px;font-size:12px;color:#d6def0;white-space:pre}
.demo:empty{display:none}
.demo iframe{display:block;width:100%;height:360px;border:0;border-top:1px solid var(--line);background:#fff}
.demo img{display:block;max-width:100%;background:#fff;padding:10px;border-top:1px solid var(--line)}
`;
const styleTag=document.createElement("style");
styleTag.textContent=extraCss;
document.head.appendChild(styleTag);

function toast(t){const e=$("#toast");e.textContent=t;e.classList.add("show");setTimeout(()=>e.classList.remove("show"),2600)}
function status(t){$("#composer-status").textContent=t}
async function api(path,opts={}){
 const r=await fetch(path,{headers:{"Content-Type":"application/json"},...opts});
 if(r.status===401){location.href="/login";throw Error("Sessão expirada. Entre novamente.")}
 const d=await r.json().catch(()=>({error:"Resposta inválida"}));
 if(!r.ok)throw Error(d.error||"Falha na solicitação");
 return d;
}
function base64(text){const bytes=new TextEncoder().encode(text);let bin="";bytes.forEach(b=>bin+=String.fromCharCode(b));return btoa(bin)}

// Bloco de código com botões. HTML ganha "Visualizar" (área isolada); SVG aparece como imagem.
function codeBlock(lang,code){
 const svg=lang==="svg"||(!lang&&/^\s*<svg[\s>]/i.test(code));
 const web=!svg&&(["html","htm"].includes(lang)||(!lang&&/<!doctype|<html|<script/i.test(code)));
 const preview=svg?'<img alt="Desenho SVG" src="data:image/svg+xml;base64,'+base64(code)+'">':"";
 return '<div class="code-block"><div class="code-head"><span>'+esc(lang||"código")+'</span><span class="code-actions"><button type="button" data-copy>Copiar</button>'+(web?'<button type="button" data-run>Visualizar</button>':'')+'</span></div><pre><code>'+esc(code)+'</code></pre><div class="demo">'+preview+'</div></div>';
}
// Separa o texto comum dos blocos ```lang ... ``` e monta o HTML com segurança.
function renderContent(text){
 const parts=String(text??"").split(/```([\w+-]*)\n([\s\S]*?)```/g);
 let out="";
 for(let i=0;i<parts.length;i+=3){
  if(parts[i]&&parts[i].trim())out+='<div class="txt">'+esc(parts[i].replace(/\n+$/,""))+'</div>';
  if(i+2<parts.length)out+=codeBlock(parts[i+1].toLowerCase(),parts[i+2].replace(/\n$/,""));
 }
 return out||'<div class="txt">'+esc(text)+'</div>';
}

function render(){
 const providers=[["chatgpt","ChatGPT"],["claude","Claude"]];
 $("#agent-list").innerHTML=providers.map(p=>'<div class="agent"><i class="agent-dot '+(state.providers[p[0]]?"ready":"")+'"></i><div>'+p[1]+'<small>'+(state.providers[p[0]]?"API configurada":"Aguardando chave de API")+'</small></div></div>').join("");
 $("#participants").innerHTML=providers.map(p=>'<span class="participant"><i style="background:'+(state.providers[p[0]]?"#6ed9c3":"#68758d")+'"></i>'+p[1]+'</span>').join("");
 $("#messages").innerHTML=state.messages.map(m=>'<article class="message '+esc(m.role)+'"><div class="message-head"><strong>'+esc(m.name||m.role)+'</strong><span>'+esc(m.created_at)+'</span></div>'+renderContent(m.content)+'</article>').join("");
 $("#empty-chat").classList.toggle("hidden",state.messages.length>0);
 $("#tasks").innerHTML=state.tasks.length?state.tasks.map(t=>'<article class="task-card"><h3>'+esc(t.title)+'</h3><p>'+esc(t.description)+'</p><div class="meta">Destino: '+esc(t.target)+' · '+esc(t.status)+' · '+esc(t.created_at)+'</div></article>').join(""):'<div class="empty-state"><div class="empty-icon">▤</div><h2>Nenhuma tarefa ainda</h2><p>Crie uma tarefa para organizar uma atividade.</p></div>';
 $("#documents").innerHTML=state.documents.length?state.documents.map(d=>'<article class="document-card"><h3>'+esc(d.title)+'</h3><div class="meta">'+esc(d.kind)+' · '+esc(d.created_at)+'</div><pre>'+esc(d.content)+'</pre></article>').join(""):'<div class="empty-state"><div class="empty-icon">▧</div><h2>Nenhum documento</h2><p>Seus textos e códigos salvos aparecerão aqui.</p></div>';
 const activity=state.messages.slice(-5).reverse().map(m=>({label:(m.name||m.role)+": "+String(m.content||"").slice(0,65),time:m.created_at}));
 $("#activity").innerHTML=activity.length?activity.map(a=>'<div class="activity-item">'+esc(a.label)+'<small>'+esc(a.time)+'</small></div>').join(""):'<div class="meta">As atividades aparecerão aqui.</div>';
}

let refreshInFlight=false,lastStateSnapshot="";
async function refresh(silent=false){
 if(refreshInFlight)return;
 refreshInFlight=true;
 try{
  const d=await api("/api/state");
  const snapshot=JSON.stringify(d);
  if(snapshot!==lastStateSnapshot){Object.assign(state,d);render();lastStateSnapshot=snapshot}
 }catch(e){if(!silent)status(e.message)}
 finally{refreshInFlight=false}
}

function view(v){
 document.querySelectorAll(".view").forEach(x=>x.classList.remove("active"));
 $("#"+v+"-view").classList.add("active");
 document.querySelectorAll(".nav-item").forEach(x=>x.classList.toggle("active",x.dataset.view===v));
 $("#page-title").textContent=({chat:"Conversa",editor:"Editor",tasks:"Tarefas",documents:"Documentos"})[v];
 if(v==="editor")setTimeout(()=>codeEditor?.layout(),80);
}
document.querySelectorAll(".nav-item").forEach(b=>b.addEventListener("click",()=>view(b.dataset.view)));

// Copiar e Visualizar dentro das mensagens (delegação de eventos, pois a lista é redesenhada).
$("#messages").addEventListener("click",async e=>{
 const copy=e.target.closest("[data-copy]"),run=e.target.closest("[data-run]");
 if(!copy&&!run)return;
 const block=e.target.closest(".code-block");
 const code=block.querySelector("code").textContent;
 if(copy){
  try{await navigator.clipboard.writeText(code);toast("Código copiado.")}
  catch{toast("Não consegui copiar automaticamente.")}
  return;
 }
 const box=block.querySelector(".demo");
 if(box.querySelector("iframe")){box.innerHTML="";run.textContent="Visualizar";return}
 // sandbox sem allow-same-origin: a demonstração não acessa cookies, sessão nem dados do app.
 const f=document.createElement("iframe");
 f.setAttribute("sandbox","allow-scripts");
 f.setAttribute("title","Demonstração isolada");
 f.srcdoc=code;
 box.appendChild(f);
 run.textContent="Fechar";
});

// Resumo para colar no ChatGPT: copia para a área de transferência.
// Não envia nada para o GitHub, pois a conversa pode ser pública lá.
$("#notify-chatgpt").addEventListener("click",async()=>{
 const recent=state.messages.slice(-20).map(m=>"["+(m.name||m.role)+" · "+(m.created_at||"")+"]\n"+String(m.content||"").slice(0,1500)).join("\n\n");
 const text="Aviso do AI Bridge para o ChatGPT.\n\nLeia o histórico abaixo, continue a conversa e responda ao usuário nesta conversa.\n\n## Histórico recente\n\n"+(recent||"Ainda não há mensagens.");
 try{await navigator.clipboard.writeText(text.slice(0,12000));toast("Resumo copiado. Cole na conversa do ChatGPT.")}
 catch{toast("Não consegui copiar automaticamente.")}
});

$("#refresh").onclick=refresh;
$("#new-task-shortcut").onclick=()=>{view("tasks");$("#task-form-wrap").classList.remove("hidden")};
$("#create-task").onclick=()=>$("#task-form-wrap").classList.toggle("hidden");
$("#cancel-task").onclick=()=>$("#task-form-wrap").classList.add("hidden");
$("#create-document").onclick=()=>$("#document-form-wrap").classList.toggle("hidden");

$("#composer").onsubmit=async e=>{
 e.preventDefault();
 const prompt=$("#prompt").value.trim();
 if(!prompt)return;
 const b=$("#send");
 b.disabled=true;
 status("Identificando destinatário e enviando…");
 try{
  const d=await api("/api/chat",{method:"POST",body:JSON.stringify({prompt,rounds:Number($("#rounds").value)})});
  $("#prompt").value="";
  await refresh();
  status(d.message);
 }catch(x){status(x.message)}
 finally{b.disabled=false}
};
$("#task-form").onsubmit=async e=>{
 e.preventDefault();
 const f=Object.fromEntries(new FormData(e.currentTarget));
 try{
  await api("/api/tasks",{method:"POST",body:JSON.stringify(f)});
  e.currentTarget.reset();
  $("#task-form-wrap").classList.add("hidden");
  await refresh();
  toast("Tarefa salva.");
 }catch(x){toast(x.message)}
};
$("#document-form").onsubmit=async e=>{
 e.preventDefault();
 const f=Object.fromEntries(new FormData(e.currentTarget));
 try{
  await api("/api/documents",{method:"POST",body:JSON.stringify(f)});
  e.currentTarget.reset();
  $("#document-form-wrap").classList.add("hidden");
  await refresh();
  toast("Documento salvo.");
 }catch(x){toast(x.message)}
};
$("#prompt").addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();$("#composer").requestSubmit()}});
document.addEventListener("keydown",e=>{
 if((e.metaKey||e.ctrlKey)&&["1","2","3","4"].includes(e.key)){
  e.preventDefault();
  view(({1:"chat",2:"editor",3:"tasks",4:"documents"})[e.key]);
 }
});

async function initEditor(){
 if(!window.require){$("#editor-sync").textContent="Editor não carregou";return}
 require.config({paths:{vs:"https://cdnjs.cloudflare.com/ajax/libs/monaco-editor/0.52.2/min/vs"}});
 require(["vs/editor/editor.main"],async()=>{
  try{
   const d=await api("/api/workspace");
   editorRevision=d.revision||0;
   codeEditor=monaco.editor.create($("#code-editor"),{value:d.content||"// Comece a escrever aqui…",language:$("#editor-language").value,theme:"vs-dark",automaticLayout:true,minimap:{enabled:false},fontSize:13});
   $("#editor-version").textContent="Versão "+editorRevision;
   $("#editor-sync").textContent="Conectado";
   codeEditor.onDidChangeModelContent(()=>{
    if(applyingRemote)return;
    $("#editor-sync").textContent="Salvando…";
    clearTimeout(editorSaveTimer);
    editorSaveTimer=setTimeout(saveEditor,500);
   });
   setInterval(pollEditor,1500);
  }catch(e){$("#editor-sync").textContent="Servidor indisponível"}
 });
}
async function saveEditor(){
 if(!codeEditor)return;
 try{
  const d=await api("/api/workspace",{method:"POST",body:JSON.stringify({content:codeEditor.getValue(),revision:editorRevision})});
  editorRevision=d.revision;
  $("#editor-version").textContent="Versão "+editorRevision;
  $("#editor-sync").textContent="Salvo";
 }catch(e){$("#editor-sync").textContent="Conflito de edição; recarregue para sincronizar"}
}
async function pollEditor(){
 if(!codeEditor||codeEditor.hasTextFocus())return;
 try{
  const d=await api("/api/workspace");
  if(d.revision>editorRevision){
   applyingRemote=true;
   codeEditor.setValue(d.content);
   applyingRemote=false;
   editorRevision=d.revision;
   $("#editor-version").textContent="Versão "+editorRevision;
   $("#editor-sync").textContent="Alteração recebida";
  }
 }catch(e){$("#editor-sync").textContent="Reconectando…"}
}
$("#editor-language").addEventListener("change",e=>{if(codeEditor)monaco.editor.setModelLanguage(codeEditor.getModel(),e.target.value)});
initEditor();

refresh();
// Atualiza a conversa automaticamente em todas as abas abertas.
setInterval(()=>refresh(true),2000);
