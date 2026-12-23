#!/usr/bin/env python3
"""AI Bridge: servidor local, histórico SQLite e integrações opcionais."""
import json, os, sqlite3, urllib.request, urllib.error
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT=Path(__file__).resolve().parent
DB=ROOT/"ai_bridge.db"
HOST="0.0.0.0"
PORT=int(os.environ.get("PORT","8000"))

def now(): return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
def connect():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
def init_db():
    with connect() as c:
        c.execute("CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,role TEXT,name TEXT,content TEXT,created_at TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY,title TEXT,description TEXT,target TEXT,status TEXT,created_at TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY,title TEXT,content TEXT,kind TEXT,created_at TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS workspace(id INTEGER PRIMARY KEY CHECK(id=1),content TEXT NOT NULL,revision INTEGER NOT NULL)")
        c.execute("INSERT OR IGNORE INTO workspace(id,content,revision) VALUES(1,'// AI Bridge shared code',0)")
def get_rows(sql):
    with connect() as c: return [dict(r) for r in c.execute(sql).fetchall()]
def save_message(role,name,content):
    with connect() as c: c.execute("INSERT INTO messages(role,name,content,created_at) VALUES(?,?,?,?)",(role,name,content,now()))

def load_memory():
    """Carrega a memória textual persistente do workspace, se existir."""
    sections=[]
    for filename in ("memoria.md","projetos.md"):
        path=ROOT/filename
        if path.is_file():
            content=path.read_text(encoding="utf-8").strip()
            if content:
                sections.append("### "+filename+"\n"+content)
    return "\n\n".join(sections)[:30000]
def post_json(url,headers,payload):
    req=urllib.request.Request(url,data=json.dumps(payload).encode(),headers=headers,method="POST")
    try:
        with urllib.request.urlopen(req,timeout=90) as r: return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise RuntimeError("Erro da API HTTP %s: %s"%(e.code,e.read().decode("utf-8","replace")[:900]))
    except (urllib.error.URLError,TimeoutError) as e: raise RuntimeError("Falha de conexão: "+str(e))
def ask_openai(prompt,history):
    key=os.environ.get("OPENAI_API_KEY")
    if not key: raise RuntimeError("OPENAI_API_KEY não configurada.")
    msgs=[{"role":"system","content":"Você é colaborador do AI Bridge. Responda em português brasileiro quando apropriado. Suas respostas são propostas; não afirme ter alterado arquivos.\n\nMEMÓRIA PERSISTENTE DO WORKSPACE:\n"+load_memory()+"\n\nUse essa memória como contexto auxiliar; se houver conflito, peça esclarecimento e não invente fatos."}]
    msgs += [{"role":("user" if m["role"]=="user" else "assistant"),"content":m["content"]} for m in history if m["role"] in ("user","assistant","chatgpt","claude")]
    msgs.append({"role":"user","content":prompt})
    d=post_json("https://api.openai.com/v1/chat/completions",{"Authorization":"Bearer "+key,"Content-Type":"application/json"},{"model":os.environ.get("OPENAI_MODEL","gpt-4o-mini"),"messages":msgs})
    return d["choices"][0]["message"]["content"]
def ask_claude(prompt,history):
    key=os.environ.get("ANTHROPIC_API_KEY")
    if not key: raise RuntimeError("ANTHROPIC_API_KEY não configurada.")
    msgs=[{"role":("user" if m["role"]=="user" else "assistant"),"content":m["content"]} for m in history if m["role"] in ("user","assistant","chatgpt","claude")]
    msgs.append({"role":"user","content":prompt})
    d=post_json("https://api.anthropic.com/v1/messages",{"x-api-key":key,"anthropic-version":"2023-06-01","content-type":"application/json"},{"model":os.environ.get("ANTHROPIC_MODEL","claude-3-5-haiku-latest"),"max_tokens":1800,"system":"Você é colaborador do AI Bridge. Responda em português brasileiro quando apropriado. Suas respostas são propostas; não afirme ter alterado arquivos.\n\nMEMÓRIA PERSISTENTE DO WORKSPACE:\n"+load_memory()+"\n\nUse essa memória como contexto auxiliar; se houver conflito, peça esclarecimento e não invente fatos.","messages":msgs})
    return "".join(x.get("text","") for x in d.get("content",[]) if x.get("type")=="text")

