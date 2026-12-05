# Plano de Corte de Perfis (Nesting Linear)

Calcula o plano de corte de perfis metálicos (tubos, vigas, cantoneiras,
metalons etc.): usa primeiro as sobras e depois barras novas, e gera um
relatório em PDF para a oficina.

Tem duas versões, com o mesmo cálculo e o mesmo PDF:

- **Programa de PC (.exe)**: funciona sem internet.
- **Versão web** (pasta `web/`): abre no navegador do celular ou do PC,
  precisa de internet.

A especificação completa está em [`docs/especificacao.md`](docs/especificacao.md).

## Estrutura

| Arquivo | O que faz |
|---|---|
| `main.py` | Ponto de entrada: abre a janela. É o arquivo que vira `.exe`. |
| `interface.py` | A janela (CustomTkinter): campos, abas, tabelas e botões. |
| `nesting.py` | O cálculo do plano de corte (First Fit Decreasing), sem interface. |
| `relatorio_pdf.py` | Desenha o relatório em PDF (reportlab). |
| `importar_csv.py` | Lê o CSV `perfil;comprimento;quantidade`. |
| `tests/` | Testes automáticos (pytest). |
| `gerar_exe.bat` | Gera o `PlanoDeCorte.exe`. |
| `macros/ExportarListaCorte.bas` | Macro do SolidWorks que exporta o CSV. |
| `web/` | Versão web: `index.html`, `estilo.css`, `app.js` e `ponte.py`. |
| `index.html` | Página inicial do site: redireciona para `web/`. |

## Instalação no Windows (uma vez só)

1. **Python**: baixe em <https://www.python.org/downloads/> (versão 3.12 ou
   mais nova). Na instalação, **marque "Add python.exe to PATH"**.
2. **VS Code**: baixe em <https://code.visualstudio.com/>. Depois de abrir,
   instale a extensão **Python** (da Microsoft) na aba de extensões
   (`Ctrl+Shift+X`).
