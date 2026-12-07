/*
  app.js — Comportamento da versão web do Plano de Corte.

  Esta é a única parte escrita em JavaScript (a linguagem dos navegadores).
  O cálculo, o PDF e a leitura do CSV NÃO estão aqui: são os mesmos arquivos
  Python do programa de PC, executados no navegador pelo Pyodide.

  Ideia geral:
    1. Os dados ficam num objeto "estado" (perfis, peças, sobras...).
    2. Sempre que algo muda, as funções "desenhar..." refazem a parte da tela
       correspondente a partir do estado.
    3. Para calcular, o estado vira texto JSON e vai para o ponte.py.
*/

"use strict";   // modo "estrito": o JavaScript avisa mais erros

// ---------------------------------------------------------------------------
// Endereços dos arquivos externos (versões fixas, para nada mudar sozinho).
// ---------------------------------------------------------------------------
const URL_PYODIDE = "https://cdn.jsdelivr.net/npm/pyodide@314.0.8/";
// reportlab 4.4.10 (biblioteca do PDF), baixado direto do PyPI.
const URL_REPORTLAB =
  "https://files.pythonhosted.org/packages/8a/2e/e1798b8b248e1517e74c6cdf10dd6edd485044e7edf46b5f11ffcc5a0add/reportlab-4.4.10-py3-none-any.whl";
// Os arquivos Python do programa de PC, que ficam uma pasta acima (../).
const ARQUIVOS_PYTHON = ["../nesting.py", "../relatorio_pdf.py", "../importar_csv.py", "ponte.py"];

const BARRA_NOVA_PADRAO = "6000";   // decisão D4 da especificação

// Nome da "gaveta" onde os dados ficam guardados no navegador (ver salvar()).
// O ".v1" permite mudar o formato no futuro sem confundir com dados antigos.
const CHAVE_SALVAMENTO = "planoDeCorte.v1";

// ---------------------------------------------------------------------------
// Estado: todos os dados que o usuário digitou.
// ---------------------------------------------------------------------------
const estado = {
  perfis: [],          // lista de perfis (ver novoPerfil)
  selecionado: null,   // o perfil que está aberto
  contador: 0,         // para criar nomes "Perfil 1", "Perfil 2"...
};

let python = null;     // o Pyodide, quando terminar de carregar

// Atalho: document.getElementById("x") vira $("x").
const $ = (id) => document.getElementById(id);

// ===========================================================================
// Funções auxiliares
// ===========================================================================

/** Escreve 1500 como "1500" e 1250.5 como "1250,5" (igual ao formatar_mm do Python). */
function formatarMm(valor) {
  const arredondado = Math.round(valor * 1000) / 1000;
  return String(arredondado).replace(".", ",");
}

/**
 * Lê um número digitado, aceitando vírgula ou ponto.
 * Devolve o número, ou lança um erro com mensagem em português.
 */
function lerNumero(texto, descricao) {
  const limpo = String(texto).trim().replace(",", ".");
  if (limpo === "") throw new Error(`Preencha o campo: ${descricao}.`);
  // Number("12abc") dá NaN ("não é um número"); isFinite confere isso.
  const numero = Number(limpo);
  if (!Number.isFinite(numero)) throw new Error(`${descricao}: "${texto}" não é um número válido.`);
  return numero;
}

/**
 * Protege textos digitados pelo usuário antes de colocá-los no HTML.
 * Sem isso, um nome como "<b>Tubo" bagunçaria a página.
 */
function escapar(texto) {
  return String(texto)
    .replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;").replaceAll("'", "&#39;");
}

/** Igual ao normalizar_nome do Python (decisão D3): ignora maiúsculas e espaços nas pontas. */
function normalizarNome(nome) {
  return nome.trim().toLocaleLowerCase("pt-BR");
}

function acharPerfil(nome) {
  const alvo = normalizarNome(nome);
  return estado.perfis.find((p) => normalizarNome(p.nome) === alvo) || null;
}

// ===========================================================================
// Perfis
// ===========================================================================

function novoPerfil(nome) {
  if (!nome) {
    // Gera "Perfil N" pulando nomes que já existem.
    do { estado.contador += 1; nome = `Perfil ${estado.contador}`; } while (acharPerfil(nome));
  }
  const perfil = {
    nome: nome,
    barra: BARRA_NOVA_PADRAO,
    pecas: [],             // cada peça: { comp: 1200, qtd: 3 }
    sobras: [],            // comprimentos, ex.: [2300, 1800]
    resultado: null,       // preenchido ao calcular
    mensagem: "Clique em Calcular para ver o plano deste perfil.",
    editando: null,        // índice da peça em edição (ou null)
  };
  estado.perfis.push(perfil);
  return perfil;
}

