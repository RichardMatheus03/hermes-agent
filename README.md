# Hermes para o projeto IoT

O Hermes roda na VPS do agente e consulta as entidades de temperatura e umidade do Home Assistant pela API REST. A inferência roda no OpenRouter. O modelo inicial é `openai/gpt-5-mini` e pode ser ajustado no `config.yaml`. [Provedores do Hermes](https://hermes-agent.nousresearch.com/docs/integrations/providers)

## Primeira configuração

1. Copie `.env.example` para `.env` na VPS do Hermes.
2. Preencha `OPENROUTER_API_KEY` com a chave do provedor e gere uma chave própria para `HERMES_API_KEY` com `openssl rand -hex 32`.
3. Confirme que `HA_URL` é acessível da VPS do Hermes. Crie um token de acesso de longa duração no perfil do Home Assistant e salve em `HA_TOKEN`. Copie os IDs reais das duas entidades em **Ferramentas do desenvolvedor → Estados**. [Autenticação da API do Home Assistant](https://contributors.home-assistant.io/core/internals/rest-api/#authentication)
4. Inicie o serviço e confira o registro das ferramentas.

```bash
docker compose up -d --wait
docker compose exec hermes hermes mcp test iot
```

O volume `hermes_data` guarda as sessões e os dados do Hermes. Para alterar o modelo, as instruções do agente ou a configuração MCP, edite os arquivos do repositório e execute `docker compose up -d --force-recreate --wait`. [Hermes em Docker](https://hermes-agent.nousresearch.com/docs/user-guide/docker)

## Ferramentas

| Ferramenta | Resposta |
| --- | --- |
| `ler_sensor(nome)` | Último valor registrado, unidade e carimbo de atualização da entidade. |
| `consultar_historico(sensor, horas)` | Mínimo, máximo, média ponderada pelo tempo e tendência no período. A tendência compara o primeiro e o último valor válidos. |

As ferramentas aceitam `temperatura` ou `umidade` e consultam apenas as duas entidades configuradas. O histórico depende das leituras registradas pelo Home Assistant. A média considera quanto tempo cada estado válido durou, pois o ESP32 publica a mudança de valor. [API de estados e histórico](https://contributors.home-assistant.io/core/internals/rest-api/)

## Chamar a API do Hermes

A API escuta em `127.0.0.1:8642` por padrão. Para chamar de outra VPS, use um proxy HTTPS na VPS do Hermes ou vincule `HERMES_BIND_ADDRESS` ao IP da sua rede VPN. O endereço que o serviço chamador deve usar termina em `/v1/chat/completions` e a autenticação usa `HERMES_API_KEY` como token Bearer. [API do Hermes](https://hermes-agent.nousresearch.com/docs/user-guide/features/api-server)

Para testar na própria VPS do Hermes, informe a chave em `HERMES_API_KEY` no terminal e faça a consulta abaixo.

```bash
read -rs HERMES_API_KEY
curl --fail-with-body http://127.0.0.1:8642/v1/chat/completions \
  -H "Authorization: Bearer $HERMES_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"hermes-agent","messages":[{"role":"user","content":"Qual é a temperatura e a umidade da sala agora?"}]}'
unset HERMES_API_KEY
```

A integração com WhatsApp usa o repositório da ponte. O serviço que recebe as mensagens de `bot/entrada` pode chamar esta API e publicar a resposta em `bot/saida`.
