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

// Controle de ensaios: encerra de uma vez os ensaios ativos de um gateway (ESP).
for (const botao of document.querySelectorAll(".encerrar-gateway")) {
  botao.addEventListener("click", async () => {
    botao.disabled = true;
    aviso.textContent = "Encerrando…";
    try {
      const rota = "/api/gateways/" + encodeURIComponent(botao.dataset.gateway) + "/encerrar";
      const resposta = await fetch(rota, { method: "POST" });
      const dados = await resposta.json();
      if (!resposta.ok) throw new Error(dados.erro || "Falha ao encerrar.");
      window.location.assign("/painel#controle");
      window.location.reload();
    } catch (erro) {
      aviso.textContent = "Confira o servidor. " + erro.message;
      botao.disabled = false;
    }
  });
}

document.querySelector("#encerrar")?.addEventListener("click", (evento) => {
  enviar(evento.currentTarget, "/api/ensaios/" + controle.dataset.id + "/encerrar");
});

function situacao(item) {
  return item.online ? "Online" : item.ultima_leitura ? "Offline" : "Sem leituras";
}

// Lista de infiltrômetros e gateways: atualiza o estado online/offline sem recarregar a página.
const listaUnidades = document.querySelector("#infiltrometros .unidades");
const listaGateways = document.querySelector("#infiltrometros .gateways");
if (listaUnidades) {
  setInterval(async () => {
    try {
      const gateways = await fetch("/api/gateways");
      if (gateways.ok && listaGateways) {
        for (const g of (await gateways.json()).gateways) {
          const cartao = listaGateways.querySelector(`.gateway[data-gateway="${CSS.escape(g.gateway_id)}"]`);
          if (!cartao) continue;
          cartao.classList.toggle("online", g.online);
          cartao.querySelector(".texto-situacao").textContent = situacao(g);
        }
      }
      const resposta = await fetch("/api/infiltrometros");
      if (!resposta.ok) return;
      for (const u of (await resposta.json()).infiltrometros) {
        const cartao = listaUnidades.querySelector(`.unidade[data-id="${CSS.escape(u.infiltrometro_id)}"]`);
        if (!cartao) continue;
        cartao.classList.toggle("online", u.online);
        cartao.querySelector(".texto-situacao").textContent = situacao(u);
      }
    } catch {
      // Servidor fora do ar: mantém o último estado exibido.
    }
  }, 5000);
}
