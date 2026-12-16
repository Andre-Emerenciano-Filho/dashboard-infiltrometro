// Exibição sem transformar valores: o número aparece como veio do servidor.
export function texto(valor) {
  return valor === null || valor === undefined || valor === "" ? "—" : String(valor);
}

// Valor medido: texto onde deveria haver número é ilegível no arquivo, e não vira zero (B04).
export function medida(valor) {
  return typeof valor === "string" && valor !== "" ? `⚠ ilegível: ${valor}` : texto(valor);
}

export function situacao(item) {
  return item.online ? "Online" : item.ultima_leitura ? "Offline" : "Sem leituras";
}

export function linhaDeTabela(valores) {
  const tr = document.createElement("tr");
  for (const valor of valores) {
    const td = document.createElement("td");
    if (valor instanceof Node) td.append(valor);
    else td.textContent = texto(valor);
    tr.append(td);
  }
  return tr;
}

export function atualizarCartoes(seletor, itens, chave) {
  for (const item of itens) {
    const cartao = document.querySelector(`${seletor}="${CSS.escape(item[chave])}"]`);
    if (!cartao) continue;
    cartao.classList.toggle("online", item.online);
    cartao.querySelector(".texto-situacao").textContent = situacao(item);
    const ultima = cartao.querySelector(".ultima-comunicacao span");
    if (ultima) ultima.textContent = item.ultima_leitura?.slice(0, 19).replace("T", " ") ?? "nenhuma";
  }
}