3. **Git**: baixe em <https://git-scm.com/download/win>.
4. Baixe o projeto e abra a pasta no VS Code (`Arquivo > Abrir Pasta`).
5. Abra o terminal do VS Code (`` Ctrl+` ``) e crie o **ambiente virtual**
   (uma pasta `.venv` só com as bibliotecas deste projeto):

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

   Se aparecer um erro dizendo que a execução de scripts está desabilitada,
   rode uma vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`,
   responda `S` e tente de novo.

   Quando o ambiente estiver ativo, o terminal mostra `(.venv)` no começo
   da linha. Ative-o toda vez que abrir um terminal novo.

6. Instale as bibliotecas:

   ```powershell
   pip install -r requirements.txt
   ```

7. Diga ao VS Code para usar esse ambiente: `Ctrl+Shift+P` →
   **Python: Select Interpreter** → escolha o que tem `.venv`.

## Rodar o programa

```powershell
python main.py
```

Ou abra o `main.py` no VS Code e aperte `F5` (ou o botão ▶ no canto).

Como usar:

1. No cabeçalho, preencha o projeto/obra, o kerf e a perda no fim (valem para
   todos os perfis).
2. Na lista **Perfis** (esquerda), clique num perfil para abri-lo ou em
   **+ Adicionar perfil** para criar outro. À direita, escreva o nome do
   perfil e o comprimento da barra nova. O botão **Excluir perfil** remove o
   perfil aberto.
3. **Peças**: digite comprimento e quantidade e aperte `Enter` (ou
   **Adicionar**). Clique numa linha para editá-la (`Enter` salva, `Esc`
   cancela) e no **×** para removê-la. Quantidade vazia vale 1.
4. **Sobras disponíveis**: dá para digitar várias de uma vez, separadas por
   `;` ou espaço (`1500; 800`). O **×** de cada etiqueta remove a sobra.
5. **Calcular** desenha o plano de cada perfil no cartão **Resultado**. Peças
   que não cabem aparecem num aviso e em vermelho no resultado. Se você mudar
   algum dado depois, o resultado daquele perfil é apagado até calcular de novo.
6. **Gerar PDF** calcula de novo e pergunta onde salvar o relatório.

## Testes

```powershell
python -m pytest
```

Ou pela aba **Testing** (ícone de frasco) do VS Code: configure com
**pytest** e a pasta `tests`.

## Gerar o .exe

Com o ambiente virtual já criado (seção Instalação), dê dois cliques em
`gerar_exe.bat` ou rode no terminal:

```powershell
.\gerar_exe.bat
```

O script roda os testes e depois o PyInstaller. O programa fica em
`dist\PlanoDeCorte.exe`: copie só esse arquivo para outros PCs (não precisa
de Python neles). Ele demora alguns segundos para abrir, porque se
descompacta antes de iniciar.

Alguns antivírus desconfiam de `.exe` gerados pelo PyInstaller. Se isso
acontecer, adicione uma exceção para o arquivo.

## Versão web

A versão web é um site **estático** (só arquivos, sem servidor). O cálculo,
o PDF e a leitura do CSV são os **mesmos arquivos Python** do programa de PC
(`nesting.py`, `relatorio_pdf.py`, `importar_csv.py`), executados dentro do
navegador pelo [Pyodide](https://pyodide.org/) (o Python compilado para rodar
em navegadores). Só a tela foi refeita, em HTML/CSS/JavaScript:

| Arquivo | O que faz |
|---|---|
| `web/index.html` | Estrutura da página. |
| `web/estilo.css` | Visual, inclusive o layout para celular. |
| `web/app.js` | Comportamento: perfis, peças, sobras, desenho do resultado. |
| `web/ponte.py` | Liga o `app.js` aos módulos Python (conversa em JSON). |

Ao abrir a página, o navegador baixa o Pyodide (cerca de 10 MB) e o
reportlab. Isso demora alguns segundos na primeira vez; depois fica guardado
no cache do navegador. Os dados digitados ficam guardados só no aparelho
(no `localStorage` do navegador): continuam lá ao fechar ou recarregar a
página, e nada é enviado para nenhum servidor. Para começar um projeto novo,
use **Limpar tudo (novo projeto)**, embaixo da lista de perfis.

**Testar no PC** (o arquivo não funciona com dois cliques, porque o navegador
bloqueia a leitura dos arquivos `.py` fora de um servidor):

```powershell
python -m http.server 8000
```

Depois abra <http://localhost:8000/web/> no navegador. Para ver como fica no
celular, aperte `F12` e clique no ícone de celular (modo de dispositivo).

**Publicar no GitHub Pages** (grátis, o repositório é público): no GitHub,
**Settings > Pages > Build and deployment**, em *Source* escolha
**Deploy from a branch**, selecione o branch e a pasta **/(root)** e salve.
O site fica em <https://abdielpaulino.github.io/profile-nesting/>.
O arquivo vazio `.nojekyll` avisa o GitHub para publicar os arquivos como
estão, sem processá-los.
A cada `git push` nesse branch, o site é atualizado sozinho.

## Importar CSV

Botão **Importar CSV...**. Formato (a primeira linha é opcional):

```
perfil;comprimento;quantidade
Tubo 20x20;1200;3
Viga W150;2500,5;1
```

- Se o perfil tiver o mesmo nome de uma aba (sem diferenciar maiúsculas e
  minúsculas), as peças entram nela. Se não tiver, uma aba nova é criada.
- Depois de importar, confira o comprimento da barra nova das abas criadas
  (começam com 6000 mm).

## Macro do SolidWorks (exportar o CSV)

A macro `macros/ExportarListaCorte.bas` lê as listas de corte (peças de
soldagem/estruturas) da montagem aberta e grava
`<nome da montagem>_lista_corte.csv` na pasta da montagem.

Instalar (uma vez):

1. No SolidWorks: **Ferramentas > Macro > Nova...**, salve como
   `ExportarListaCorte.swp` (numa pasta sua, ex.: `Documentos\Macros`).
2. Abre o editor VBA. No painel da esquerda, clique com o botão direito no
   projeto → **Importar arquivo...** → escolha `ExportarListaCorte.bas`.
3. Apague o módulo vazio que o SolidWorks criou (`Module1` ou parecido),
   salve e feche o editor.

Usar: abra a montagem e rode **Ferramentas > Macro > Executar...** →
`ExportarListaCorte.swp`. Dá para criar um botão na barra de ferramentas em
**Ferramentas > Personalizar > Comandos > Macro**.

Observações:

- O nome do perfil vem da propriedade **Description** da lista de corte e o
  comprimento da propriedade **LENGTH** (em mm). Se no seu SolidWorks os nomes
  forem outros, edite as constantes `PROPS_PERFIL` e `PROPS_COMPRIMENTO` no
  começo da macro.
- Componentes suprimidos ou marcados como "excluir da lista de materiais"
  são ignorados.
- Itens da lista de corte sem comprimento (ex.: chapas) são ignorados, e a
  mensagem final diz quantos foram.
