// Visão geral: estado dos equipamentos e comparação das séries de uma campanha.
// As curvas são só sobrepostas; nada é somado, promediado ou sincronizado.
import { pedir, repetir } from "./api.js";
import { classeDeCor, desenhar, pontos } from "./chart.js";
import { atualizarCartoes, linhaDeTabela, situacao } from "./format.js";

const INTERVALO_MS = 3000;

function linkIndividual(id) {
  const a = document.createElement("a");
  a.href = "/painel/infiltrometros/" + encodeURIComponent(id);
  a.textContent = id;
  return a;
}

function marcador(indice, id) {
  const span = document.createElement("span");
  const cor = document.createElement("i");
  cor.className = "cor " + classeDeCor(indice);
  cor.setAttribute("aria-hidden", "true");
  span.append(cor, " ", linkIndividual(id));
  return span;
}

function preencherCampanhas(seletor, campanhas) {
  const escolhida = seletor.dataset.escolhida;
  seletor.replaceChildren(...campanhas.map((c) => {
    const opcao = document.createElement("option");
    opcao.value = c.campanha_id;
    opcao.textContent = `${c.nome} · ${c.criada_em.slice(0, 16).replace("T", " ")}`
      + ` · ${c.infiltrometros.length} infiltrômetro${c.infiltrometros.length === 1 ? "" : "s"}`
      + `${c.origem === "simulado" ? " · simulado" : ""}${c.encerrada_em ? "" : " · ativa"}`;
    return opcao;
  }));
  if (campanhas.some((c) => c.campanha_id === escolhida)) seletor.value = escolhida;
}

function mostrarCampanha(dados, equipamentos) {
  const porId = new Map(equipamentos.map((e) => [e.infiltrometro_id, e]));
  const ids = [...new Set(dados.ensaios.map((e) => e.infiltrometro_id))];
  const series = { pressao_ar_kpa: [], pressao_coluna_agua_kpa: [] };
  for (const ensaio of dados.ensaios) {
    const classe = classeDeCor(ids.indexOf(ensaio.infiltrometro_id));
    for (const campo of Object.keys(series)) {
      series[campo].push({ pontos: pontos(ensaio.medicoes, campo), classe });
    }
  }
  const linhas = ids.map((id, indice) => {
    const proprios = dados.ensaios.filter((e) => e.infiltrometro_id === id);
    const atual = proprios.find((e) => !e.encerrado) || proprios[proprios.length - 1];
    const ultima = atual.medicoes[atual.medicoes.length - 1];
    return linhaDeTabela([marcador(indice, id), situacao(porId.get(id) || {}), ultima?.tempo_ms,
      ultima?.pressao_ar_kpa, ultima?.pressao_coluna_agua_kpa,
      proprios.reduce((total, e) => total + e.medicoes.length, 0)]);
  });
  document.querySelector("#visao-corpo").replaceChildren(...linhas);
  desenhar(document.querySelector("#visao-ar"), series.pressao_ar_kpa, "tempo (s) · pressão do ar (kPa)");
  desenhar(document.querySelector("#visao-agua"), series.pressao_coluna_agua_kpa,
    "tempo (s) · pressão da coluna d’água (kPa)");
  document.querySelector("#visao-origem").hidden = dados.origem !== "simulado";
}

export function iniciarVisaoGeral() {
  const secao = document.querySelector("#visao-geral");
  if (!secao) return;
  const seletor = secao.querySelector("#visao-campanha");
  const aviso = secao.querySelector("#visao-aviso");
  const conteudo = secao.querySelector("#visao-conteudo");
  const baixar = secao.querySelector("#visao-baixar");
  let automatico = true; // acompanha a campanha mais recente até o usuário escolher outra
  let pedidoAtual = 0;

  async function atualizar() {
    const pedido = ++pedidoAtual;
    const [{ campanhas }, { infiltrometros }, { gateways }] = await Promise.all(
      ["/api/campanhas", "/api/infiltrometros", "/api/gateways"].map((rota) => pedir(rota)));
    atualizarCartoes('#infiltrometros .unidade[data-id', infiltrometros, "infiltrometro_id");
    atualizarCartoes('#infiltrometros .gateway[data-gateway', gateways, "gateway_id");
    if (automatico && campanhas.length) seletor.dataset.escolhida = campanhas[0].campanha_id;
    preencherCampanhas(seletor, campanhas);
    conteudo.hidden = !campanhas.length;
    if (!campanhas.length) {
      aviso.textContent = "Nenhuma campanha registrada. Gere dados de teste ou inicie um ensaio.";
      return;
    }
    const id = seletor.value;
    const dados = await pedir(`/api/campanhas/${id}/medicoes`);
    if (pedido !== pedidoAtual || seletor.value !== id) return; // resposta atrasada de outra seleção
    mostrarCampanha(dados, infiltrometros);
    baixar.href = `/api/campanhas/${id}/csv`;
    aviso.textContent = "";
  }

  const falhou = (erro) => {
    aviso.textContent = "Sem atualização. Mostrando o último estado recebido. (" + erro.message + ")";
  };
  seletor.addEventListener("change", () => {
    automatico = false;
    seletor.dataset.escolhida = seletor.value;
    atualizar().catch(falhou);
  });
  repetir(atualizar, INTERVALO_MS, falhou);
}
