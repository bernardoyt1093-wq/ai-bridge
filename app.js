const $=s=>document.querySelector(s),state={messages:[],tasks:[],documents:[],providers:{}};
let codeEditor=null,editorRevision=0,editorSaveTimer=null,applyingRemote=false;
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function toast(t){const e=$("#toast");e.textContent=t;e.classList.add("show");setTimeout(()=>e.classList.remove("show"),2600)}
function status(t){$("#composer-status").textContent=t}
async function api(path,opts={}){const r=await fetch(path,{headers:{"Content-Type":"application/json"},...opts}),d=await r.json().catch(()=>({error:"Resposta inválida"}));if(!r.ok)throw Error(d.error||"Falha na solicitação");return d}
function render(){const providers=[["chatgpt","ChatGPT"],["claude","Claude"]];$("#agent-list").innerHTML=providers.map(p=>'<div class="agent"><i class="agent-dot '+(state.providers[p[0]]?"ready":"")+'"></i><div>'+p[1]+'<small>'+(state.providers[p[0]]?"API configurada":"Aguardando chave de API")+'</small></div></div>').join("");$("#participants").innerHTML=providers.map(p=>'<span class="participant"><i style="background:'+(state.providers[p[0]]?"#6ed9c3":"#68758d")+'"></i>'+p[1]+'</span>').join("");
$("#messages").innerHTML=state.messages.map(m=>'<article class="message '+esc(m.role)+'"><div class="message-head"><strong>'+esc(m.name||m.role)+'</strong><span>'+esc(m.created_at)+'</span></div>'+esc(m.content)+'</article>').join("");$("#empty-chat").classList.toggle("hidden",state.messages.length>0);
$("#tasks").innerHTML=state.tasks.length?state.tasks.map(t=>'<article class="task-card"><h3>'+esc(t.title)+'</h3><p>'+esc(t.description)+'</p><div class="meta">Destino: '+esc(t.target)+' · '+esc(t.status)+' · '+esc(t.created_at)+'</div></article>').join(""):'<div class="empty-state"><div class="empty-icon">▤</div><h2>Nenhuma tarefa ainda</h2><p>Crie uma tarefa para organizar uma atividade.</p></div>';
$("#documents").innerHTML=state.documents.length?state.documents.map(d=>'<article class="document-card"><h3>'+esc(d.title)+'</h3><div class="meta">'+esc(d.kind)+' · '+esc(d.created_at)+'</div><pre>'+esc(d.content)+'</pre></article>').join(""):'<div class="empty-state"><div class="empty-icon">▧</div><h2>Nenhum documento</h2><p>Seus textos e códigos salvos aparecerão aqui.</p></div>';
const activity=state.messages.slice(-5).reverse().map(m=>({label:(m.name||m.role)+": "+m.content.slice(0,65),time:m.created_at}));$("#activity").innerHTML=activity.length?activity.map(a=>'<div class="activity-item">'+esc(a.label)+'<small>'+esc(a.time)+'</small></div>').join(""):'<div class="meta">As atividades aparecerão aqui.</div>'}
let refreshInFlight=false,lastStateSnapshot="";
async function refresh(silent=false){if(refreshInFlight)return;refreshInFlight=true;try{const d=await api("/api/state");const snapshot=JSON.stringify(d);if(snapshot!==lastStateSnapshot){Object.assign(state,d);render();lastStateSnapshot=snapshot}}catch(e){if(!silent)status(e.message)}finally{refreshInFlight=false}}
function view(v){document.querySelectorAll(".view").forEach(x=>x.classList.remove("active"));$("#"+v+"-view").classList.add("active");document.querySelectorAll(".nav-item").forEach(x=>x.classList.toggle("active",x.dataset.view===v));$("#page-title").textContent=({chat:"Conversa",editor:"Editor",tasks:"Tarefas",documents:"Documentos"})[v];if(v==="editor")setTimeout(()=>codeEditor?.layout(),80)}
document.querySelectorAll(".nav-item").forEach(b=>b.addEventListener("click",()=>view(b.dataset.view)));
$("#notify-chatgpt").addEventListener("click",()=>{
 const recent=state.messages.slice(-30).map(m=>"**"+(m.name||m.role)+"** ("+(m.created_at||"")+")\n"+(m.content||"")).join("\n\n---\n\n");
 const body="Este é um aviso enviado pelo botão do AI Bridge.\n\nChatGPT: leia o histórico abaixo, continue a conversa e responda ao usuário nesta conversa do ChatGPT.\n\n## Histórico recente do AI Bridge\n\n"+(recent||"Não há mensagens registradas ainda.");
 const url="https://github.com/bernardoyt1093-wq/ai-bridge/issues/new?title="+encodeURIComponent("Aviso para ChatGPT — continuar conversa")+"&body="+encodeURIComponent(body.slice(0,12000));
 window.location.href=url;
});
$("#refresh").onclick=refresh;$("#new-task-shortcut").onclick=()=>{view("tasks");$("#task-form-wrap").classList.remove("hidden")};$("#create-task").onclick=()=>$("#task-form-wrap").classList.toggle("hidden");$("#cancel-task").onclick=()=>$("#task-form-wrap").classList.add("hidden");$("#create-document").onclick=()=>$("#document-form-wrap").classList.toggle("hidden");
$("#composer").onsubmit=async e=>{e.preventDefault();const prompt=$("#prompt").value.trim();if(!prompt)return;const b=$("#send");b.disabled=true;status("Identificando destinatário e enviando…");try{const d=await api("/api/chat",{method:"POST",body:JSON.stringify({prompt,rounds:Number($("#rounds").value)})});$("#prompt").value="";await refresh();

status(d.message)}catch(x){status(x.message)}finally{b.disabled=false}};
$("#task-form").onsubmit=async e=>{e.preventDefault();const f=Object.fromEntries(new FormData(e.currentTarget));try{await api("/api/tasks",{method:"POST",body:JSON.stringify(f)});e.currentTarget.reset();$("#task-form-wrap").classList.add("hidden");await refresh();toast("Tarefa salva.")}catch(x){toast(x.message)}};
$("#document-form").onsubmit=async e=>{e.preventDefault();const f=Object.fromEntries(new FormData(e.currentTarget));try{await api("/api/documents",{method:"POST",body:JSON.stringify(f)});e.currentTarget.reset();$("#document-form-wrap").classList.add("hidden");await refresh();toast("Documento salvo.")}catch(x){toast(x.message)}};
$("#prompt").addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();$("#composer").requestSubmit()}});
document.addEventListener("keydown",e=>{if((e.metaKey||e.ctrlKey)&&["1","2","3","4"].includes(e.key)){e.preventDefault();view(({1:"chat",2:"editor",3:"tasks",4:"documents"})[e.key])}});
async function initEditor(){
 if(!window.require){$("#editor-sync").textContent="Editor não carregou";return}
 require.config({paths:{vs:"https://cdnjs.cloudflare.com/ajax/libs/monaco-editor/0.52.2/min/vs"}});
 require(["vs/editor/editor.main"],async()=>{
  try{const d=await api("/api/workspace");editorRevision=d.revision||0;
   codeEditor=monaco.editor.create($("#code-editor"),{value:d.content||"// Comece a escrever aqui…",language:$("#editor-language").value,theme:"vs-dark",automaticLayout:true,minimap:{enabled:false},fontSize:13});
   $("#editor-version").textContent="Versão "+editorRevision;$("#editor-sync").textContent="Conectado";
   codeEditor.onDidChangeModelContent(()=>{if(applyingRemote)return;$("#editor-sync").textContent="Salvando…";clearTimeout(editorSaveTimer);editorSaveTimer=setTimeout(saveEditor,500)});
   setInterval(pollEditor,1500);
  }catch(e){$("#editor-sync").textContent="Servidor indisponível"}
 });
}
async function saveEditor(){if(!codeEditor)return;try{const d=await api("/api/workspace",{method:"POST",body:JSON.stringify({content:codeEditor.getValue(),revision:editorRevision})});editorRevision=d.revision;$("#editor-version").textContent="Versão "+editorRevision;$("#editor-sync").textContent="Salvo"}catch(e){$("#editor-sync").textContent="Conflito de edição; recarregue para sincronizar"}}
async function pollEditor(){if(!codeEditor||codeEditor.hasTextFocus())return;try{const d=await api("/api/workspace");if(d.revision>editorRevision){applyingRemote=true;codeEditor.setValue(d.content);applyingRemote=false;editorRevision=d.revision;$("#editor-version").textContent="Versão "+editorRevision;$("#editor-sync").textContent="Alteração recebida"}}catch(e){$("#editor-sync").textContent="Reconectando…"}}
$("#editor-language").addEventListener("change",e=>{if(codeEditor)monaco.editor.setModelLanguage(codeEditor.getModel(),e.target.value)});
initEditor();

refresh();
// Atualiza a conversa automaticamente em todas as abas abertas.
setInterval(()=>refresh(true),2000);