function selecionar(perfil) {
  estado.selecionado = perfil;
  desenharLista();
  desenharPainel();
  salvar();
}

function excluirPerfil(perfil) {
  const temDados = perfil.pecas.length > 0 || perfil.sobras.length > 0;
  if (temDados && !confirm(`Excluir o perfil "${perfil.nome}" e todas as suas peças?`)) return;
  const indice = estado.perfis.indexOf(perfil);
  estado.perfis.splice(indice, 1);          // remove 1 item na posição "indice"
  if (estado.perfis.length === 0) {
    estado.contador = 0;
    novoPerfil();                           // sempre deixa pelo menos um perfil
  }
  selecionar(estado.perfis[Math.max(indice - 1, 0)]);
}

function resumoCurto(perfil) {
  const total = perfil.pecas.reduce((soma, p) => soma + p.qtd, 0);
  const medidas = new Set(perfil.pecas.map((p) => p.comp)).size;   // Set = sem repetidos
  return `${total} ${total === 1 ? "peça" : "peças"} · ${medidas} ${medidas === 1 ? "medida" : "medidas"}`;
}

/** Chamada sempre que peças, sobras ou barra mudam: o resultado antigo deixa de valer. */
function dadosMudaram(perfil) {
  perfil.resultado = null;
  perfil.mensagem = "Clique em Calcular para ver o plano deste perfil.";
  desenharLista();
  salvar();
}

// ===========================================================================
// Guardar os dados no aparelho
// ===========================================================================
//
// O "localStorage" é um pequeno espaço que cada site tem dentro do navegador.
// Ele guarda TEXTO e não se apaga ao fechar a página ou recarregar. Os dados
// ficam só neste aparelho e neste navegador: nada vai para a internet.
// Guardamos só o que o usuário digitou; o resultado é calculado de novo.

function salvar() {
  const dados = {
    projeto: $("projeto").value,
    kerf: $("kerf").value,
    perda: $("perda").value,
    contador: estado.contador,
    selecionado: estado.perfis.indexOf(estado.selecionado),
    perfis: estado.perfis.map((p) => ({
      nome: p.nome, barra: p.barra, pecas: p.pecas, sobras: p.sobras,
    })),
  };
  try {
    localStorage.setItem(CHAVE_SALVAMENTO, JSON.stringify(dados));
  } catch (erro) {
    // Pode falhar em modo anônimo ou sem espaço: o programa continua funcionando.
    console.warn("Não foi possível guardar os dados:", erro);
  }
}

/** Recupera os dados guardados. Devolve true se havia algo guardado. */
function recuperar() {
  let dados;
  try {
    dados = JSON.parse(localStorage.getItem(CHAVE_SALVAMENTO));
  } catch (erro) {
    return false;   // dados estragados: começa do zero
  }
  if (!dados || !Array.isArray(dados.perfis) || dados.perfis.length === 0) return false;

  $("projeto").value = dados.projeto || "";
  $("kerf").value = dados.kerf ?? "3";     // "??" = use "3" se não existir
  $("perda").value = dados.perda ?? "0";
  estado.contador = dados.contador || 0;
  for (const salvo of dados.perfis) {
    const perfil = novoPerfil(salvo.nome);
    perfil.barra = salvo.barra;
    perfil.pecas = salvo.pecas;
    perfil.sobras = salvo.sobras;
  }
  selecionar(estado.perfis[dados.selecionado] || estado.perfis[0]);
  return true;
}

/** Botão "Limpar tudo": apaga os dados guardados e começa um projeto novo. */
function limparTudo() {
  if (!confirm("Apagar todos os perfis, peças e sobras e começar um projeto novo?")) return;
  estado.perfis = [];
  estado.contador = 0;
  $("projeto").value = "";
  $("kerf").value = "3";
  $("perda").value = "0";
  selecionar(novoPerfil());   // selecionar() já guarda o estado vazio
}

// ===========================================================================
// Desenho da tela
// ===========================================================================

function desenharLista() {
  $("listaPerfis").innerHTML = estado.perfis.map((p, i) => `
    <button type="button" class="item-perfil ${p === estado.selecionado ? "selecionado" : ""}" data-indice="${i}">
      <strong>${escapar(p.nome)}</strong>
      <small>${resumoCurto(p)}</small>
    </button>`).join("");
}

