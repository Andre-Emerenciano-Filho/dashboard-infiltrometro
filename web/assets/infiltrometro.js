// Página de um infiltrômetro: atualiza estado, indicadores, tabela e gráficos
// a cada poucos segundos, sempre só com as leituras do ensaio selecionado.
const principal = document.querySelector("#principal");
const unidadeAtual = principal.dataset.infiltrometro;
const ensaioAtual = principal.dataset.ensaio;
const aviso = document.querySelector("#aviso");
const INTERVALO_MS = 3000;
const SVG = "http://www.w3.org/2000/svg";

function texto(valor, casas) {
  if (valor === null || valor === undefined || valor === "") return "—";
  return casas === undefined ? String(valor) : Number(valor).toFixed(casas);
}

function situacao(u) {
  return u.online ? "Online" : u.ultima_leitura ? "Offline" : "Sem leituras";
}

function atualizarUnidades(lista) {
  for (const u of lista) {
    const cartao = document.querySelector(`.unidade[data-id="${CSS.escape(u.infiltrometro_id)}"]`);
    if (cartao) {
      cartao.classList.toggle("online", u.online);
      cartao.querySelector(".texto-situacao").textContent = situacao(u);
    }
    if (u.infiltrometro_id !== unidadeAtual) continue;
    const estado = document.querySelector("#estado-unidade");
    estado.classList.toggle("desligado", !u.online);
    estado.querySelector("span").textContent = situacao(u);
    document.querySelector("#ind-recebido").textContent = u.ultima_leitura ? u.ultima_leitura.slice(11, 19) : "—";
    document.querySelector("#ind-limite").textContent = u.limite_s
      ? `offline após ${Math.round(u.limite_s)} s sem dados` : "";
  }
}

function elemento(nome, atributos = {}, conteudo) {
  const el = document.createElementNS(SVG, nome);
  for (const [chave, valor] of Object.entries(atributos)) el.setAttribute(chave, valor);
  if (conteudo !== undefined) el.textContent = conteudo;
  return el;
}

function escala(valores, comFolga = true) {
  let min = Math.min(...valores);
  let max = Math.max(...valores);
  if (min === max) { min -= 1; max += 1; }
  const folga = comFolga ? (max - min) * 0.08 : 0;
  return [min - folga, max + folga];
}

// Desenha linhas em SVG. Cada série tem pontos [x, y] e um eixo (esq ou dir).
function desenhar(svg, series, rotuloX) {
  const L = 640, A = 220, m = { esq: 56, dir: 20, topo: 12, base: 34 };
  svg.setAttribute("viewBox", `0 0 ${L} ${A}`);
  svg.replaceChildren();
  const pontos = series.flatMap((s) => s.pontos);
  if (!pontos.length) {
    svg.append(elemento("text", { x: L / 2, y: A / 2, "text-anchor": "middle", class: "vazio-grafico" },
      "Sem leituras para desenhar"));
    return;
  }
  const [x0, x1] = escala(pontos.map((p) => p[0]), false);
  const px = (x) => m.esq + ((x - x0) / (x1 - x0)) * (L - m.esq - m.dir);
  const eixos = {};
  for (const lado of ["esq", "dir"]) {
    const valores = series.filter((s) => s.eixo === lado).flatMap((s) => s.pontos.map((p) => p[1]));
    if (valores.length) eixos[lado] = escala(valores);
  }
  const py = (y, lado) => {
    const [y0, y1] = eixos[lado];
    return A - m.base - ((y - y0) / (y1 - y0)) * (A - m.topo - m.base);
  };
  const grade = elemento("g", { class: "grade-grafico" });
  for (let i = 0; i <= 4; i++) {
    const y = m.topo + (i / 4) * (A - m.topo - m.base);
    grade.append(elemento("line", { x1: m.esq, x2: L - m.dir, y1: y, y2: y }));
    for (const [lado, [y0, y1]] of Object.entries(eixos)) {
      const valor = y1 - (i / 4) * (y1 - y0);
      grade.append(elemento("text", {
        x: lado === "esq" ? m.esq - 6 : L - m.dir + 6, y: y + 4,
        "text-anchor": lado === "esq" ? "end" : "start",
      }, valor.toFixed(Math.abs(y1 - y0) < 5 ? 2 : 1)));
    }
  }
  for (let i = 0; i <= 4; i++) {
    const x = x0 + (i / 4) * (x1 - x0);
    grade.append(elemento("text", { x: px(x), y: A - m.base + 16, "text-anchor": "middle" }, x.toFixed(1)));
  }
  grade.append(elemento("text", { x: L - m.dir, y: A - 2, "text-anchor": "end" }, rotuloX));
  svg.append(grade);
  for (const s of series) {
    if (!s.pontos.length) continue;
    const d = s.pontos.map((p, i) => `${i ? "L" : "M"}${px(p[0]).toFixed(1)},${py(p[1], s.eixo).toFixed(1)}`).join("");
    svg.append(elemento("path", { d, class: `linha ${s.classe}` }));
    if (s.pontos.length <= 60) {
      for (const p of s.pontos) {
        svg.append(elemento("circle", { cx: px(p[0]), cy: py(p[1], s.eixo), r: 2.6, class: `ponto ${s.classe}` }));
      }
    }
  }
}

