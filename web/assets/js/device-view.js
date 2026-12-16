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

// ``novas`` são acrescentadas ao fim; numa série recomeçada a tabela é refeita.
function mostrarEnsaio({ medicoes, novas, recomecou }, legado) {
  const ultima = medicoes[medicoes.length - 1];
  document.querySelector("#ind-ar").textContent = medida(ultima?.pressao_ar_kpa);
  document.querySelector("#ind-agua").textContent = medida(ultima?.pressao_coluna_agua_kpa);
  document.querySelector("#ind-quantidade").textContent = medicoes.length;
  const linhas = novas.map((m) => linhaDeTabela([
    m.sequencia, medida(m.tempo_ms), medida(m.pressao_ar_kpa), medida(m.pressao_coluna_agua_kpa), m.recebido_em,
    ...(legado ? [medida(m.nivel_mm)] : [])]));
  const corpo = document.querySelector("#corpo-medicoes");
  if (recomecou && medicoes.length) corpo.replaceChildren(...linhas);
  else corpo.append(...linhas);
  if (!recomecou && !novas.length) return;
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

  async function atualizar() {
    const { infiltrometros } = await pedir(comOrigem("/api/infiltrometros", origem));
    atualizarCartoes('.unidade[data-id', infiltrometros, "infiltrometro_id");
    const unidade = infiltrometros.find((u) => u.infiltrometro_id === infiltrometro);
    if (unidade) mostrarEstado(unidade);
    // Só desenha o que pertence a este equipamento e a este ensaio.
    let falta = Boolean(ensaio);
    while (falta) {
      const dados = await series.ensaio(ensaio);
      falta = dados.falta;
      if (dados.id === ensaio && dados.infiltrometro_id === infiltrometro) mostrarEnsaio(dados, legado);
    }
    const ativo = unidade?.ensaio_ativo;
    document.querySelector("#novo-ensaio").hidden = !ativo || ativo.id === ensaio;
    aviso.textContent = "";
  }

  repetir(atualizar, INTERVALO_MS, (erro) => {
    aviso.textContent = "⚠ Sem conexão com o servidor. Tentando de novo… (" + erro.message + ")";
  });
}