function desenharPainel() {
  const p = estado.selecionado;
  $("painel").innerHTML = `
    <div class="linha-perfil">
      <label class="campo cresce"><span>Nome do perfil</span>
        <input id="nomePerfil" type="text" value="${escapar(p.nome)}"></label>
      <label class="campo campo-curto"><span>Barra nova (mm)</span>
        <input id="barraNova" type="text" inputmode="decimal" value="${escapar(p.barra)}"></label>
      <button id="botaoExcluir" class="botao discreto" type="button">Excluir perfil</button>
    </div>

    <div class="cartoes">
      <section class="cartao">
        <h2>Peças</h2>
        <div class="tabela-cab"><span>Comprimento (mm)</span><span>Qtd</span><span></span></div>
        <div id="tabelaPecas" class="tabela"></div>
        <!-- Um <form> faz o Enter (e o "Ir" do teclado do celular) adicionar. -->
        <form id="formPeca" class="entrada" autocomplete="off">
          <input id="comprimento" type="text" inputmode="decimal" placeholder="Comprimento">
          <input id="quantidade" class="qtd" type="text" inputmode="numeric" placeholder="Qtd">
          <button id="botaoAdicionarPeca" class="botao contorno" type="submit">Adicionar</button>
        </form>
        <div id="dicaEdicao" class="dica-edicao" hidden>
          Editando a peça destacada. <button id="cancelarEdicao" type="button">Cancelar</button>
        </div>
      </section>

      <section class="cartao">
        <h2>Sobras disponíveis</h2>
        <p class="subtitulo">Usadas antes das barras novas. Pode digitar várias: 1500; 800</p>
        <div id="chipsSobras" class="chips"></div>
        <form id="formSobra" class="entrada" autocomplete="off">
          <input id="sobra" type="text" inputmode="decimal" placeholder="Comprimento da sobra">
          <button class="botao contorno" type="submit">Adicionar</button>
        </form>
      </section>
    </div>

    <section class="cartao">
      <div class="resultado-topo"><h2>Resultado</h2><div id="resumo" class="resumo"></div></div>
      <div id="resultado"></div>
    </section>`;

  desenharPecas();
  desenharSobras();
  desenharResultado();
  ligarEventosDoPainel();
}

function desenharPecas() {
  const p = estado.selecionado;
  $("tabelaPecas").innerHTML = p.pecas.length === 0
    ? `<div class="vazio">Nenhuma peça. Digite o comprimento e a quantidade abaixo.</div>`
    : p.pecas.map((peca, i) => `
        <div class="linha-peca ${i === p.editando ? "editando" : ""}" data-indice="${i}">
          <span>${formatarMm(peca.comp)}</span><span>${peca.qtd}</span>
          <button class="x" type="button" data-remover="${i}" title="Remover">×</button>
        </div>`).join("");
}

function desenharSobras() {
  const p = estado.selecionado;
  $("chipsSobras").innerHTML = p.sobras.length === 0
    ? `<div class="vazio">Nenhuma sobra.</div>`
    : p.sobras.map((s, i) => `
        <span class="chip">${formatarMm(s)} mm
          <button class="x" type="button" data-remover="${i}" title="Remover">×</button></span>`).join("");
}

