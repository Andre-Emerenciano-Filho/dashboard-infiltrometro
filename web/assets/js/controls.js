// Controles: encerrar uma coleta (com confirmação), um ensaio ou os ensaios anteriores às campanhas.
import { pedir } from "./api.js";

async function executar(botao, rotas, destino, aviso = document.querySelector("#aviso")) {
  botao.disabled = true;
  if (aviso) aviso.textContent = "Encerrando…";
  let feitos = 0;
  try {
    let resposta;
    for (const rota of [rotas].flat()) {
      resposta = await pedir(rota, { method: "POST" });
      feitos += 1;
    }
    if (resposta?.ja_encerrada && aviso) aviso.textContent = "Esta coleta já estava encerrada; nenhuma outra foi afetada.";
    window.location.assign(destino);
    if (destino.startsWith(window.location.pathname + "#")) window.location.reload();
  } catch (erro) {
    const feito = feitos ? `Só ${feitos} ensaio${feitos === 1 ? " foi encerrado" : "s foram encerrados"}.`
      : "Nada foi encerrado.";
    if (aviso) aviso.textContent = `⚠ ${feito} Confira o servidor e tente de novo. ${erro.message}`;
    botao.disabled = false;
  }
}

// O diálogo nativo prende o foco enquanto aberto e o devolve ao botão ao fechar.
function confirmar(botao) {
  const dialogo = document.querySelector("#confirmar-encerramento");
  const { ensaios, gateway, nome, simulacao } = botao.dataset;
  const n = Number(ensaios);
  dialogo.querySelector("#confirmar-texto").textContent =
    `${nome}: ${n} ensaio${n === 1 ? "" : "s"} ativo${n === 1 ? "" : "s"}`
    + `${gateway ? ` da ${gateway}` : ""} ser${n === 1 ? "á" : "ão"} encerrado${n === 1 ? "" : "s"}`
    + `${simulacao ? " e a simulação em andamento será interrompida" : ""}. `
    + "Só esta coleta é afetada; os dados gravados continuam disponíveis.";
  return new Promise((resolver) => {
    dialogo.addEventListener("close", () => resolver(dialogo.returnValue === "confirmar"), { once: true });
    dialogo.returnValue = "";
    dialogo.showModal();
  });
}

export function iniciarControles() {
  for (const botao of document.querySelectorAll(".encerrar-campanha")) {
    botao.addEventListener("click", async () => {
      if (!(await confirmar(botao))) return;
      const id = botao.dataset.campanha;
      executar(botao, `/api/campanhas/${id}/encerrar`, `/painel/campanhas/${id}`);
    });
  }
  // Só os ensaios listados no botão: uma aba antiga não pode encerrar uma coleta aberta depois.
  for (const botao of document.querySelectorAll(".encerrar-antigos")) {
    botao.addEventListener("click", () => executar(botao,
      botao.dataset.ensaios.split(" ").map((id) => `/api/ensaios/${id}/encerrar`),
      window.location.pathname + "#controle"));
  }
  const um = document.querySelector("#encerrar");
  um?.addEventListener("click", () => {
    const id = document.querySelector("#controle").dataset.id;
    executar(um, "/api/ensaios/" + id + "/encerrar", "/painel/" + id);
  });
}
