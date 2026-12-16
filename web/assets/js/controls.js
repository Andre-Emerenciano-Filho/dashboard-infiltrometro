// Controles: encerrar uma coleta (com confirmação), um ensaio ou os ensaios antigos de um gateway.
import { pedir } from "./api.js";

async function executar(botao, rota, destino, aviso = document.querySelector("#aviso")) {
  botao.disabled = true;
  if (aviso) aviso.textContent = "Encerrando…";
  try {
    const resposta = await pedir(rota, { method: "POST" });
    if (resposta?.ja_encerrada && aviso) aviso.textContent = "Esta coleta já estava encerrada; nenhuma outra foi afetada.";
    window.location.assign(destino);
    if (destino.startsWith(window.location.pathname + "#")) window.location.reload();
  } catch (erro) {
    if (aviso) aviso.textContent = "⚠ Nada foi encerrado. Confira o servidor e tente de novo. " + erro.message;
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
  for (const botao of document.querySelectorAll(".encerrar-gateway")) {
    botao.addEventListener("click", () => executar(botao,
      "/api/gateways/" + encodeURIComponent(botao.dataset.gateway) + "/encerrar",
      window.location.pathname + "#controle"));
  }
  const um = document.querySelector("#encerrar");
  um?.addEventListener("click", () => {
    const id = document.querySelector("#controle").dataset.id;
    executar(um, "/api/ensaios/" + id + "/encerrar", "/painel/" + id);
  });
}
