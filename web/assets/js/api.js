// Acesso à API local. Toda falha vira Error com a mensagem do servidor.
export async function pedir(rota, opcoes = {}) {
  const resposta = await fetch(rota, opcoes);
  let corpo = null;
  try {
    corpo = await resposta.json();
  } catch {
    // Resposta sem JSON: a mensagem abaixo basta.
  }
  if (!resposta.ok) throw new Error(corpo?.erro || `resposta ${resposta.status} do servidor`);
  return corpo;
}

// Acrescenta o filtro de origem do ambiente da página, quando houver.
export function comOrigem(rota, origem) {
  return origem ? `${rota}?origem=${origem}` : rota;
}

// Repete a tarefa sem sobrepor execuções: a próxima só é agendada quando a anterior termina.
// Uma tarefa que devolve ``false`` encerra a repetição (coleta encerrada).
export function repetir(tarefa, intervaloMs, aoFalhar) {
  const rodar = async () => {
    try {
      if (await tarefa() === false) return;
    } catch (erro) {
      aoFalhar(erro);
    }
    setTimeout(rodar, intervaloMs);
  };
  rodar();
}