class Handler(BaseHTTPRequestHandler):
    def log_message(self,fmt,*args): print("%s - %s"%(self.address_string(),fmt%args))
    def send_json(self,data,status=200):
        raw=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Length",str(len(raw))); self.send_header("Cache-Control","no-store"); self.end_headers(); self.wfile.write(raw)
    def read_json(self):
        n=int(self.headers.get("Content-Length","0"))
        if n>550000: raise ValueError("Conteúdo muito grande.")
        return json.loads(self.rfile.read(n) or b"{}")
    def do_GET(self):
        if self.path=="/api/workspace":
            with connect() as c: row=c.execute("SELECT content,revision FROM workspace WHERE id=1").fetchone()
            return self.send_json(dict(row) if row else {"content":"","revision":0})
        if self.path=="/api/state":
            return self.send_json({"messages":get_rows("SELECT * FROM messages ORDER BY id"),"tasks":get_rows("SELECT * FROM tasks ORDER BY id DESC"),"documents":get_rows("SELECT * FROM documents ORDER BY id DESC"),"providers":{"chatgpt":bool(os.getenv("OPENAI_API_KEY")),"claude":bool(os.getenv("ANTHROPIC_API_KEY"))}})
        path=self.path.split("?",1)[0]
        if path=="/": path="/index.html"
        if path not in ("/index.html","/style.css","/app.js"): return self.send_error(404)
        file=ROOT/path.lstrip("/")
        if not file.is_file(): return self.send_error(404)
        types={".html":"text/html; charset=utf-8",".css":"text/css; charset=utf-8",".js":"application/javascript; charset=utf-8"}
        raw=file.read_bytes(); self.send_response(200); self.send_header("Content-Type",types[file.suffix]); self.send_header("Content-Length",str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def do_POST(self):
        try:
            d=self.read_json()
            if self.path=="/api/workspace":
                content=str(d.get("content",""))
                if len(content)>500000: raise ValueError("Código excede 500 KB.")
                with connect() as c:
                    row=c.execute("SELECT revision FROM workspace WHERE id=1").fetchone()
                    current=row["revision"] if row else 0
                    if int(d.get("revision",-1))!=current: return self.send_json({"error":"Conflito de edição."},409)
                    revision=current+1
                    c.execute("UPDATE workspace SET content=?,revision=? WHERE id=1",(content,revision))
                return self.send_json({"ok":True,"revision":revision})
            if self.path=="/api/tasks":
                title=str(d.get("title","")).strip(); desc=str(d.get("description","")).strip(); target=d.get("target","both")
                if not title or not desc or target not in ("both","chatgpt","claude"): raise ValueError("Preencha título, descrição e destinatário.")
                with connect() as c: c.execute("INSERT INTO tasks(title,description,target,status,created_at) VALUES(?,?,?,?,?)",(title[:200],desc[:20000],target,"Pendente",now()))
                return self.send_json({"ok":True})
            if self.path=="/api/documents":
                title=str(d.get("title","")).strip(); content=str(d.get("content","")); kind=d.get("kind","document")
                if not title or not content or kind not in ("document","code","proposal"): raise ValueError("Preencha título, conteúdo e tipo.")
                with connect() as c: c.execute("INSERT INTO documents(title,content,kind,created_at) VALUES(?,?,?,?)",(title[:200],content[:100000],kind,now()))
                return self.send_json({"ok":True})
            if self.path=="/api/chat":
                raw_prompt=str(d.get("prompt","")).strip()
                rounds=max(1,min(3,int(d.get("rounds",1))))
                if not raw_prompt: raise ValueError("Escreva uma mensagem.")
                # Prefixo define um único destinatário; sem prefixo, os dois.
                target="both"
                prompt=raw_prompt
                if raw_prompt.lower().startswith(("chat:", "chatgpt:")):
                    target="chatgpt"; prompt=raw_prompt.split(":",1)[1].strip()
                elif raw_prompt.lower().startswith("claude:"):
                    target="claude"; prompt=raw_prompt.split(":",1)[1].strip()
                if not prompt: raise ValueError("Depois de chat: ou claude:, escreva a mensagem.")
                save_message("user","Você",prompt)
                history=get_rows("SELECT role,content FROM messages ORDER BY id DESC LIMIT 12"); history.reverse()
                available={"chatgpt":("chatgpt",ask_openai,"ChatGPT","OPENAI_API_KEY"),"claude":("claude",ask_claude,"Claude","ANTHROPIC_API_KEY")}
                selected=list(available.values()) if target=="both" else [available[target]]
                missing=[name for key,fn,name,env in selected if not os.getenv(env)]
                if missing:
                    return self.send_json({"ok":True,"message":"Mensagem salva, mas falta configurar a chave de API: "+", ".join(missing)+"."})
                completed=0; errors=[]
                for turn in range(rounds):
                    for key,fn,name,env in selected:
                        try:
                            answer=fn(prompt,history); save_message(key,name,answer); history.append({"role":"assistant","content":answer}); completed+=1
                        except Exception as ex: errors.append(name+": "+str(ex))
                message=str(completed)+" resposta(s) recebida(s)." if completed else "Nenhuma resposta foi recebida."
                if errors: message+=" "+" | ".join(errors)
                return self.send_json({"ok":True,"message":message})
            return self.send_json({"error":"Rota não encontrada."},404)
        except (ValueError,TypeError,json.JSONDecodeError) as ex: return self.send_json({"error":str(ex)},400)
        except Exception as ex: return self.send_json({"error":str(ex)},500)

if __name__=="__main__":
    init_db()
    print("AI Bridge local: http://%s:%s"%(HOST,PORT))
    print("Servidor AI Bridge disponível na rede. Ctrl+C encerra.")
    ThreadingHTTPServer((HOST,PORT),Handler).serve_forever()
