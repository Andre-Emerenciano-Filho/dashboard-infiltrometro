// Séries acumuladas no navegador: cada ensaio guarda o cursor de chegada e só pede o que é novo.
// Servidor reiniciado não afeta o cursor; se ele não conferir com o arquivo, a série recomeça.
import { pedir } from "./api.js";

const LIMITE = 1000; // recorte inicial e tamanho de cada fatia

export class Series {
  #porEnsaio = new Map();

  limpar() {
    this.#porEnsaio.clear();
  }

  #juntar(id, parte) {
    const serie = this.#porEnsaio.get(id);
    const nova = !serie || parte.reiniciar;
    const medicoes = nova ? parte.medicoes : serie.medicoes;
    if (!nova) medicoes.push(...parte.medicoes);
    this.#porEnsaio.set(id, { medicoes, cursor: parte.cursor });
    return { medicoes, novas: parte.medicoes, recomecou: nova, falta: medicoes.length < parte.total };
  }

  async ensaio(id) {
    const cursor = this.#porEnsaio.get(id)?.cursor;
    const query = new URLSearchParams({ limite: LIMITE, ...(cursor && { desde: cursor }) });
    const dados = await pedir(`/api/ensaios/${id}/medicoes?${query}`);
    return { ...dados, ...this.#juntar(id, dados) };
  }

  async campanha(id) {
    const query = new URLSearchParams({ limite: LIMITE });
    for (const [ensaio, { cursor }] of this.#porEnsaio) query.append("desde", `${ensaio}:${cursor}`);
    const dados = await pedir(`/api/campanhas/${id}/medicoes?${query}`);
    const ensaios = dados.ensaios.map((e) => ({ ...e, ...this.#juntar(e.ensaio_id, e) }));
    return { ...dados, ensaios, falta: ensaios.some((e) => e.falta),
      mudou: ensaios.some((e) => e.novas.length || e.recomecou) };
  }
}
