# Especificação — Plano de Corte de Perfis (Nesting Linear)

## 1. Objetivo

Programa para Windows que calcula como cortar peças a partir de barras de
perfis metálicos (tubos, vigas, cantoneiras, metalons etc.), aproveitando
primeiro as sobras disponíveis e depois barras novas, e gera um relatório em
PDF para a oficina.

## 2. Glossário

| Termo | Significado |
|---|---|
| Perfil | Um tipo de material. O nome é texto livre (ex.: "Tubo 20x20", "Viga W150"). O programa não interpreta o nome, só o usa para separar e identificar. |
| Barra nova | Barra inteira comprada, com comprimento definido por perfil. |
| Sobra | Pedaço de barra que já existe na oficina, de comprimento conhecido. |
| Peça | Comprimento que precisa ser cortado, com uma quantidade. |
| Kerf (desconto do corte) | Material perdido em cada corte (largura da serra/laser). |
| Perda no fim | Trecho no fim de toda barra que não pode ser usado (ex.: 400 mm no laser). |
| Comprimento útil | Comprimento da barra − perda no fim. |
| Sobra final | O que resta numa barra depois de cortar as peças. |

## 3. Entradas

### 3.1 Configurações gerais
- **Nome do projeto/obra** — texto, aparece no relatório.
- **Kerf** — mm, padrão **3**, editável.
- **Perda no fim** — mm, padrão **0**, editável. Vale para **toda** barra,
  inclusive sobras.

### 3.2 Por perfil (uma aba por perfil; posso adicionar e remover abas)
- **Nome do perfil** — texto livre.
- **Comprimento da barra nova** (mm).
- **Sobras disponíveis** — lista de comprimentos (mm), digitados na hora.
- **Peças** — lista de (comprimento em mm × quantidade), com
  adicionar / editar / remover.

### 3.3 Validações
- Kerf e perda no fim: números ≥ 0.
- Comprimentos e quantidades: números > 0. Quantidade é inteiro.
- Comprimentos aceitam decimais (ex.: 1250,5) — vírgula ou ponto.
- Nome do perfil não pode ficar vazio nem repetir outro nome.
- Erros de digitação mostram uma mensagem clara; o programa nunca fecha sozinho.

## 4. Regras do cálculo

1. `comprimento útil = comprimento da barra − perda no fim` (para barra nova e
   para sobra).
2. Cada peça consome `comprimento da peça + kerf` dentro da barra, mas o
   corte nunca consome mais do que resta (decisão D2). Uma peça cabe se o
   seu comprimento cabe no que resta da parte útil.
3. Algoritmo **First Fit Decreasing (FFD)**:
   1. Expandir as peças pela quantidade (ex.: 3 × 500 vira 500, 500, 500).
   2. Ordenar as peças da maior para a menor.
   3. Para cada peça, tentar colocá-la na **primeira** barra da lista onde ela
      ainda cabe. A lista de barras começa com as **sobras**, da menor para a
      maior (decisão D1), e, depois delas, as barras novas já abertas.
   4. Se não couber em nenhuma, **abrir uma barra nova**.
   5. Se a peça não couber nem numa barra nova vazia (nem em nenhuma sobra
      vazia), ela vai para a lista de **peças não alocadas**, com mensagem de
      erro clara. O cálculo continua com as outras peças.
4. Sobras em que nenhuma peça foi colocada **não** aparecem como usadas.
5. Cada perfil é calculado de forma independente.

### 4.1 Resultado por barra
- Origem: **nova** ou **sobra**.
- Comprimento da barra.
- Peças cortadas (na ordem de corte).
- Kerf total (`quantidade de peças × kerf`, limitado ao que restou depois
  das peças).
- Perda no fim.
- Sobra final (`comprimento útil − soma das peças − kerf total`).

### 4.2 Resumo por perfil
- Quantidade de barras novas usadas.
- Quantidade de sobras usadas.
- **Aproveitamento (%)** = soma dos comprimentos das peças ÷ soma dos
  comprimentos das barras usadas (novas + sobras, comprimento total) × 100.
- Lista de peças não alocadas (se houver).

## 5. Interface (janela)
- Janela feita com CustomTkinter.
- Topo: nome do projeto, kerf, perda no fim.
- Abas, uma por perfil, com botões "Adicionar perfil" e "Remover perfil".
- Em cada aba: nome, comprimento da barra nova, lista de sobras e tabela de
  peças.
- Botão **Calcular**: mostra o resultado na tela, por perfil.
- Botão **Gerar PDF**: pede onde salvar e gera o relatório (só depois de
  calcular).

