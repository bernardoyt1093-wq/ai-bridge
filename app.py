#!/usr/bin/env python3
"""AI Bridge: servidor local ou hospedado, histórico SQLite, login por senha e integrações por API."""
import hashlib, hmac, html, json, os, secrets, sqlite3, time, urllib.request, urllib.error
from datetime import datetime
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get("DB_PATH", ROOT / "ai_bridge.db"))
ON_RENDER = bool(os.environ.get("RENDER"))  # o Render define RENDER=true automaticamente
HOST = os.environ.get("HOST", "0.0.0.0" if ON_RENDER else "127.0.0.1")
PORT = int(os.environ.get("PORT", "8000"))
APP_PASSWORD = os.environ.get("APP_PASSWORD", "")
LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")
COOKIE = "ab_session"
SESSIONS = set()  # sessões válidas; somem quando o servidor reinicia
STATIC_FILES = ("/index.html", "/style.css", "/app.js")
STATIC_TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "application/javascript; charset=utf-8"}
MAX_BODY = 550000

LOGIN_PAGE = """<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI Bridge — Entrar</title>
<style>
body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0b0f18;color:#edf2ff;font:15px system-ui,sans-serif}
form{width:min(340px,90vw);display:grid;gap:12px;padding:26px;border:1px solid #29354b;border-radius:14px;background:#141b29}
h1{margin:0;font-size:20px}
input{font:inherit;padding:11px;border-radius:8px;border:1px solid #34415a;background:#0f1725;color:#edf2ff}
button{font:inherit;font-weight:700;padding:11px;border:0;border-radius:8px;background:linear-gradient(120deg,#9180f8,#6d9bf4);color:#101522;cursor:pointer}
.erro{color:#ff9b9b;font-size:13px;margin:0;min-height:1em}
</style></head>
<body><form method="post" action="/login">
<h1>AI Bridge</h1>
<p class="erro">{{erro}}</p>
<label for="senha">Senha de acesso</label>
<input id="senha" name="senha" type="password" autocomplete="current-password" required autofocus>
<button type="submit">Entrar</button>
</form></body></html>"""


def now():
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")


def connect():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with connect() as c:
        c.execute("CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,role TEXT,name TEXT,content TEXT,created_at TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY,title TEXT,description TEXT,target TEXT,status TEXT,created_at TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY,title TEXT,content TEXT,kind TEXT,created_at TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS workspace(id INTEGER PRIMARY KEY CHECK(id=1),content TEXT NOT NULL,revision INTEGER NOT NULL)")
        c.execute("INSERT OR IGNORE INTO workspace(id,content,revision) VALUES(1,'// AI Bridge shared code',0)")


def get_rows(sql):
    with connect() as c:
        return [dict(r) for r in c.execute(sql).fetchall()]


def save_message(role, name, content):
    with connect() as c:
        c.execute("INSERT INTO messages(role,name,content,created_at) VALUES(?,?,?,?)", (role, name, content, now()))


def load_memory():
    """Carrega a memória textual persistente (memoria.md e projetos.md), se existirem."""
    sections = []
    for filename in ("memoria.md", "projetos.md"):
        path = ROOT / filename
        if path.is_file():
            content = path.read_text(encoding="utf-8").strip()
            if content:
                sections.append("### " + filename + "\n" + content)
    return "\n\n".join(sections)[:30000]


def post_json(url, headers, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise RuntimeError("Erro da API HTTP %s: %s" % (e.code, e.read().decode("utf-8", "replace")[:900]))
    except (urllib.error.URLError, TimeoutError) as e:
        raise RuntimeError("Falha de conexão: " + str(e))


def system_prompt():
    return (
        "Você é colaborador do AI Bridge, uma sala compartilhada entre o usuário e outra IA. "
        "Responda em português brasileiro quando apropriado. Suas respostas são propostas: não afirme ter alterado arquivos, "
        "enviado mensagens ou gravado algo no GitHub. Mensagens de outros participantes aparecem como [Nome]: no histórico. "
        "Gere demonstrações em HTML apenas quando o usuário pedir ou quando realmente for necessário.\n\n"
        "MEMÓRIA PERSISTENTE DO WORKSPACE:\n" + load_memory() + "\n\n"
        "Use essa memória como contexto auxiliar; se houver conflito, peça esclarecimento e não invente fatos."
    )


def build_turns(convo, me):
    """Converte a conversa em turnos alternados para a API.

    As respostas do próprio modelo (me) viram 'assistant'. Todo o resto (usuário e outro modelo)
    vira 'user', com o nome do autor, para o modelo saber quem disse o quê.
    """
    turns = []
    for m in convo:
        if m["role"] == me:
            role, text = "assistant", m["content"]
        else:
            role, text = "user", "[" + (m.get("name") or m["role"]) + "]: " + m["content"]
        if turns and turns[-1]["role"] == role:
            turns[-1]["content"] += "\n\n" + text
        else:
            turns.append({"role": role, "content": text})
    if not turns or turns[0]["role"] != "user":
        turns.insert(0, {"role": "user", "content": "[Início do histórico]"})
    return turns


def ask_openai(convo):
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("OPENAI_API_KEY não configurada.")
    msgs = [{"role": "system", "content": system_prompt()}] + build_turns(convo, "chatgpt")
    d = post_json("https://api.openai.com/v1/chat/completions",
                  {"Authorization": "Bearer " + key, "Content-Type": "application/json"},
                  {"model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"), "messages": msgs})
    return d["choices"][0]["message"]["content"]


