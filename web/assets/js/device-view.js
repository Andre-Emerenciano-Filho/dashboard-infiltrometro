// Página de um infiltrômetro: só as leituras do ensaio selecionado nesta página.
import { pedir, repetir } from "./api.js";
import { desenhar, pontos } from "./chart.js";
import { atualizarCartoes, linhaDeTabela, situacao, texto } from "./format.js";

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

function mostrarEnsaio(medicoes, legado) {
  const ultima = medicoes[medicoes.length - 1];
  document.querySelector("#ind-ar").textContent = texto(ultima?.pressao_ar_kpa);
  document.querySelector("#ind-agua").textContent = texto(ultima?.pressao_coluna_agua_kpa);
  document.querySelector("#ind-quantidade").textContent = medicoes.length;
  if (medicoes.length) {
    document.querySelector("#corpo-medicoes").replaceChildren(...medicoes.map((m) => linhaDeTabela([
      m.sequencia, m.tempo_ms, m.pressao_ar_kpa, m.pressao_coluna_agua_kpa, m.recebido_em,
      ...(legado ? [m.nivel_mm] : [])])));
  }
  desenhar(document.querySelector("#grafico-ar"),
    [{ pontos: pontos(medicoes, "pressao_ar_kpa"), classe: "ar" }], "tempo (s) · pressão do ar (kPa)");
  desenhar(document.querySelector("#grafico-agua"),
    [{ pontos: pontos(medicoes, "pressao_coluna_agua_kpa"), classe: "agua" }],
    "tempo (s) · pressão da coluna d’água (kPa)");
}

export function iniciarPaginaIndividual() {
  const principal = document.querySelector("#principal");
  const { infiltrometro, ensaio } = principal.dataset;
  const legado = principal.dataset.legado === "sim";
  const aviso = document.querySelector("#aviso");

  async function atualizar() {
    const [{ infiltrometros }, dados] = await Promise.all([
      pedir("/api/infiltrometros"),
      ensaio ? pedir(`/api/ensaios/${ensaio}/medicoes`) : null,
    ]);
    atualizarCartoes('.unidade[data-id', infiltrometros, "infiltrometro_id");
    const unidade = infiltrometros.find((u) => u.infiltrometro_id === infiltrometro);
    if (unidade) mostrarEstado(unidade);
    // Só desenha o que pertence a este equipamento e a este ensaio.
    if (dados && dados.id === ensaio && dados.infiltrometro_id === infiltrometro) mostrarEnsaio(dados.medicoes, legado);
    const ativo = unidade?.ensaio_ativo;
    document.querySelector("#novo-ensaio").hidden = !ativo || ativo.id === ensaio;
    aviso.textContent = "";
  }

  repetir(atualizar, INTERVALO_MS, (erro) => {
    aviso.textContent = "Sem conexão com o servidor. Tentando de novo… (" + erro.message + ")";
  });
}
