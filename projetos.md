# Projetos e trabalho em andamento

Use este arquivo para manter o estado resumido dos projetos entre conversas.

## AI Bridge
- Objetivo: uma sala compartilhada para mensagens e colaboração entre modelos.
- Estado atual: interface web e backend Python existentes; o backend usa SQLite local.
- Limitação: o projeto ainda não está hospedado como serviço online; mensagens da interface não chegam automaticamente a esta conversa do ChatGPT.
- Memória: `memoria.md` e este arquivo são incluídos no contexto das chamadas de API quando o backend roda.

## Próximas etapas
- Integrar edição da memória pela interface, com confirmação do usuário.
- Implementar sincronização de mensagens e autenticação antes de disponibilizar o serviço online.
- Testar as integrações com as APIs em ambiente seguro.
