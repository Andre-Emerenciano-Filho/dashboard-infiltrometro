// Visão geral: estado dos equipamentos e comparação das séries de uma campanha.
// As curvas são só sobrepostas; nada é somado, promediado ou sincronizado.
import { comOrigem, pedir, repetir } from "./api.js";
import { classeDeCor, desenhar, pontos } from "./chart.js";
import { atualizarCartoes, linhaDeTabela, medida, situacao } from "./format.js";
import { SeriesFilter } from "./series-filter.js";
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

function marcaDeCor(indice) {
  const cor = document.createElement("i");
  cor.className = "cor " + classeDeCor(indice);
  cor.setAttribute("aria-hidden", "true");
  return cor;
}

function desenharSeries(dados, filtro) {
  const ids = [...new Set(dados.ensaios.map((e) => e.infiltrometro_id))];
  filtro.atualizar(ids, marcaDeCor);
  for (const [campo, alvo, rotulo] of [
    ["pressao_ar_kpa", "#visao-ar", "tempo (s) · pressão do ar (kPa)"],
    ["pressao_coluna_agua_kpa", "#visao-agua", "tempo (s) · pressão da coluna d’água (kPa)"]]) {
    const visiveis = dados.ensaios.filter((e) => filtro.visivel(e.infiltrometro_id))
      .map((e) => ({ pontos: pontos(e.medicoes, campo), classe: classeDeCor(ids.indexOf(e.infiltrometro_id)) }));
    desenhar(document.querySelector(alvo), visiveis, rotulo,
      visiveis.length ? undefined : "Nenhuma série selecionada");
  }
}

function mostrarCampanha(dados, equipamentos, daColeta) {
  const porId = new Map(equipamentos.map((e) => [e.infiltrometro_id, e]));
  const ids = [...new Set(dados.ensaios.map((e) => e.infiltrometro_id))];
  const linhas = ids.map((id, indice) => {
    const proprios = dados.ensaios.filter((e) => e.infiltrometro_id === id);
    const atual = proprios.find((e) => !e.encerrado) || proprios[proprios.length - 1];
    const ultima = atual.medicoes[atual.medicoes.length - 1];
    return linhaDeTabela([marcador(indice, id, atual.ensaio_id),
      proprios.some((e) => e.defeito) ? "⚠ Requer intervenção"
        // na tela da coleta, um ensaio encerrado não herda a comunicação de outra coleta
        : daColeta && atual.encerrado ? "Encerrado" : situacao(porId.get(id) || {}),
      medida(ultima?.tempo_ms), medida(ultima?.pressao_ar_kpa), medida(ultima?.pressao_coluna_agua_kpa),
      proprios.reduce((total, e) => total + e.medicoes.length, 0)]);
  });
  document.querySelector("#visao-corpo").replaceChildren(...linhas);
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
  const manual = secao.querySelector(".atualizar-manual");
  let ultimo = null; // última resposta da campanha mostrada
  let completa = null; // campanha encerrada já carregada: não é consultada de novo sozinha
  const filtro = new SeriesFilter(secao.querySelector("#visao-series"), () => ultimo && desenharSeries(ultimo, filtro));
  const vazio = origem === "simulado"
    ? "Nenhuma campanha registrada. Inicie uma simulação."
    : "Nenhuma campanha registrada. Aguardando equipamento.";

  async function atualizar(forcar = false) {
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
      ultimo = null;
      completa = null;
      filtro.trocar(id);
    }
    manual.hidden = completa !== id;
    if (completa === id && !forcar) { // só os estados dos equipamentos continuam mudando
      mostrarCampanha(ultimo, infiltrometros, Boolean(fixa));
      aviso.textContent = ""; // o servidor respondeu: um aviso de queda anterior sai
      return !fixa;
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
    ultimo = dados;
    completa = dados.encerrada_em ? id : null;
    manual.hidden = completa !== id;
    mostrarCampanha(dados, infiltrometros, Boolean(fixa));
    if (mudou || forcar) desenharSeries(dados, filtro); // sem leituras novas, os gráficos ficam como estão
    if (baixar) baixar.href = `/api/campanhas/${id}/csv`;
    if (abrir) abrir.href = `/painel/campanhas/${id}`;
    aviso.textContent = "";
    return !(fixa && completa);
  }

  const falhou = (erro) => {
    aviso.textContent = "⚠ Sem atualização. Mostrando o último estado recebido. (" + erro.message + ")";
  };
  seletor?.addEventListener("change", () => {
    automatico = false;
    seletor.dataset.escolhida = seletor.value;
    atualizar().catch(falhou);
  });
  secao.querySelector("#visao-atualizar").addEventListener("click", () => atualizar(true).catch(falhou));
  repetir(() => atualizar(), INTERVALO_MS, falhou);
}
