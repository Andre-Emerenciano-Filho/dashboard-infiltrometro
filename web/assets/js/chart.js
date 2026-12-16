// Gráfico de linhas em SVG local, sem bibliotecas. Só une os pontos recebidos:
// não suaviza, não interpola e não reamostra.
const SVG = "http://www.w3.org/2000/svg";
const CORES = 8;

export function classeDeCor(indice) {
  return `c${indice % CORES}`;
}

export function pontos(medicoes, campo) {
  return medicoes.filter((m) => Number.isFinite(m[campo]) && Number.isFinite(m.tempo_ms))
    .map((m) => [m.tempo_ms / 1000, m[campo]])
    .sort((a, b) => a[0] - b[0]);
}

function elemento(nome, atributos = {}, conteudo) {
  const el = document.createElementNS(SVG, nome);
  for (const [chave, valor] of Object.entries(atributos)) el.setAttribute(chave, valor);
  if (conteudo !== undefined) el.textContent = conteudo;
  return el;
}

function limites(valores, comFolga) {
  let min = Infinity;
  let max = -Infinity;
  for (const v of valores) {
    if (v < min) min = v;
    if (v > max) max = v;
  }
  if (min === max) { min -= 1; max += 1; }
  const folga = comFolga ? (max - min) * 0.08 : 0;
  return [min - folga, max + folga];
}

// series: [{ pontos: [[x, y]], classe }]
export function desenhar(svg, series, rotuloX, vazio = "Sem leituras para desenhar") {
  const L = 640, A = 220, m = { esq: 62, dir: 20, topo: 12, base: 34 };
  svg.setAttribute("viewBox", `0 0 ${L} ${A}`);
  svg.replaceChildren();
  const todos = series.flatMap((s) => s.pontos);
  if (!todos.length) {
    svg.append(elemento("text", { x: L / 2, y: A / 2, "text-anchor": "middle", class: "vazio-grafico" },
      vazio));
    return;
  }
  const [x0, x1] = limites(todos.map((p) => p[0]), false);
  const [y0, y1] = limites(todos.map((p) => p[1]), true);
  const px = (x) => m.esq + ((x - x0) / (x1 - x0)) * (L - m.esq - m.dir);
  const py = (y) => A - m.base - ((y - y0) / (y1 - y0)) * (A - m.topo - m.base);
  const grade = elemento("g", { class: "grade-grafico" });
  for (let i = 0; i <= 4; i++) {
    const y = m.topo + (i / 4) * (A - m.topo - m.base);
    const valor = y1 - (i / 4) * (y1 - y0);
    grade.append(elemento("line", { x1: m.esq, x2: L - m.dir, y1: y, y2: y }));
    grade.append(elemento("text", { x: m.esq - 6, y: y + 4, "text-anchor": "end" },
      valor.toFixed(Math.abs(y1 - y0) < 5 ? 2 : 1)));
    const x = x0 + (i / 4) * (x1 - x0);
    grade.append(elemento("text", { x: px(x), y: A - m.base + 16, "text-anchor": "middle" }, x.toFixed(x1 - x0 < 1 ? 3 : 1)));
  }
  grade.append(elemento("text", { x: L - m.dir, y: A - 2, "text-anchor": "end" }, rotuloX));
  svg.append(grade);
  for (const s of series) {
    if (!s.pontos.length) continue;
    const d = s.pontos.map((p, i) => `${i ? "L" : "M"}${px(p[0]).toFixed(1)},${py(p[1]).toFixed(1)}`).join("");
    svg.append(elemento("path", { d, class: `linha ${s.classe}` }));
    if (s.pontos.length <= 60) {
      for (const p of s.pontos) {
        svg.append(elemento("circle", { cx: px(p[0]), cy: py(p[1]), r: 2.6, class: `ponto ${s.classe}` }));
      }
    }
  }
}
