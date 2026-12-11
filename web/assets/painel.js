const controle = document.querySelector("#controle");
const aviso = document.querySelector("#aviso");

async function enviar(botao, rota, opcoes = {}) {
  botao.disabled = true;
  aviso.textContent = "Enviando…";
  try {
    const resposta = await fetch(rota, { method: "POST", ...opcoes });
    const dados = await resposta.json();
    if (!resposta.ok) throw new Error(dados.erro || "Falha ao registrar a operação.");
    window.location.assign("/painel/" + dados.ensaio_id);
  } catch (erro) {
    aviso.textContent = "Confira o servidor. " + erro.message;
    botao.disabled = false;
  }
}

document.querySelector("#config")?.addEventListener("submit", (evento) => {
  evento.preventDefault();
  enviar(evento.currentTarget.querySelector("button"), "/api/ensaios", {
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ nome: document.querySelector("#nome").value.trim() }),
  });
});

document.querySelector("#encerrar")?.addEventListener("click", (evento) => {
  enviar(evento.currentTarget, "/api/ensaios/" + controle.dataset.id + "/encerrar");
});
