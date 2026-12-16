// Controle de ensaios: encerra um ensaio ou todos os de um gateway.
import { pedir } from "./api.js";

async function executar(botao, rota, destino) {
  const aviso = document.querySelector("#aviso");
  botao.disabled = true;
  aviso.textContent = "Encerrando…";
  try {
    await pedir(rota, { method: "POST" });
    window.location.assign(destino);
    window.location.reload();
  } catch (erro) {
    aviso.textContent = "⚠ Confira o servidor. " + erro.message;
    botao.disabled = false;
  }
}

export function iniciarControles() {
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