function desenharResultado() {
  const p = estado.selecionado;
  const r = p.resultado;
  if (!r) {
    $("resumo").innerHTML = "";
    $("resultado").innerHTML = `<div class="vazio">${escapar(p.mensagem)}</div>`;
    return;
  }

  $("resumo").innerHTML = `
    <span><b>${r.barras_novas}</b> barras novas</span>
    <span><b>${r.sobras_usadas}</b> sobras usadas</span>
    <span>Aproveitamento <b class="verde">${r.aproveitamento.toFixed(1).replace(".", ",")}%</b></span>`;

  // A maior barra ocupa 100% da largura; as outras ficam proporcionais.
  const maior = Math.max(...r.barras.map((b) => b.comprimento), 1);
  let numeroNova = 0;
  const linhas = r.barras.map((b) => {
    const titulo = b.nova ? `Barra ${++numeroNova}` : "Sobra";
    // Cada parte tem largura em % do comprimento DESTA barra.
    const pct = (mm) => (mm / b.comprimento) * 100;
    // b.kerfs[i] é o kerf da peça i (a última pode ter 0, se terminar no fim).
    const pecas = b.pecas.map((mm, i) =>
      `<div class="parte-peca" style="width:${pct(mm + b.kerfs[i])}%" title="${formatarMm(mm)} mm"><span>${formatarMm(mm)}</span></div>`
    ).join("");
    const sobra = b.sobra_final > 0 ? `<div class="parte-sobra" style="width:${pct(b.sobra_final)}%"></div>` : "";
    const perda = b.perda_fim > 0
      ? `<div class="parte-perda" style="width:${pct(Math.min(b.perda_fim, b.comprimento))}%"><span>perda</span></div>` : "";
    return `
      <div class="barra-linha">
        <div class="barra-titulo"><b>${titulo}</b> · ${formatarMm(b.comprimento)}</div>
        <div class="barra-area">
          <div class="barra-desenho" style="width:${(b.comprimento / maior) * 100}%">${pecas}${sobra}${perda}</div>
        </div>
        <div class="barra-sobra">sobra ${formatarMm(Math.round(b.sobra_final * 10) / 10)}</div>
      </div>`;
  }).join("");

  const erros = r.erros.map((m) => `<p class="erro-peca">Atenção: ${escapar(m)}</p>`).join("");
  $("resultado").innerHTML = (linhas || `<div class="vazio">Nenhuma barra usada.</div>`) + erros;
  esconderTextosQueNaoCabem();
}

/** Se a medida não cabe dentro da peça desenhada, esconde o texto (fica no "title"). */
function esconderTextosQueNaoCabem() {
  document.querySelectorAll(".barra-desenho span").forEach((texto) => {
    texto.style.visibility = "visible";
    if (texto.offsetWidth + 4 > texto.parentElement.clientWidth) texto.style.visibility = "hidden";
  });
}

// ===========================================================================
// Eventos (cliques e digitação)
// ===========================================================================

function ligarEventosDoPainel() {
  const p = estado.selecionado;

  // Nome do perfil: "change" acontece ao sair do campo ou apertar Enter.
  $("nomePerfil").addEventListener("change", (evento) => {
    const novo = evento.target.value.trim();
    const outro = acharPerfil(novo);
    let problema = null;
    if (novo === "") problema = "O nome do perfil não pode ficar vazio.";
    else if (outro && outro !== p) problema = `Já existe um perfil chamado "${outro.nome}".`;
    if (problema) {
      evento.target.value = p.nome;   // volta o nome antigo
      alert(problema);
      return;
    }
    p.nome = novo;
    desenharLista();
    salvar();
  });

  // Barra nova: cada tecla invalida o resultado (sem redesenhar o campo).
  $("barraNova").addEventListener("input", (evento) => {
    p.barra = evento.target.value;
    dadosMudaram(p);
    desenharResultado();
  });

  $("botaoExcluir").addEventListener("click", () => excluirPerfil(p));

  // ----- Peças -----
  $("formPeca").addEventListener("submit", (evento) => {
    evento.preventDefault();   // impede o navegador de recarregar a página
    let comp, qtd;
    try {
      comp = lerNumero($("comprimento").value, "Comprimento");
      qtd = lerNumero($("quantidade").value.trim() || "1", "Quantidade");   // vazio = 1
      if (!Number.isInteger(qtd)) throw new Error("Quantidade: deve ser um número inteiro.");
      if (comp <= 0 || qtd <= 0) throw new Error("Comprimento e quantidade devem ser maiores que zero.");
    } catch (erro) {
      alert(erro.message);
      return;
    }
    if (p.editando === null) p.pecas.push({ comp, qtd });
    else p.pecas[p.editando] = { comp, qtd };
    terminarEdicao(p);
    dadosMudaram(p);
    desenharResultado();
    $("comprimento").focus();
  });

  // Um único "ouvinte" para a tabela toda: descobre em qual linha foi o clique.
  $("tabelaPecas").addEventListener("click", (evento) => {
    const remover = evento.target.closest("[data-remover]");
    if (remover) {
      p.pecas.splice(Number(remover.dataset.remover), 1);
      terminarEdicao(p);
      dadosMudaram(p);
      desenharResultado();
      return;
    }
    const linha = evento.target.closest(".linha-peca");
    if (linha) comecarEdicao(p, Number(linha.dataset.indice));
  });

  $("cancelarEdicao").addEventListener("click", () => terminarEdicao(p));
  $("formPeca").addEventListener("keydown", (evento) => {
    if (evento.key === "Escape") terminarEdicao(p);
  });

  // ----- Sobras -----
  $("formSobra").addEventListener("submit", (evento) => {
    evento.preventDefault();
    // Divide por ";" ou espaços (a vírgula é o decimal).
    const pedacos = $("sobra").value.split(/[;\s]+/).filter((t) => t !== "");
    if (pedacos.length === 0) return;
    let valores;
    try {
      valores = pedacos.map((t) => lerNumero(t, "Sobra"));
      if (valores.some((v) => v <= 0)) throw new Error("Sobra: o comprimento deve ser maior que zero.");
    } catch (erro) {
      alert(erro.message);
      return;
    }
    p.sobras.push(...valores);
    $("sobra").value = "";
    dadosMudaram(p);
    desenharSobras();
    desenharResultado();
  });

  $("chipsSobras").addEventListener("click", (evento) => {
    const remover = evento.target.closest("[data-remover]");
    if (!remover) return;
    p.sobras.splice(Number(remover.dataset.remover), 1);
    dadosMudaram(p);
    desenharSobras();
    desenharResultado();
  });
}