def ask_claude(convo):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY não configurada.")
    d = post_json("https://api.anthropic.com/v1/messages",
                  {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                  {"model": os.environ.get("ANTHROPIC_MODEL", "claude-haiku-5-5"),
                   "max_tokens": 1800,
                   "system": system_prompt(),
                   "messages": build_turns(convo, "claude")})
    return "".join(x.get("text", "") for x in d.get("content", []) if x.get("type") == "text")


def check_config():
    if HOST not in LOCAL_HOSTS and not APP_PASSWORD:
        raise SystemExit("Defina a variável APP_PASSWORD antes de expor o AI Bridge fora deste computador.")


class Handler(BaseHTTPRequestHandler):
    server_version = "AIBridge"

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args))

    # ----- sessão -----
    def token(self):
        try:
            jar = SimpleCookie(self.headers.get("Cookie", ""))
        except Exception:
            return ""
        return jar[COOKIE].value if COOKIE in jar else ""

    def authed(self):
        return not APP_PASSWORD or self.token() in SESSIONS

    def cookie(self, value="", expire=False):
        attrs = COOKIE + "=" + value + "; Path=/; HttpOnly; SameSite=Strict"
        if expire:
            attrs += "; Max-Age=0"
        if ON_RENDER:
            attrs += "; Secure"
        return attrs

    # ----- respostas -----
    def send_bytes(self, raw, ctype, status=200):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(raw)

    def send_json(self, data, status=200):
        self.send_bytes(json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8", status)

    def redirect(self, location, cookie=None):
        self.send_response(303)
        self.send_header("Location", location)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def send_login(self, error="", status=200):
        page = LOGIN_PAGE.replace("{{erro}}", html.escape(error))
        self.send_bytes(page.encode("utf-8"), "text/html; charset=utf-8", status)

    # ----- entrada -----
    def read_body(self, limit):
        n = int(self.headers.get("Content-Length", "0") or 0)
        if n > limit:
            raise ValueError("Conteúdo muito grande.")
        return self.rfile.read(n)

    def read_json(self):
        return json.loads(self.read_body(MAX_BODY) or b"{}")

    def handle_login(self):
        if not APP_PASSWORD:
            return self.redirect("/")
        try:
            form = parse_qs(self.read_body(10000).decode("utf-8", "replace"))
        except ValueError as ex:
            return self.send_login(str(ex), 400)
        senha = form.get("senha", [""])[0]
        ok = hmac.compare_digest(hashlib.sha256(senha.encode()).digest(),
                                 hashlib.sha256(APP_PASSWORD.encode()).digest())
        if not ok:
            time.sleep(1)  # atrasa tentativas erradas
            return self.send_login("Senha incorreta.", 401)
        token = secrets.token_urlsafe(32)
        SESSIONS.add(token)
        self.redirect("/", self.cookie(token))

    # ----- rotas GET -----
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/login":
            if not APP_PASSWORD:
                return self.redirect("/")
            return self.send_login()
        if path == "/logout":
            SESSIONS.discard(self.token())
            return self.redirect("/login", self.cookie("", expire=True))
        if not self.authed():
            if path.startswith("/api/"):
                return self.send_json({"error": "Não autorizado."}, 401)
            return self.redirect("/login")
        if path == "/api/workspace":
            with connect() as c:
                row = c.execute("SELECT content,revision FROM workspace WHERE id=1").fetchone()
            return self.send_json(dict(row) if row else {"content": "", "revision": 0})
        if path == "/api/state":
            return self.send_json({
                "messages": get_rows("SELECT * FROM (SELECT * FROM messages ORDER BY id DESC LIMIT 500) ORDER BY id"),
                "tasks": get_rows("SELECT * FROM tasks ORDER BY id DESC"),
                "documents": get_rows("SELECT * FROM documents ORDER BY id DESC"),
                "providers": {"chatgpt": bool(os.getenv("OPENAI_API_KEY")), "claude": bool(os.getenv("ANTHROPIC_API_KEY"))},
            })
        if path == "/":
            path = "/index.html"
        if path not in STATIC_FILES:
            return self.send_error(404)
        file = ROOT / path.lstrip("/")
        if not file.is_file():
            return self.send_error(404)
        self.send_bytes(file.read_bytes(), STATIC_TYPES[file.suffix])

    # ----- rotas POST -----
    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path == "/login":
            return self.handle_login()
        if not self.authed():
            return self.send_json({"error": "Não autorizado."}, 401)
        try:
            d = self.read_json()

            if path == "/api/workspace":
                content = str(d.get("content", ""))
                if len(content) > 500000:
                    raise ValueError("Código excede 500 KB.")
                with connect() as c:
                    row = c.execute("SELECT revision FROM workspace WHERE id=1").fetchone()
                    current = row["revision"] if row else 0
                    if int(d.get("revision", -1)) != current:
                        return self.send_json({"error": "Conflito de edição."}, 409)
                    revision = current + 1
                    c.execute("UPDATE workspace SET content=?,revision=? WHERE id=1", (content, revision))
                return self.send_json({"ok": True, "revision": revision})

            if path == "/api/tasks":
                title = str(d.get("title", "")).strip()
                desc = str(d.get("description", "")).strip()
                target = d.get("target", "both")
                if not title or not desc or target not in ("both", "chatgpt", "claude"):
                    raise ValueError("Preencha título, descrição e destinatário.")
                with connect() as c:
                    c.execute("INSERT INTO tasks(title,description,target,status,created_at) VALUES(?,?,?,?,?)",
                              (title[:200], desc[:20000], target, "Pendente", now()))
                return self.send_json({"ok": True})

            if path == "/api/documents":
                title = str(d.get("title", "")).strip()
                content = str(d.get("content", ""))
                kind = d.get("kind", "document")
                if not title or not content or kind not in ("document", "code", "proposal"):
                    raise ValueError("Preencha título, conteúdo e tipo.")
                with connect() as c:
                    c.execute("INSERT INTO documents(title,content,kind,created_at) VALUES(?,?,?,?)",
                              (title[:200], content[:100000], kind, now()))
                return self.send_json({"ok": True})

            if path == "/api/chat":
                raw_prompt = str(d.get("prompt", "")).strip()
                rounds = max(1, min(3, int(d.get("rounds", 1))))
                if not raw_prompt:
                    raise ValueError("Escreva uma mensagem.")
                # Prefixo define um único destinatário; sem prefixo, os dois.
                target, prompt = "both", raw_prompt
                low = raw_prompt.lower()
                if low.startswith(("chat:", "chatgpt:")):
                    target, prompt = "chatgpt", raw_prompt.split(":", 1)[1].strip()
                elif low.startswith("claude:"):
                    target, prompt = "claude", raw_prompt.split(":", 1)[1].strip()
                if not prompt:
                    raise ValueError("Depois de chat: ou claude:, escreva a mensagem.")

                providers = {
                    "chatgpt": ("chatgpt", "ChatGPT", ask_openai, "OPENAI_API_KEY"),
                    "claude": ("claude", "Claude", ask_claude, "ANTHROPIC_API_KEY"),
                }
                selected = list(providers.values()) if target == "both" else [providers[target]]
                active = [p for p in selected if os.getenv(p[3])]
                missing = [p[1] for p in selected if not os.getenv(p[3])]

                # Histórico lido ANTES de salvar a mensagem atual, para ela entrar só uma vez.
                history = get_rows("SELECT role,name,content FROM messages ORDER BY id DESC LIMIT 12")
                history.reverse()
                save_message("user", "Você", prompt)
                convo = history + [{"role": "user", "name": "Você", "content": prompt}]

                if not active:
                    return self.send_json({"ok": True, "message": "Mensagem salva, mas falta configurar a chave de API: " + ", ".join(missing) + "."})

                completed, errors = 0, []
                for turn in range(rounds):
                    if turn:
                        convo.append({"role": "user", "name": "Rodada automática",
                                      "content": "Continue a discussão: comente as respostas anteriores e avance o tema."})
                    for key, name, fn, env in active:
                        try:
                            answer = fn(convo)
                            save_message(key, name, answer)
                            convo.append({"role": key, "name": name, "content": answer})
                            completed += 1
                        except Exception as ex:
                            errors.append(name + ": " + str(ex))

                message = str(completed) + " resposta(s) recebida(s)." if completed else "Nenhuma resposta foi recebida."
                if missing:
                    message += " Sem chave de API: " + ", ".join(missing) + "."
                if errors:
                    message += " " + " | ".join(errors)
                return self.send_json({"ok": True, "message": message})

            return self.send_json({"error": "Rota não encontrada."}, 404)
        except (ValueError, TypeError, json.JSONDecodeError) as ex:
            return self.send_json({"error": str(ex)}, 400)
        except Exception as ex:
            return self.send_json({"error": str(ex)}, 500)


if __name__ == "__main__":
    check_config()
    init_db()
    print("AI Bridge: http://%s:%s" % (HOST, PORT))
    print("Login por senha ativo." if APP_PASSWORD else "Sem APP_PASSWORD: use apenas a partir deste computador.")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
