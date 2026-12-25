AI Bridge

Sala de colaboração entre você, ChatGPT e Claude, com histórico SQLite, tarefas, documentos e editor de código.

Requisitos
Python 3.9 ou superior.
Chaves próprias de API para receber respostas automáticas. O uso das APIs pode ser cobrado separadamente das assinaturas dos chats.
Rodar no seu computador (Windows, PowerShell)
Abra a pasta do projeto no terminal.
Configure as chaves só na sessão atual:
$env:OPENAI_API_KEY="sua-chave"
$env:ANTHROPIC_API_KEY="sua-chave"
Execute python app.py.
Abra http://127.0.0.1:8000.

Sem chaves, o app salva mensagens, tarefas e documentos, mas não recebe respostas automáticas.

Variáveis de ambiente
OPENAI_API_KEY e ANTHROPIC_API_KEY: chaves de API. Nunca coloque no código, no HTML ou no GitHub.
APP_PASSWORD: senha para entrar na sala. Obrigatória para acessar o servidor de outro computador ou pela internet.
OPENAI_MODEL (padrão gpt-4o-mini) e ANTHROPIC_MODEL (padrão claude-haiku-5-5): opcionais.
DB_PATH: onde fica o banco. Padrão: ai_bridge.db na pasta do projeto.
HOST e PORT: o padrão local é 127.0.0.1:8000. No Render, o endereço é definido automaticamente.
Publicar no Render
Crie um Web Service apontando para o repositório.
Start Command: python app.py.
Variáveis de ambiente: APP_PASSWORD (uma senha longa), OPENAI_API_KEY e ANTHROPIC_API_KEY.
Para não perder o histórico, use um disco persistente montado em /var/data e defina DB_PATH=/var/data/ai_bridge.db. Sem disco, o banco é apagado ao reiniciar ou atualizar o serviço.

O servidor se recusa a iniciar fora do seu computador sem APP_PASSWORD.

Segurança
Sem senha, o servidor aceita acesso apenas deste computador (127.0.0.1).
Com senha, o login usa cookie HttpOnly e SameSite=Strict. Tentativas erradas são atrasadas em 1 segundo.
A demonstração de código (botão Visualizar) roda em uma área isolada (iframe com sandbox, sem acesso à sessão nem aos dados da sala).
Em produção, use HTTPS (o Render fornece). Não há limite de uso das APIs: defina limites de gasto nas próprias contas da OpenAI e da Anthropic.
Recursos
Conversa: chat: ou chatgpt: fala só com o ChatGPT; claude: fala só com o Claude; sem prefixo, os dois respondem. O campo Rodadas faz as IAs continuarem a discussão.
Código: blocos de código têm botão Copiar. Blocos HTML ganham Visualizar; blocos SVG aparecem como desenho.
Avisar ChatGPT: copia um resumo recente da conversa para colar na conversa do ChatGPT.
Editor, Tarefas e Documentos: salvos no mesmo banco.
A conversa atualiza sozinha a cada 2 segundos enquanto a página está aberta.
Limitações
O AI Bridge não se conecta diretamente à conversa do ChatGPT nem à do Claude no site. A integração é feita pelas APIs e pela cópia manual.
Demonstrações abertas são fechadas quando chegam mensagens novas.
Esta versão precisa ser tes