function comecarEdicao(perfil, indice) {
  perfil.editando = indice;
  $("comprimento").value = formatarMm(perfil.pecas[indice].comp);
  $("quantidade").value = perfil.pecas[indice].qtd;
  $("botaoAdicionarPeca").textContent = "Salvar";
  $("dicaEdicao").hidden = false;
  desenharPecas();
  $("comprimento").focus();
}

function terminarEdicao(perfil) {
  perfil.editando = null;
  $("comprimento").value = "";
  $("quantidade").value = "";
  $("botaoAdicionarPeca").textContent = "Adicionar";
  $("dicaEdicao").hidden = true;
  desenharPecas();
}

// ===========================================================================
// Conversa com o Python
// ===========================================================================

/** Junta os dados da tela num objeto simples, que vira JSON para o ponte.py. */
function dadosParaPython() {
  return JSON.stringify({
    projeto: $("projeto").value.trim(),
    kerf: $("kerf").value,
    perda: $("perda").value,
    perfis: estado.perfis.map((p) => ({
      nome: p.nome,
      barra: p.barra,
      sobras: p.sobras,
      pecas: p.pecas.map((x) => [x.comp, x.qtd]),
    })),
  });
}

/** Chama uma função do ponte.py passando um texto e devolve a resposta já convertida. */
function chamarPython(funcao, texto) {
  const ponte = python.pyimport("ponte");
  return JSON.parse(ponte[funcao](texto));
}

function calcular() {
  const resposta = chamarPython("calcular", dadosParaPython());
  if (!resposta.ok) {
    alert(resposta.erro);
    return false;
  }
  // Coloca cada resultado no seu perfil (pelo nome).
  for (const p of estado.perfis) {
    p.resultado = resposta.resultados.find((r) => r.nome === p.nome) || null;
    if (!p.resultado) p.mensagem = p.pecas.length ? p.mensagem : "Este perfil não tem peças.";
  }
  desenharResultado();
  if (resposta.resultados.length === 0) {
    alert("Nenhum perfil tem peças cadastradas.");
    return false;
  }
  const erros = resposta.resultados.flatMap((r) => r.erros);
  if (erros.length) alert("Peças que não couberam:\n\n" + erros.join("\n\n"));
  return true;
}

