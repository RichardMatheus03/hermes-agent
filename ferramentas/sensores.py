import os
from datetime import datetime, timedelta, timezone
from math import isfinite
from typing import Any, Literal

import httpx
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

mcp = MCPServer("Sensores da sala")

HA_URL = os.environ["HA_URL"].rstrip("/")
HA_TOKEN = os.environ["HA_TOKEN"]
ENTIDADES = {
    "temperatura": os.environ["HA_TEMPERATURA_ENTITY_ID"],
    "umidade": os.environ["HA_UMIDADE_ENTITY_ID"],
}


def chamar_home_assistant(
    metodo: Literal["GET", "POST"],
    caminho: str,
    *,
    parametros: dict[str, str] | None = None,
    dados: dict[str, str | bool] | None = None,
) -> Any:
    try:
        resposta = httpx.request(
            metodo,
            f"{HA_URL}{caminho}",
            params=parametros,
            json=dados,
            headers={"Authorization": f"Bearer {HA_TOKEN}"},
            timeout=10,
        )
        resposta.raise_for_status()
    except httpx.HTTPStatusError as erro:
        codigo = erro.response.status_code
        raise ToolError(f"O Home Assistant retornou HTTP {codigo}.") from None
    except httpx.RequestError:
        raise ToolError("Falha de conexão com o Home Assistant.") from None

    try:
        return resposta.json()
    except ValueError:
        raise ToolError("O Home Assistant retornou uma resposta inválida.") from None


def valor_numerico(estado: str) -> float | None:
    try:
        valor = float(estado)
    except ValueError:
        return None
    return valor if isfinite(valor) else None


@mcp.tool()
def ler_sensor(nome: Literal["temperatura", "umidade"]) -> dict[str, Any]:
    """Retorna a última leitura de temperatura ou umidade da sala."""
    entidade = ENTIDADES[nome]
    estado = chamar_home_assistant("GET", f"/api/states/{entidade}")
    valor = valor_numerico(estado["state"])
    if valor is None:
        raise ToolError(f"O sensor de {nome} está sem uma leitura válida.")

    return {
        "sensor": nome,
        "valor": valor,
        "unidade": estado["attributes"].get("unit_of_measurement"),
        "ultima_atualizacao": estado["last_updated"],
    }


@mcp.tool()
def consultar_historico(
    sensor: Literal["temperatura", "umidade"], horas: int
) -> dict[str, Any]:
    """Retorna média, mínimo, máximo e tendência de um sensor nas últimas horas."""
    if horas < 1:
        raise ToolError("Informe um período de pelo menos uma hora.")

    fim = datetime.now(timezone.utc)
    inicio = fim - timedelta(hours=horas)
    historico = chamar_home_assistant(
        "GET",
        f"/api/history/period/{inicio.isoformat()}",
        parametros={
            "filter_entity_id": ENTIDADES[sensor],
            "end_time": fim.isoformat(),
            "minimal_response": "true",
            "significant_changes_only": "0",
        },
    )
    if not historico or not historico[0]:
        raise ToolError(f"Sem histórico de {sensor} no período solicitado.")

    estados = historico[0]
    registros = [
        (
            max(inicio, datetime.fromisoformat(estado["last_changed"])),
            valor_numerico(estado["state"]),
        )
        for estado in estados
    ]
    valores = []
    duracao_valida = 0.0
    soma_ponderada = 0.0

    # Cada leitura vale até o próximo estado. Intervalos indisponíveis ficam fora da média.
    proximos_registros = registros[1:] + [(fim, None)]
    for (instante, valor), (proximo_instante, _) in zip(registros, proximos_registros):
        duracao = (min(proximo_instante, fim) - instante).total_seconds()
        if valor is None or duracao <= 0:
            continue
        valores.append(valor)
        duracao_valida += duracao
        soma_ponderada += valor * duracao

    if not valores:
        raise ToolError(f"Sem leituras válidas de {sensor} no período solicitado.")

    tendencia = "estável"
    if valores[-1] > valores[0]:
        tendencia = "subiu"
    elif valores[-1] < valores[0]:
        tendencia = "caiu"

    atributos = estados[-1].get("attributes") or estados[0].get("attributes", {})
    return {
        "sensor": sensor,
        "horas": horas,
        "unidade": atributos.get("unit_of_measurement"),
        "media": round(soma_ponderada / duracao_valida, 2),
        "minimo": min(valores),
        "maximo": max(valores),
        "tendencia": tendencia,
    }


@mcp.tool()
def controlar_dispositivo(
    nome: Literal["ventilador_virtual"], acao: Literal["ligar", "desligar"]
) -> dict[str, str]:
    """Liga ou desliga o ventilador virtual do Home Assistant por MQTT."""
    comandos = {"ligar": "ON", "desligar": "OFF"}
    if nome != "ventilador_virtual" or acao not in comandos:
        raise ToolError("Use ventilador_virtual com a ação ligar ou desligar.")

    chamar_home_assistant(
        "POST",
        "/api/services/mqtt/publish",
        dados={
            "topic": "casa/sala/ventilador_virtual",
            "payload": comandos[acao],
            "retain": True,
        },
    )
    return {"dispositivo": nome, "acao": acao, "status": "comando_enviado"}


@mcp.tool()
def consultar_status_ventilador() -> dict[str, str]:
    """Consulta se o ventilador virtual está ligado ou desligado no Home Assistant."""
    entidade = chamar_home_assistant("GET", "/api/states/switch.ventilador_virtual")
    status = {"on": "ligado", "off": "desligado"}.get(entidade.get("state"))
    if status is None:
        raise ToolError("O estado do ventilador virtual está indisponível no Home Assistant.")

    return {"dispositivo": "ventilador_virtual", "status": status}


if __name__ == "__main__":
    mcp.run(transport="stdio")
