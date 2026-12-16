// Início de um ensaio sem sair da página em caso de erro (C04): um envio por vez,
// mensagem junto ao botão (nunca o JSON cru) e a seleção preservada após um 409.
export function iniciarFormularios() {
  for (const form of document.querySelectorAll("form.form-novo")) {
    const botao = form.querySelector("button[type=submit]");
    const aviso = form.querySelector("#novo-aviso");
    let enviando = false;
    form.addEventListener("submit", async (evento) => {
      evento.preventDefault();
      if (enviando) return; // duplo clique
      enviando = true;
      const original = botao.innerHTML;
      botao.disabled = true;
      botao.textContent = "Iniciando…";
      aviso.textContent = "";
      try {
        const resposta = await fetch(form.action, { method: "POST", body: new URLSearchParams(new FormData(form)) });
        if (resposta.redirected) {
          // O início já foi gravado (303); mesmo que a página seguinte falhe, não é "Não iniciado".
          window.location.assign(resposta.url);
          return;
        }
        let corpo = null;
        try {
          corpo = await resposta.json();
        } catch {
          // Sem JSON: a mensagem genérica abaixo basta.
        }
        throw new Error(corpo?.erro || `Resposta ${resposta.status} do servidor.`);
      } catch (erro) {
        aviso.textContent = "⚠ Não iniciado. " + erro.message;
        botao.innerHTML = original;
        botao.disabled = false;
        enviando = false;
      }
    });
  }
}
