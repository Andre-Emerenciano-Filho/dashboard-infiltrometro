(() => {
  const chave = "infiltrometro-tema";
  let tema = window.matchMedia("(prefers-color-scheme: dark)").matches ? "escuro" : "claro";
  try {
    const salvo = localStorage.getItem(chave);
    if (salvo === "escuro" || salvo === "claro") tema = salvo;
  } catch {
    // A preferência continua disponível nesta página com armazenamento bloqueado.
  }
  document.documentElement.dataset.tema = tema;
  document.addEventListener("DOMContentLoaded", () => {
    const botao = document.querySelector(".tema");
    botao.setAttribute("aria-pressed", String(tema === "escuro"));
    botao.addEventListener("click", () => {
      tema = tema === "escuro" ? "claro" : "escuro";
      document.documentElement.dataset.tema = tema;
      botao.setAttribute("aria-pressed", String(tema === "escuro"));
      try {
        localStorage.setItem(chave, tema);
      } catch {
        // A troca de tema também funciona sem persistência.
      }
    });
  });
})();
