// Acompanhamento de uma coleta: cronômetro pelo relógio do servidor, estados e totais.
// Perda do servidor (aviso no topo) é distinta de um infiltrômetro sem comunicação (cartão).
import { pedir, repetir } from "./api.js";

const INTERVALO_MS = 3000;

function duracao(ms) {
  const s = Math.max(0, Math.floor(ms / 1000));
  return [Math.floor(s / 3600), Math.floor(s / 60) % 60, s % 60].map((n) => String(n).padStart(2, "0")).join(":");
}

function hora(iso) {
  return iso ? iso.slice(11, 19) : "—";
}

export function iniciarCampanha() {
  const principal = document.querySelector("#principal");
  const { campanha, ativa } = principal.dataset;
  if (!campanha) return;
  const relogio = document.querySelector("#cronometro");
  const inicio = Date.parse(relogio.dataset.inicio);
  const fim = relogio.dataset.fim ? Date.parse(relogio.dataset.fim) : null;
  let servidor = Date.parse(relogio.dataset.agora); // instante do servidor na última resposta
  let marca = performance.now();
  const tique = () => {
    relogio.textContent = duracao((fim ?? servidor + (performance.now() - marca)) - inicio);
  };
  tique();
  if (fim === null) setInterval(tique, 1000);

  const aviso = document.querySelector("#aviso-servidor");
  let ultimaResposta = new Date();

  async function atualizar() {
    const resumo = await pedir(`/api/campanhas/${campanha}`);
    servidor = Date.parse(resumo.agora);
    marca = performance.now();
    ultimaResposta = new Date();
    aviso.hidden = true;
    for (const p of resumo.participantes) {
      const cartao = document.querySelector(`.participante[data-ensaio="${p.ensaio_id}"]`);
      if (!cartao) {
        window.location.reload(); // outro início entrou nesta coleta: redesenha cartões e confirmação
        return;
      }
      cartao.dataset.estado = p.estado;
      cartao.querySelector(".estado-participante").textContent = p.estado;
      cartao.querySelector(".leituras").textContent = p.medicoes;
      cartao.querySelector(".plural").textContent = p.medicoes === 1 ? "" : "s";
    }
    const encerrar = document.querySelector(".encerrar-campanha"); // o diálogo conta os ativos de agora
    if (encerrar) encerrar.dataset.ensaios = resumo.participantes.filter((p) => !p.encerrado).length;
    const semLeituras = document.querySelector("#sem-leituras");
    if (semLeituras) semLeituras.hidden = resumo.totais.medicoes > 0;
    document.querySelector("#tot-medicoes").textContent = resumo.totais.medicoes;
    document.querySelector("#tot-comunicando").textContent = resumo.totais.comunicando;
    document.querySelector("#tot-ultima").textContent = hora(resumo.totais.ultima_leitura);
    if (ativa && !resumo.ativa) window.location.reload(); // término automático ou encerrada em outra tela
    return resumo.ativa;
  }

  const falhou = () => {
    aviso.hidden = false;
    aviso.textContent = `⚠ Sem conexão com o servidor desde ${ultimaResposta.toLocaleTimeString("pt-BR")}. `
      + "Os valores abaixo podem estar desatualizados; nada foi encerrado.";
  };
  document.querySelector("#visao-atualizar")?.addEventListener("click", () => atualizar().catch(falhou));
  repetir(atualizar, INTERVALO_MS, falhou);
}
