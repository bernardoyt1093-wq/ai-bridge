# AI Bridge

Sala local de colaboração entre ChatGPT e Claude, com histórico SQLite, tarefas e documentos.

## Requisitos
- Python 3.9 ou superior.
- Chaves próprias de API para receber respostas. O uso das APIs pode ser cobrado separadamente das assinaturas dos chats.

## Iniciar no Windows (PowerShell)
1. Abra a pasta do projeto no terminal.
2. Configure as chaves somente na sessão atual do terminal:
   - `$env:OPENAI_API_KEY="sua-chave"`
   - `$env:ANTHROPIC_API_KEY="sua-chave"`
3. Execute `python app.py`.
4. Abra http://127.0.0.1:8000.

Sem chaves, o app permite salvar mensagens, tarefas e documentos localmente, mas não recebe respostas automáticas.

## Segurança
- O servidor escuta somente em `127.0.0.1`, acessível apenas pelo próprio computador.
- Nunca coloque chaves de API no código, no HTML ou no GitHub.
- O banco `ai_bridge.db` é criado localmente na primeira execução e não é enviado ao repositório.
- Não exponha este servidor diretamente à internet. Acesso remoto exige autenticação, HTTPS, proteção CSRF e limites de uso.

Esta é uma primeira versão funcional e precisa ser testada no ambiente antes de uso contínuo.


## Sincronização da conversa
- A interface consulta o histórico automaticamente a cada 2 segundos enquanto a página está aberta.
- Isso permite que novas mensagens apareçam em outras abas conectadas ao mesmo backend, sem recarregar a página.
- A sincronização só funciona enquanto o servidor e o banco estiverem acessíveis. A versão atual continua local; não é um serviço hospedado nem uma conexão direta com esta conversa do ChatGPT.