## 6. Relatório PDF
- Tamanho A4, pensado para impressão na oficina (fontes grandes, alto
  contraste, funciona em preto e branco).
- Cabeçalho: nome do projeto, data, kerf e perda no fim usados.
- Por perfil: resumo (seção 4.2) + desenho de cada barra:
  - retângulo dividido nas peças, com a medida escrita em cada uma;
  - perda no fim e sobra final destacadas (hachura/tom diferente).
- Peças não alocadas aparecem em destaque.

## 7. Tecnologia
- Python 3.12+
- CustomTkinter (interface), reportlab (PDF), pytest (testes),
  PyInstaller (gerar o .exe).

## 8. Fora do escopo (não fazer sem perguntar)
Banco de dados, login, estoque de sobras salvo entre usos, qualquer outra
função não listada aqui.

## 9. Etapas (todas implementadas)
1. Regras do projeto + especificação + aprovação.
2. Cálculo (`nesting.py`) + testes.
3. Interface (`interface.py`, `main.py`).
4. PDF (`relatorio_pdf.py`).
5. Gerar .exe (`gerar_exe.bat`).
6. Importar CSV (`importar_csv.py`) `perfil;comprimento;quantidade` (gerado por macro do
   SolidWorks). Se `perfil` for igual ao nome de uma aba existente, as peças
   entram nela; senão, cria uma aba nova com esse nome.
7. Macro VBA do SolidWorks que exporta esse CSV
   (`macros/ExportarListaCorte.bas`). Perfil = propriedade Description da
   lista de corte; comprimento = propriedade LENGTH (mm); peças iguais são
   somadas numa linha.

### 9.1 Detalhes da interface definidos na implementação
- "Gerar PDF" calcula de novo antes de salvar, para o PDF refletir a tela.
- Perfis sem peças são ignorados no cálculo e no PDF.
- Ao importar CSV com o programa recém-aberto, a aba vazia "Perfil 1" é
  removida.

## 10. Decisões tomadas
- **D1 — Ordem das sobras:** as sobras são testadas da **menor para a
  maior**. Assim, cada peça vai para a menor sobra em que cabe, e as sobras
  grandes ficam livres para peças grandes.
- **D2 — Kerf na última peça (revisada):** o corte consome o kerf, mas
  nunca mais do que resta na barra.
  - Peça de 2000 numa sobra de 2000: não há corte, kerf 0, sobra final 0.
  - Peça de 1999 numa sobra de 2000 (kerf 3): a lâmina consome o 1 mm que
    resta; kerf 1, sobra final 0.
  - Entre duas peças o kerf continua valendo inteiro: 3000 + 2997 cabem em
    6000 (3000 + 3 + 2997).
  - Com perda no fim, uma peça que termina exatamente no fim da parte útil
    cabe; o corte que a separa da perda cai dentro da perda.
  (A primeira versão descontava o kerf inteiro em toda peça, e uma peça do
  tamanho exato da sobra era recusada.)
- **D3 — Comparação de nomes de perfil** (importação CSV, etapa 6): ignora
  maiúsculas/minúsculas e espaços nas pontas ("tubo 20x20" = "Tubo 20x20 ").
- **D4 — Barra nova padrão:** cada aba nova começa com 6000 mm preenchido
  (editável).

## 11. Versão web
- Mesmo cálculo, mesmo PDF e mesma importação de CSV do programa de PC: os
  arquivos `nesting.py`, `relatorio_pdf.py` e `importar_csv.py` rodam no
  navegador pelo Pyodide (Python em WebAssembly). Não há código de cálculo
  duplicado em JavaScript.
- Só a tela é refeita (`web/index.html`, `web/estilo.css`, `web/app.js`),
  no mesmo design do programa de PC, adaptada ao celular (lista de perfis em
  faixa horizontal, cartões empilhados, botões Calcular/Gerar PDF fixos
  embaixo).
- `web/ponte.py` faz a conversa entre o JavaScript e o Python, em JSON.
- Site estático, sem servidor e sem banco de dados.
- Os dados digitados (projeto, kerf, perda, perfis, peças, sobras) ficam
  guardados no próprio navegador (localStorage) e voltam ao reabrir a página.
  O resultado não é guardado: é calculado de novo. O botão "Limpar tudo
  (novo projeto)" apaga tudo.
- Publicada no GitHub Pages: https://abdielpaulino.github.io/profile-nesting/
- Precisa de internet para baixar o Pyodide e o reportlab (versões fixas).
  Para usar sem internet, usar o programa de PC (.exe).