function serie(medicoes, campo) {
  return medicoes.filter((m) => m[campo] !== null && m.tempo_ms !== null).map((m) => [m.tempo_ms / 1000, m[campo]]);
}

function atualizarEnsaio(ensaio) {
  const medicoes = ensaio.medicoes;
  const ultima = medicoes[medicoes.length - 1];
  document.querySelector("#ind-nivel").textContent = ultima ? texto(ultima.nivel_mm) : "—";
  document.querySelector("#ind-pressoes").textContent = ultima
    ? `${texto(ultima.pressao_ar_kpa)} · ${texto(ultima.pressao_coluna_agua_kpa)}` : "—";
  document.querySelector("#ind-quantidade").textContent = medicoes.length;
  const corpo = document.querySelector("#corpo-medicoes");
  if (medicoes.length) {
    corpo.replaceChildren(...medicoes.map((m) => {
      const tr = document.createElement("tr");
      for (const v of [m.sequencia, m.tempo_ms, m.nivel_mm, m.pressao_ar_kpa, m.pressao_coluna_agua_kpa, m.recebido_em]) {
        const td = document.createElement("td");
        td.textContent = texto(v);
        tr.append(td);
      }
      return tr;
    }));
  }
  desenhar(document.querySelector("#grafico-nivel"),
    [{ pontos: serie(medicoes, "nivel_mm"), eixo: "esq", classe: "nivel" }], "tempo (s) · nível (mm)");
  desenhar(document.querySelector("#grafico-ar"),
    [{ pontos: serie(medicoes, "pressao_ar_kpa"), eixo: "esq", classe: "ar" }], "tempo (s) · pressão do ar (kPa)");
  desenhar(document.querySelector("#grafico-agua"),
    [{ pontos: serie(medicoes, "pressao_coluna_agua_kpa"), eixo: "esq", classe: "agua" }],
    "tempo (s) · pressão da coluna d’água (kPa)");
}

async function atualizar() {
  try {
    const pedidos = [fetch("/api/infiltrometros")];
    if (ensaioAtual) pedidos.push(fetch(`/api/ensaios/${ensaioAtual}/medicoes`));
    const respostas = await Promise.all(pedidos);
    if (respostas.some((r) => !r.ok)) throw new Error("resposta inesperada do servidor");
    const [unidades, ensaio] = await Promise.all(respostas.map((r) => r.json()));
    atualizarUnidades(unidades.infiltrometros);
    if (ensaio) atualizarEnsaio(ensaio);
    aviso.textContent = "";
  } catch (erro) {
    aviso.textContent = "Sem conexão com o servidor. Tentando de novo… (" + erro.message + ")";
  }
}

atualizar();
setInterval(atualizar, INTERVALO_MS);
