# Hermes para o projeto IoT

O Hermes roda na VPS do agente e consulta as entidades de temperatura e umidade do Home Assistant pela API REST. A configuração usa o provedor `openai-codex` com login pela conta do ChatGPT. O modelo inicial é `gpt-6-sol` e pode ser ajustado no `config.yaml`. [Provedores do Hermes](https://hermes-agent.nousresearch.com/docs/integrations/providers)

## Primeira configuração

1. Copie `.env.example` para `.env` na VPS do Hermes.
2. Gere uma chave própria para `HERMES_API_KEY` com `openssl rand -hex 32`. Essa chave autentica a ponte na API do Hermes.
3. Confirme que `HA_URL` é acessível da VPS do Hermes. Crie um token de acesso de longa duração no perfil do Home Assistant e salve em `HA_TOKEN`. Copie os IDs reais das duas entidades em **Ferramentas do desenvolvedor → Estados**. [Autenticação da API do Home Assistant](https://contributors.home-assistant.io/core/internals/rest-api/#authentication)
4. Habilite o login por código de dispositivo nas configurações de segurança da sua conta do ChatGPT. Execute o primeiro comando abaixo e conclua a autorização no navegador. Depois inicie o serviço e confira o registro das ferramentas. [Autenticação por código de dispositivo](https://learn.chatgpt.com/docs/auth#login-on-headless-devices)

```bash
docker compose run --rm hermes auth add openai-codex --type oauth --no-browser
docker compose up -d --wait
docker compose exec hermes hermes mcp test iot
```

O volume `hermes_data` guarda as credenciais OAuth, as sessões e os dados do Hermes. Para alterar o modelo, as instruções do agente ou a configuração MCP, edite os arquivos do repositório e execute `docker compose up -d --force-recreate --wait`. [Hermes em Docker](https://hermes-agent.nousresearch.com/docs/user-guide/docker)

## Ferramentas

| Ferramenta | Resposta |
| --- | --- |
| `ler_sensor(nome)` | Último valor registrado, unidade e carimbo de atualização da entidade. |
| `consultar_historico(sensor, horas)` | Mínimo, máximo, média ponderada pelo tempo e tendência no período. A tendência compara o primeiro e o último valor válidos. |
| `controlar_dispositivo(nome, acao)` | Envia o comando `ligar` ou `desligar` para `ventilador_virtual`. |
| `consultar_status_ventilador()` | Estado atual (`ligado` ou `desligado`) de `switch.ventilador_virtual` pela API do Home Assistant. |

As ferramentas dos sensores aceitam `temperatura` ou `umidade` e consultam apenas as duas entidades configuradas. O histórico depende das leituras registradas pelo Home Assistant. A média considera quanto tempo cada estado válido durou, pois o ESP32 publica a mudança de valor. [API de estados e histórico](https://contributors.home-assistant.io/core/internals/rest-api/)

Para exibir o ventilador virtual no painel, crie um interruptor MQTT no Home Assistant com `casa/sala/ventilador_virtual` como tópico de comando e de estado. Use `ON` para ligado e `OFF` para desligado. Ative **Retain** para preservar o estado quando o comando for enviado pelo painel. A ferramenta também usa `retain` ao publicar pelo Home Assistant. [Configuração de interruptores MQTT](https://www.home-assistant.io/integrations/switch.mqtt/)

## Chamar a API do Hermes

A API é publicada externamente na porta `8642` por padrão (`HERMES_PORT=8642`), respondendo via HTTP em `http://<IP_DA_VPS>:8642`. Garanta que a porta `8642` esteja liberada no firewall/security group da VPS (preferencialmente restrita aos IPs de origem confiáveis ou atrás de HTTPS). O endereço que o serviço chamador deve usar termina em `/v1/chat/completions` e a autenticação usa `HERMES_API_KEY` como token Bearer. [API do Hermes](https://hermes-agent.nousresearch.com/docs/user-guide/features/api-server)

Para testar na VPS do Hermes (ou remotamente substituindo `127.0.0.1` pelo IP da VPS), informe a chave em `HERMES_API_KEY` no terminal e faça a consulta abaixo.

```bash
read -rs HERMES_API_KEY
curl --fail-with-body http://127.0.0.1:8642/v1/chat/completions \
  -H "Authorization: Bearer $HERMES_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"hermes-agent","messages":[{"role":"user","content":"Qual é a temperatura e a umidade da sala agora?"}]}'
unset HERMES_API_KEY
```

A integração com WhatsApp usa o repositório da ponte. O serviço que recebe as mensagens de `bot/entrada` pode chamar esta API e publicar a resposta em `bot/saida`.
