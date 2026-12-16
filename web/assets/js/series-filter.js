// Escolha das séries visíveis nos gráficos. Só muda o desenho: tabela, dados e CSVs ficam inteiros.
export class SeriesFilter {
  #ocultas = new Set();
  #ids = [];
  #chave = null;

  constructor(caixa, aoMudar) {
    this.caixa = caixa;
    this.opcoes = caixa.querySelector(".series-opcoes");
    this.aoMudar = aoMudar;
    caixa.querySelector("#series-todas").addEventListener("click", () => this.#marcar(false));
    caixa.querySelector("#series-nenhuma").addEventListener("click", () => this.#marcar(true));
    this.opcoes.addEventListener("change", ({ target }) => {
      if (target.checked) this.#ocultas.delete(target.value);
      else this.#ocultas.add(target.value);
      this.#guardar();
      this.aoMudar();
    });
  }

  visivel(id) {
    return !this.#ocultas.has(id);
  }

  // Refaz as opções só quando os participantes mudam, para não tirar o foco a cada atualização.
  atualizar(ids, marcador) {
    if (ids.join() === this.#ids.join()) return;
    this.#ids = ids;
    this.caixa.hidden = ids.length < 2;
    this.opcoes.replaceChildren(...ids.map((id, indice) => {
      const rotulo = document.createElement("label");
      const caixa = document.createElement("input");
      caixa.type = "checkbox";
      caixa.value = id;
      caixa.checked = this.visivel(id);
      rotulo.append(caixa, marcador(indice), id);
      return rotulo;
    }));
  }

  // Outra campanha: vale a escolha feita para ela nesta aba (sobrevive à recarga do fim da coleta).
  trocar(campanha) {
    this.#chave = `series-ocultas:${campanha}`;
    this.#ids = [];
    let guardadas = [];
    try {
      guardadas = JSON.parse(sessionStorage.getItem(this.#chave) ?? "[]");
    } catch {
      // Armazenamento bloqueado: a escolha vale só até a página recarregar.
    }
    this.#ocultas = new Set(guardadas);
  }

  #guardar() {
    try {
      sessionStorage.setItem(this.#chave, JSON.stringify([...this.#ocultas]));
    } catch {
      // Ver acima.
    }
  }

  #marcar(ocultar) {
    this.#ocultas = new Set(ocultar ? this.#ids : []);
    for (const caixa of this.opcoes.querySelectorAll("input")) caixa.checked = !ocultar;
    this.#guardar();
    this.aoMudar();
  }
}