function gerarPdf() {
  if (!calcular()) return;
  const resposta = chamarPython("gerar_pdf_web", dadosParaPython());
  if (!resposta.ok) {
    alert(resposta.erro);
    return;
  }
  // Lê o PDF do "disco" do Python e oferece para baixar.
  const bytes = python.FS.readFile(resposta.caminho);
  const arquivo = new Blob([bytes], { type: "application/pdf" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(arquivo);
  const projeto = $("projeto").value.trim() || "sem nome";
  link.download = `Plano de corte - ${projeto}.pdf`.replace(/[\\/:*?"<>|]/g, "-");
  // Alguns navegadores só respeitam o nome do arquivo se o link estiver na página.
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 60000);   // libera a memória depois
}

async function importarCsv(arquivo) {
  // Grava os bytes do arquivo no "disco" do Python e usa o importar_csv.py.
  const bytes = new Uint8Array(await arquivo.arrayBuffer());
  python.FS.writeFile("/tmp/importado.csv", bytes);
  const resposta = chamarPython("ler_csv_web", "/tmp/importado.csv");
  if (!resposta.ok) {
    alert(resposta.erro);
    return;
  }

  // Se só existe o perfil inicial e ele está vazio, ele sai da lista.
  const unico = estado.perfis.length === 1 ? estado.perfis[0] : null;
  if (unico && !unico.pecas.length && !unico.sobras.length && acharPerfil(resposta.linhas[0][0]) !== unico) {
    estado.perfis = [];
  }

  const novos = [];
  let primeiro = null;
  for (const [nome, comp, qtd] of resposta.linhas) {
    let perfil = acharPerfil(nome);
    if (!perfil) {
      perfil = novoPerfil(nome);
      novos.push(nome);
    }
    perfil.pecas.push({ comp, qtd });
    dadosMudaram(perfil);
    primeiro = primeiro || perfil;
  }
  selecionar(primeiro);

  const total = resposta.linhas.reduce((soma, l) => soma + l[2], 0);
  let texto = `${total} peças importadas (${resposta.linhas.length} linhas).`;
  if (novos.length) texto += "\n\nPerfis criados:\n- " + novos.join("\n- ");
  alert(texto + "\n\nConfira o comprimento da barra nova de cada perfil.");
}

/** Carrega o Python no navegador, o reportlab e os nossos arquivos .py. */
async function carregarPython() {
  try {
    python = await loadPyodide({ indexURL: URL_PYODIDE });

    // O arquivo .whl do reportlab é um .zip; o Pyodide o descompacta no
    // lugar das bibliotecas instaladas.
    const whl = await fetch(URL_REPORTLAB);
    if (!whl.ok) throw new Error("não foi possível baixar o reportlab");
    python.unpackArchive(await whl.arrayBuffer(), "wheel");

    // Copia nesting.py, relatorio_pdf.py, importar_csv.py e ponte.py para o
    // "disco" do Python. "cache: no-cache" garante pegar a versão mais nova.
    python.FS.mkdirTree("/app");
    for (const caminho of ARQUIVOS_PYTHON) {
      const resposta = await fetch(caminho, { cache: "no-cache" });
      if (!resposta.ok) throw new Error(`arquivo ${caminho} não encontrado`);
      python.FS.writeFile("/app/" + caminho.split("/").pop(), await resposta.text());
    }
    python.runPython("import sys; sys.path.insert(0, '/app'); import ponte");

    $("aviso").hidden = true;
    $("botaoCalcular").textContent = "Calcular";
    $("botaoCalcular").disabled = false;
    $("botaoPdf").disabled = false;
  } catch (erro) {
    console.error(erro);
    $("aviso").textContent =
      "Não foi possível carregar o motor de cálculo. Verifique a internet e recarregue a página. (" +
      (erro.message || erro) + ")";
    $("aviso").classList.add("erro");
    $("botaoCalcular").textContent = "Indisponível";
  }
}

// ===========================================================================
// Início
// ===========================================================================

// Botões fixos da página (os do painel são ligados em ligarEventosDoPainel).
$("botaoNovoPerfil").addEventListener("click", () => selecionar(novoPerfil()));
$("listaPerfis").addEventListener("click", (evento) => {
  const item = evento.target.closest(".item-perfil");
  if (item) selecionar(estado.perfis[Number(item.dataset.indice)]);
});
$("botaoCalcular").addEventListener("click", calcular);
$("botaoPdf").addEventListener("click", gerarPdf);
$("botaoImportar").addEventListener("click", () => {
  if (!python) { alert("Aguarde o motor de cálculo terminar de carregar."); return; }
  $("arquivoCsv").click();
});
$("arquivoCsv").addEventListener("change", async (evento) => {
  const arquivo = evento.target.files[0];
  evento.target.value = "";   // permite importar o mesmo arquivo de novo
  if (arquivo) await importarCsv(arquivo);
});
// Mudar kerf ou perda invalida todos os resultados.
for (const id of ["kerf", "perda"]) {
  $(id).addEventListener("input", () => {
    estado.perfis.forEach(dadosMudaram);
    desenharResultado();
  });
}
$("projeto").addEventListener("input", salvar);
$("botaoLimpar").addEventListener("click", limparTudo);
// Ao mudar o tamanho da janela (ou girar o celular), reavalia os textos das peças.
window.addEventListener("resize", esconderTextosQueNaoCabem);

// Recupera os dados da última vez; se não houver, começa com um perfil vazio.
if (!recuperar()) selecionar(novoPerfil());
carregarPython();           // carrega o Python em segundo plano
