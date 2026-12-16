// Seleção dos infiltrômetros da ESP (C03): a quantidade é a dos cartões marcados.
// Sem edição, a sugestão acompanha os disponíveis; depois de editar, nada é marcado sozinho.
import { pedir } from "./api.js";

const ATUALIZAR_MS = 10000;

function cartao(item) {
  const li = document.createElement("li");
  const rotulo = document.createElement("label");
  rotulo.className = "escolha" + (item.selecionavel ? "" : " bloqueado");
  rotulo.dataset.id = item.infiltrometro_id;
  rotulo.dataset.presenca = item.presenca;
  const caixa = document.createElement("input");
  caixa.type = "checkbox";
  caixa.name = "infiltrometro";
  caixa.value = item.infiltrometro_id;
  caixa.disabled = !item.selecionavel;
  const id = document.createElement("strong");
  id.textContent = item.infiltrometro_id;
  const motivo = document.createElement("span");
  motivo.className = "motivo";
  motivo.textContent = item.selecionavel ? "Disponível" : item.motivo;
  rotulo.append(caixa, " ", id, " ", motivo);
  li.append(rotulo);
  return li;
}

export function iniciarSelecao() {
  const form = document.querySelector("#form-simulacao");
  const area = form?.querySelector("#selecao");
  if (!area) return;
  const gateway = form.querySelector("#gateway");
  const iniciar = form.querySelector("#iniciar");
  const ocupacao = form.querySelector("#ocupacao");
  const lista = area.querySelector(".cartoes-selecao");
  const aviso = area.querySelector("#selecao-aviso");
  let editada = false;
  let pedido = 0;
  let disponiveisAntes = new Set(caixas().filter((c) => !c.disabled).map((c) => c.value));
  const caidos = new Map(); // avisos valem até o operador mexer na seleção
  const novos = new Set();

  function esquecerAvisos() {
    caidos.clear();
    novos.clear();
    aviso.textContent = "";
  }

  function caixas() {
    return [...area.querySelectorAll("input[name=infiltrometro]")];
  }

  function contar() {
    const todas = caixas();
    const n = todas.filter((c) => c.checked).length;
    const contagem = form.querySelector("#contagem");
    if (!gateway.value) {
      contagem.textContent = "Escolha a ESP que vai repassar as leituras.";
      iniciar.disabled = true;
      return;
    }
    const forte = document.createElement("strong");
    forte.textContent = n;
    contagem.replaceChildren(forte, ` selecionado${n === 1 ? "" : "s"} de ${todas.length}`);
    area.querySelector("#sem-disponiveis").hidden = !gateway.value || todas.some((c) => !c.disabled);
    iniciar.disabled = n === 0 || Boolean(ocupacao.dataset.coleta) || Boolean(form.dataset.enviando);
  }

  // Uma coleta por ESP: a ocupação é a da ESP escolhida.
  function mostrarOcupacao(esp, campanha) {
    ocupacao.dataset.coleta = campanha?.nome ?? "";
    ocupacao.hidden = !campanha;
    if (!campanha) return;
    const link = document.createElement("a");
    link.href = `/painel/campanhas/${campanha.campanha_id}`;
    link.textContent = "Acompanhar";
    ocupacao.replaceChildren(`⚠ ${esp} ocupada pela coleta “${campanha.nome}”. `, link,
      " ou encerre antes de iniciar.");
  }

  // ``trocou``: outra ESP; a seleção anterior não vale para ela.
  function mostrar(itens, trocou) {
    const marcadosAntes = new Set(caixas().filter((c) => c.checked).map((c) => c.value));
    if (trocou) {
      editada = false;
      esquecerAvisos();
    }
    const focado = lista.contains(document.activeElement) ? document.activeElement.value : null;
    lista.replaceChildren(...itens.map((item) => {
      const li = cartao(item);
      const caixa = li.querySelector("input");
      const id = item.infiltrometro_id;
      if (!item.selecionavel) {
        if (!trocou && marcadosAntes.has(id)) caidos.set(id, item.motivo.toLowerCase());
        novos.delete(id);
      } else {
        caidos.delete(id); // voltou a ser selecionável
        if (!editada || trocou) {
          caixa.checked = true;
        } else {
          caixa.checked = marcadosAntes.has(id);
          if (!disponiveisAntes.has(id)) novos.add(id);
        }
      }
      return li;
    }));
    disponiveisAntes = new Set(itens.filter((i) => i.selecionavel).map((i) => i.infiltrometro_id));
    const partes = [];
    if (caidos.size) {
      const quais = [...caidos].map(([id, motivo]) => `${id} (${motivo})`).join(", ");
      partes.push(`⚠ ${quais} saiu da seleção. Revise antes de iniciar.`);
    }
    if (novos.size) partes.push(`${[...novos].join(", ")} ficou disponível; marque se quiser incluir.`);
    aviso.textContent = partes.join(" ");
    if (focado) caixas().find((c) => c.value === focado)?.focus();
    contar();
  }

  async function consultar(trocou = false) {
    const esp = gateway.value;
    if (!esp) return;
    const meu = ++pedido;
    const rota = `/api/gateways/${encodeURIComponent(esp)}`;
    const [dados, estado] = await Promise.all([pedir(`${rota}/disponibilidade?origem=simulado`),
      pedir(rota).catch(() => null)]); // sem resposta, a ocupação mostrada não muda
    if (meu !== pedido || esp !== gateway.value) return; // resposta atrasada de outra ESP
    if (estado) mostrarOcupacao(esp, estado.campanha_ativa);
    mostrar(dados.infiltrometros, trocou);
  }

  const falhou = (erro) => {
    aviso.textContent = "⚠ Não foi possível atualizar a ESP. " + erro.message;
  };
  area.addEventListener("change", (evento) => {
    if (evento.target.name === "infiltrometro") {
      editada = true;
      esquecerAvisos();
      contar();
    }
  });
  area.querySelector("#sel-disponiveis").addEventListener("click", () => {
    for (const c of caixas()) c.checked = !c.disabled;
    editada = false;
    esquecerAvisos();
    contar();
  });
  area.querySelector("#sel-limpar").addEventListener("click", () => {
    for (const c of caixas()) c.checked = false;
    editada = true;
    esquecerAvisos();
    contar();
  });
  area.querySelector("#sel-atualizar").addEventListener("click", () => consultar().catch(falhou));
  for (const link of form.querySelectorAll(".esps a.esp")) {
    link.addEventListener("click", (evento) => {
      evento.preventDefault();
      for (const outro of form.querySelectorAll(".esps a.esp")) outro.removeAttribute("aria-current");
      link.setAttribute("aria-current", "true");
      gateway.value = area.dataset.gateway = link.dataset.esp;
      area.querySelector(".acoes-selecao").hidden = false;
      lista.replaceChildren();
      mostrarOcupacao(link.dataset.esp, null);
      aviso.textContent = "Consultando a " + link.dataset.esp + "…";
      contar();
      history.replaceState(null, "", `?esp=${encodeURIComponent(link.dataset.esp)}#novo`);
      consultar(true).catch(falhou);
    });
  }
  contar();
  setInterval(() => {
    if (!document.hidden) consultar().catch(falhou);
  }, ATUALIZAR_MS);
}
