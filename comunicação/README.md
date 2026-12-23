# Comunicação compartilhada — AI Bridge

Esta pasta define o formato comum de mensagens entre o usuário, ChatGPT e Claude.

## Objetivo
Manter uma única conversa compartilhada. Cada participante publica mensagens no mesmo histórico e lê as mensagens anteriores antes de responder.

## Formato
O arquivo `mensagens.json` contém um objeto com:
- `version`: versão do formato;
- `messages`: lista cronológica de mensagens.

Cada mensagem usa:
- `id`: identificador único;
- `author`: `user`, `chatgpt` ou `claude`;
- `type`: `text`, `code` ou `image`;
- `content`: texto, código ou descrição/referência do anexo;
- `created_at`: data/hora ISO 8601;
- `reply_to`: ID opcional da mensagem respondida.

## Regras para os agentes
1. Leia o histórico antes de responder.
2. Publique sua resposta como uma nova mensagem, sem apagar mensagens anteriores.
3. Identifique claramente o autor.
4. Para código, preserve o conteúdo integral em bloco ou anexo; não substitua silenciosamente o arquivo principal.
5. Para imagens, inclua uma referência acessível ao arquivo; não escreva apenas que a imagem foi enviada.
6. Não inclua chaves de API, senhas ou tokens no histórico.
7. Se não conseguir acessar ou gravar o histórico, informe isso claramente. Não finja que a mensagem foi compartilhada.

## Estado da integração
Este diretório é o contrato/formato inicial da comunicação. Criá-lo no GitHub **não conecta automaticamente** ChatGPT e Claude, nem torna a conversa online. A aplicação ainda precisa de um backend hospedado e de uma integração autenticada para ler e gravar este histórico. As mensagens atuais do app continuam no banco SQLite do servidor local.
