// Visão geral: estado dos equipamentos e comparação das séries de uma campanha.
// As curvas são só sobrepostas; nada é somado, promediado ou sincronizado.
import { comOrigem, pedir, repetir } from "./api.js";
import { classeDeCor, desenhar, pontos } from "./chart.js";
import { atualizarCartoes, linhaDeTabela, medida, situacao } from "./format.js";
import { Series } from "./series.js";

const INTERVALO_MS = 3000;

function linkIndividual(id, ensaio) {
  const a = document.createElement("a");
  a.href = "/painel/infiltrometros/" + encodeURIComponent(id) + (ensaio ? `?ensaio=${ensaio}` : "");
  a.textContent = id;
  return a;
}

function marcador(indice, id, ensaio) {
  const span = document.createElement("span");
  const cor = document.createElement("i");
  cor.className = "cor " + classeDeCor(indice);
  cor.setAttribute("aria-hidden", "true");
  span.append(cor, " ", linkIndividual(id, ensaio));
  return span;
}

function preencherCampanhas(seletor, campanhas) {
  const escolhida = seletor.dataset.escolhida;
  seletor.replaceChildren(...campanhas.map((c) => {
    const opcao = document.createElement("option");
    opcao.value = c.campanha_id;
    opcao.textContent = `${c.nome} · ${c.criada_em.slice(0, 16).replace("T", " ")}`
      + ` · ${c.infiltrometros.length} infiltrômetro${c.infiltrometros.length === 1 ? "" : "s"}`
      + `${c.encerrada_em ? "" : " · ativa"}`;
    return opcao;
  }));
  if (campanhas.some((c) => c.campanha_id === escolhida)) seletor.value = escolhida;
}

function mostrarCampanha(dados, equipamentos, redesenhar) {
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
    return linhaDeTabela([marcador(indice, id, atual.ensaio_id),
      proprios.some((e) => e.defeito) ? "⚠ Requer intervenção" : situacao(porId.get(id) || {}),
      medida(ultima?.tempo_ms), medida(ultima?.pressao_ar_kpa), medida(ultima?.pressao_coluna_agua_kpa),
      proprios.reduce((total, e) => total + e.medicoes.length, 0)]);
  });
  document.querySelector("#visao-corpo").replaceChildren(...linhas);
  if (redesenhar) { // sem leituras novas, os gráficos ficam como estão
    desenhar(document.querySelector("#visao-ar"), series.pressao_ar_kpa, "tempo (s) · pressão do ar (kPa)");
    desenhar(document.querySelector("#visao-agua"), series.pressao_coluna_agua_kpa,
      "tempo (s) · pressão da coluna d’água (kPa)");
  }
  const rotulo = document.querySelector("#visao-id");
  if (rotulo) rotulo.textContent = dados.campanha_id.slice(0, 8);
}

export function iniciarVisaoGeral() {
  const secao = document.querySelector("#visao-geral");
  if (!secao) return;
  const seletor = secao.querySelector("#visao-campanha");
  const aviso = secao.querySelector("#visao-aviso");
  const conteudo = secao.querySelector("#visao-conteudo");
  const baixar = secao.querySelector("#visao-baixar");
  const abrir = secao.querySelector("#visao-abrir");
  const fixa = secao.dataset.campanha; // tela de uma coleta: sem escolha de campanha
  let automatico = true; // acompanha a campanha mais recente até o usuário escolher outra
  let pedidoAtual = 0;
  let series = new Series();
  let mostrada = null; // campanha cujas séries estão acumuladas
  const { origem } = document.querySelector("#principal").dataset;
  const vazio = origem === "simulado"
    ? "Nenhuma campanha registrada. Inicie uma simulação."
    : "Nenhuma campanha registrada. Aguardando equipamento.";

  async function atualizar() {
    const pedido = ++pedidoAtual;
    let infiltrometros;
    if (fixa) {
      ({ infiltrometros } = await pedir(comOrigem("/api/infiltrometros", origem)));
    } else {
      const [{ campanhas }, unidades, { gateways, estado_coleta: estado }] = await Promise.all(
        ["/api/campanhas", "/api/infiltrometros", "/api/gateways"].map((rota) => pedir(comOrigem(rota, origem))));
      infiltrometros = unidades.infiltrometros;
      document.querySelector("#estado-coleta").textContent = estado;
      atualizarCartoes('#infiltrometros .unidade[data-id', infiltrometros, "infiltrometro_id");
      atualizarCartoes('#infiltrometros .gateway[data-gateway', gateways, "gateway_id");
      if (automatico && campanhas.length) seletor.dataset.escolhida = campanhas[0].campanha_id;
      preencherCampanhas(seletor, campanhas);
      conteudo.hidden = !campanhas.length;
      if (!campanhas.length) {
        aviso.textContent = vazio;
        return;
      }
    }
    const id = fixa || seletor.value;
    if (mostrada !== id) {
      series = new Series();
      mostrada = id;
    }
    let dados;
    let mudou = false;
    do { // recorte inicial e depois só o que chegou
      dados = await series.campanha(id);
      if (pedido !== pedidoAtual || (!fixa && seletor.value !== id)) { // resposta atrasada de outra seleção
        mostrada = null;
        return;
      }
      mudou ||= dados.mudou;
    } while (dados.falta);
    mostrarCampanha(dados, infiltrometros, mudou);
    if (baixar) baixar.href = `/api/campanhas/${id}/csv`;
    if (abrir) abrir.href = `/painel/campanhas/${id}`;
    aviso.textContent = "";
  }

  const falhou = (erro) => {
    aviso.textContent = "⚠ Sem atualização. Mostrando o último estado recebido. (" + erro.message + ")";
  };
  seletor?.addEventListener("change", () => {
    automatico = false;
    seletor.dataset.escolhida = seletor.value;
    atualizar().catch(falhou);
  });
  repetir(atualizar, INTERVALO_MS, falhou);
}
