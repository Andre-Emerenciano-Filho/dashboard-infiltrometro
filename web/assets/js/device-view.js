// Página de um infiltrômetro: só as leituras do ensaio selecionado nesta página.
import { comOrigem, pedir, repetir } from "./api.js";
import { desenhar, pontos } from "./chart.js";
import { atualizarCartoes, linhaDeTabela, medida, situacao } from "./format.js";
import { Series } from "./series.js";

const INTERVALO_MS = 3000;

function mostrarEstado(unidade) {
  const estado = document.querySelector("#estado-unidade");
  estado.classList.toggle("desligado", !unidade.online);
  estado.querySelector("span").textContent = situacao(unidade);
  document.querySelector("#ind-recebido").textContent =
    unidade.ultima_leitura ? unidade.ultima_leitura.slice(11, 19) : "—";
  document.querySelector("#ind-limite").textContent = unidade.limite_s
    ? `offline após ${Math.round(unidade.limite_s)} s sem dados` : "";
}

const PAGINA = 50;

function linhaDeMedicao(m, legado) {
  return linhaDeTabela([m.sequencia, medida(m.tempo_ms), medida(m.pressao_ar_kpa),
    medida(m.pressao_coluna_agua_kpa), m.recebido_em, ...(legado ? [medida(m.nivel_mm)] : [])]);
}

// Tabela com as mais recentes primeiro (C08): começa com o que o servidor enviou,
// recebe as novas no topo e mostra as anteriores sob demanda, a partir da série já carregada.
class TabelaDeMedicoes {
  constructor(legado) {
    this.legado = legado;
    this.corpo = document.querySelector("#corpo-medicoes");
    this.contagem = document.querySelector("#contagem-medicoes");
    this.mais = document.querySelector("#mais-medicoes");
    this.mostradas = Number(this.corpo.dataset.mostradas || 0);
    this.medicoes = [];
    this.mais?.addEventListener("click", () => this.anteriores());
  }

  #linhas(lista) {
    return lista.slice().reverse().map((m) => linhaDeMedicao(m, this.legado));
  }

  atualizar(medicoes, novas, recomecou) {
    this.medicoes = medicoes;
    if (recomecou || !this.mostradas) {
      if (!medicoes.length) return;
      this.mostradas = Math.min(Math.max(this.mostradas, PAGINA), medicoes.length);
      this.corpo.replaceChildren(...this.#linhas(medicoes.slice(-this.mostradas)));
    } else if (novas.length) {
      this.corpo.prepend(...this.#linhas(novas));
      this.mostradas += novas.length;
    }
    this.#rodape();
  }

  anteriores() {
    const fim = this.medicoes.length - this.mostradas;
    const lote = this.medicoes.slice(Math.max(0, fim - PAGINA), fim);
    this.corpo.append(...this.#linhas(lote));
    this.mostradas += lote.length;
    this.#rodape();
  }

  #rodape() {
    const total = this.medicoes.length;
    if (this.contagem) this.contagem.textContent = `Mais recentes primeiro: ${this.mostradas} de ${total} medições.`;
    if (this.mais) this.mais.hidden = this.mostradas >= total;
  }
}

function mostrarEnsaio({ medicoes, novas, recomecou }, tabela) {
  const ultima = medicoes[medicoes.length - 1];
  document.querySelector("#ind-ar").textContent = medida(ultima?.pressao_ar_kpa);
  document.querySelector("#ind-agua").textContent = medida(ultima?.pressao_coluna_agua_kpa);
  document.querySelector("#ind-quantidade").textContent = medicoes.length;
  tabela.atualizar(medicoes, novas, recomecou);
  if (!recomecou && !novas.length) return; // sem dados novos, nada é redesenhado
  desenhar(document.querySelector("#grafico-ar"),
    [{ pontos: pontos(medicoes, "pressao_ar_kpa"), classe: "ar" }], "tempo (s) · pressão do ar (kPa)");
  desenhar(document.querySelector("#grafico-agua"),
    [{ pontos: pontos(medicoes, "pressao_coluna_agua_kpa"), classe: "agua" }],
    "tempo (s) · pressão da coluna d’água (kPa)");
}

export function iniciarPaginaIndividual() {
  const principal = document.querySelector("#principal");
  const { infiltrometro, ensaio, origem } = principal.dataset;
  const legado = principal.dataset.legado === "sim";
  const aviso = document.querySelector("#aviso");
  const series = new Series();
  const tabela = ensaio ? new TabelaDeMedicoes(legado) : null;
  const manual = document.querySelector(".atualizar-manual");
  let completo = false; // ensaio encerrado já carregado

  async function atualizar(forcar = false) {
    const { infiltrometros } = await pedir(comOrigem("/api/infiltrometros", origem));
    atualizarCartoes('.unidade[data-id', infiltrometros, "infiltrometro_id");
    const unidade = infiltrometros.find((u) => u.infiltrometro_id === infiltrometro);
    if (unidade) mostrarEstado(unidade);
    // Só desenha o que pertence a este equipamento e a este ensaio, depois de juntar as fatias.
    let falta = Boolean(ensaio) && (!completo || forcar);
    let ultimo = null;
    const novas = [];
    let recomecou = false;
    while (falta) {
      const dados = await series.ensaio(ensaio);
      falta = dados.falta;
      if (dados.id !== ensaio || dados.infiltrometro_id !== infiltrometro) return;
      if (dados.recomecou) novas.length = 0;
      recomecou ||= dados.recomecou;
      novas.push(...dados.novas);
      ultimo = dados;
    }
    if (ultimo) {
      mostrarEnsaio({ medicoes: ultimo.medicoes, novas, recomecou }, tabela);
      completo = Boolean(ultimo.encerrado);
      if (manual) manual.hidden = !completo;
    }
    const ativo = unidade?.ensaio_ativo;
    document.querySelector("#novo-ensaio").hidden = !ativo || ativo.id === ensaio;
    aviso.textContent = "";
  }

  const falhou = (erro) => {
    aviso.textContent = "⚠ Sem conexão com o servidor. Tentando de novo… (" + erro.message + ")";
  };
  document.querySelector("#ensaio-atualizar")?.addEventListener("click", () => atualizar(true).catch(falhou));
  repetir(() => atualizar(), INTERVALO_MS, falhou);
}
