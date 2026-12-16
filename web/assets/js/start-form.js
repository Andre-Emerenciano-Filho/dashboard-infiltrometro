// Início de um ensaio sem sair da página em caso de erro (C04): um envio por vez,
// mensagem junto ao botão (nunca o JSON cru) e a seleção preservada após um 409.
// Configuração manual: a ocupação é a da ESP escolhida, não a da primeira.
function vigiarEspOcupada(form) {
  const ocupadas = form.dataset.ocupadas?.split(" ") ?? [];
  const esp = form.querySelector("select[name=gateway]");
  if (!esp) return;
  const conferir = () => {
    const ocupada = ocupadas.includes(esp.value);
    const aviso = form.querySelector("#esp-ocupada");
    aviso.hidden = !ocupada;
    aviso.querySelector("span").textContent = esp.value;
    form.querySelector("button[type=submit]").disabled = ocupada;
  };
  esp.addEventListener("change", conferir);
  conferir();
}

export function iniciarFormularios() {
  for (const form of document.querySelectorAll("form.form-novo")) {
    const botao = form.querySelector("button[type=submit]");
    const aviso = form.querySelector("#novo-aviso");
    let enviando = false;
    vigiarEspOcupada(form);
    form.addEventListener("submit", async (evento) => {
      evento.preventDefault();
      if (enviando) return; // duplo clique
      enviando = true;
      form.dataset.enviando = "sim"; // a atualização da ESP não reabilita o botão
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
        delete form.dataset.enviando;
      }
    });
  }
}
