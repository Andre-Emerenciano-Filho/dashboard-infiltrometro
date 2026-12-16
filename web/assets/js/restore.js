// "Voltar" pode restaurar a página como foi deixada (botão em "Iniciando…", coleta já encerrada
// ainda listada). Nesse caso ela é carregada de novo, com o estado atual do servidor.
window.addEventListener("pageshow", (evento) => {
  if (evento.persisted) window.location.reload();
});
