"""
interface.py — A janela do programa (feita com CustomTkinter).

Este arquivo só cuida da TELA: campos, abas, tabelas e botões.
As contas ficam no nesting.py, o PDF no relatorio_pdf.py e a leitura do
CSV no importar_csv.py. A janela apenas junta tudo:
  - "Calcular"     -> lê os campos e chama nesting.calcular_perfil()
  - "Gerar PDF"    -> calcula de novo e chama relatorio_pdf.gerar_pdf()
  - "Importar CSV" -> chama importar_csv.ler_csv() e coloca as peças nas abas

Organização:
  - AbaPerfil: o conteúdo de UMA aba (um perfil).
  - Aplicativo: a janela principal, com as configurações, as abas,
    os botões e a área de resultado.
"""

import os
import re
import sys
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk

from importar_csv import ler_csv, normalizar_nome
from nesting import (
    ORIGEM_NOVA,
    ResultadoPerfil,
    calcular_perfil,
    formatar_mm,
    ler_inteiro,
    ler_numero,
)
from relatorio_pdf import gerar_pdf

# Valores que aparecem preenchidos quando o programa abre.
KERF_PADRAO = "3"
PERDA_FIM_PADRAO = "0"
BARRA_NOVA_PADRAO = "6000"   # decisão D4 da especificação

FONTE_TABELA = ("Segoe UI", 12)   # fonte padrão do Windows
FONTE_RESULTADO = ("Consolas", 13)  # fonte "monoespaçada": letras com a mesma largura


# ===========================================================================
# AbaPerfil: o conteúdo de UMA aba.
# ===========================================================================
class AbaPerfil(ctk.CTkFrame):
    """
    Uma aba de perfil. "ctk.CTkFrame" é um "painel" do CustomTkinter;
    ao escrever "class AbaPerfil(ctk.CTkFrame)" dizemos que AbaPerfil É um
    painel, com tudo que ele já sabe fazer, mais o que acrescentarmos aqui.
    """

    def __init__(self, master, nome: str, ao_renomear):
        # super().__init__ chama o construtor do CTkFrame (a "classe mãe").
        super().__init__(master, fg_color="transparent")

        self.nome = nome
        # Função da janela principal que será chamada quando o usuário
        # mudar o nome do perfil (para atualizar o título da aba).
        self.ao_renomear = ao_renomear

        # Dicionários que guardam os NÚMEROS de cada linha das tabelas.
        # A chave é o identificador da linha na tabela (o "iid").
        # A tabela só mostra texto; aqui ficam os valores de verdade.
        self.sobras: dict[str, float] = {}
        self.pecas: dict[str, tuple[float, int]] = {}
        self.id_editando: str | None = None   # linha de peça sendo editada

        self._montar_topo()
        self._montar_sobras()
        self._montar_pecas()

    # -----------------------------------------------------------------------
    # Montagem da tela
    # -----------------------------------------------------------------------
    def _montar_topo(self):
        """Linha com o nome do perfil e o comprimento da barra nova."""
        topo = ctk.CTkFrame(self, fg_color="transparent")
        # pack() coloca o elemento na tela, um embaixo do outro.
        # fill="x" estica na horizontal; pady dá um espaço vertical.
        topo.pack(fill="x", pady=(5, 10))

        ctk.CTkLabel(topo, text="Nome do perfil:").pack(side="left", padx=(0, 5))
        self.campo_nome = ctk.CTkEntry(topo, width=300)
        self.campo_nome.insert(0, self.nome)
        self.campo_nome.pack(side="left")
        # bind liga um "evento" a uma função: ao apertar Enter ou sair do
        # campo, confirmamos o novo nome.
        self.campo_nome.bind("<Return>", self._confirmar_nome)
        self.campo_nome.bind("<FocusOut>", self._confirmar_nome)

        ctk.CTkLabel(topo, text="Barra nova (mm):").pack(side="left", padx=(30, 5))
        self.campo_barra = ctk.CTkEntry(topo, width=100)
        self.campo_barra.insert(0, BARRA_NOVA_PADRAO)
        self.campo_barra.pack(side="left")

    def _montar_sobras(self):
        """Coluna da esquerda: lista de sobras."""
        # O "corpo" tem duas colunas: sobras (esquerda) e peças (direita).
        self.corpo = ctk.CTkFrame(self, fg_color="transparent")
        self.corpo.pack(fill="both", expand=True)

        caixa = ctk.CTkFrame(self.corpo)
        caixa.pack(side="left", fill="y", padx=(0, 10))

        ctk.CTkLabel(caixa, text="Sobras disponíveis (mm)",
                     font=ctk.CTkFont(weight="bold")).pack(pady=(8, 2), padx=10)
        ctk.CTkLabel(caixa, text="Pode digitar várias: 1500; 800",
                     text_color="gray40").pack(padx=10)

        linha = ctk.CTkFrame(caixa, fg_color="transparent")
        linha.pack(fill="x", padx=10, pady=5)
        self.campo_sobra = ctk.CTkEntry(linha, width=110)
        self.campo_sobra.pack(side="left")
        self.campo_sobra.bind("<Return>", lambda evento: self._adicionar_sobra())
        ctk.CTkButton(linha, text="Adicionar", width=90,
                      command=self._adicionar_sobra).pack(side="left", padx=(5, 0))

        # ttk.Treeview é a tabela do tkinter. show="headings" esconde a
        # coluna "árvore" que ele tem por padrão.
        self.tabela_sobras = ttk.Treeview(caixa, columns=("comprimento",),
                                          show="headings", height=6)
        self.tabela_sobras.heading("comprimento", text="Comprimento (mm)")
        self.tabela_sobras.column("comprimento", width=180, anchor="center")
        self.tabela_sobras.pack(fill="y", expand=True, padx=10)
        self.tabela_sobras.bind("<Delete>", lambda evento: self._remover_sobra())

        ctk.CTkButton(caixa, text="Remover selecionada", fg_color="gray50",
                      command=self._remover_sobra).pack(pady=8, padx=10, fill="x")

    def _montar_pecas(self):
        """Coluna da direita: tabela de peças (comprimento x quantidade)."""
        caixa = ctk.CTkFrame(self.corpo)
        caixa.pack(side="left", fill="both", expand=True)

        ctk.CTkLabel(caixa, text="Peças", font=ctk.CTkFont(weight="bold")).pack(pady=(8, 2))

        linha = ctk.CTkFrame(caixa, fg_color="transparent")
        linha.pack(fill="x", padx=10, pady=5)
        ctk.CTkLabel(linha, text="Comprimento (mm):").pack(side="left")
        self.campo_comprimento = ctk.CTkEntry(linha, width=110)
        self.campo_comprimento.pack(side="left", padx=5)
        ctk.CTkLabel(linha, text="Quantidade:").pack(side="left", padx=(10, 0))
        self.campo_quantidade = ctk.CTkEntry(linha, width=70)
        self.campo_quantidade.insert(0, "1")
        self.campo_quantidade.pack(side="left", padx=5)

        # O mesmo botão serve para "Adicionar" e, durante a edição, "Salvar".
        self.botao_adicionar = ctk.CTkButton(linha, text="Adicionar", width=100,
                                             command=self._adicionar_ou_salvar_peca)
        self.botao_adicionar.pack(side="left", padx=5)
        self.botao_cancelar = ctk.CTkButton(linha, text="Cancelar", width=90,
                                            fg_color="gray50", command=self._cancelar_edicao)
        # O botão Cancelar só aparece durante a edição (pack é feito depois).

        for campo in (self.campo_comprimento, self.campo_quantidade):
            campo.bind("<Return>", lambda evento: self._adicionar_ou_salvar_peca())

        self.tabela_pecas = ttk.Treeview(caixa, columns=("comprimento", "quantidade"),
                                         show="headings", height=6)
        self.tabela_pecas.heading("comprimento", text="Comprimento (mm)")
        self.tabela_pecas.heading("quantidade", text="Quantidade")
        self.tabela_pecas.column("comprimento", anchor="center")
        self.tabela_pecas.column("quantidade", anchor="center")
        self.tabela_pecas.pack(fill="both", expand=True, padx=10)
        # Duplo clique numa linha = editar.
        self.tabela_pecas.bind("<Double-1>", lambda evento: self._editar_peca())
        self.tabela_pecas.bind("<Delete>", lambda evento: self._remover_peca())

        botoes = ctk.CTkFrame(caixa, fg_color="transparent")
        botoes.pack(fill="x", padx=10, pady=8)
        ctk.CTkButton(botoes, text="Editar selecionada",
                      command=self._editar_peca).pack(side="left")
        ctk.CTkButton(botoes, text="Remover selecionada(s)", fg_color="gray50",
                      command=self._remover_peca).pack(side="left", padx=10)
        self.rotulo_total = ctk.CTkLabel(botoes, text="Total: 0 peças")
        self.rotulo_total.pack(side="right")

    # -----------------------------------------------------------------------
    # Nome do perfil
    # -----------------------------------------------------------------------
    def _confirmar_nome(self, evento=None):
        novo = self.campo_nome.get().strip()
        if novo == self.nome:
            return
        # Pergunta à janela principal se o nome pode ser usado. Ela devolve
        # None se deu certo, ou o texto do problema.
        problema = self.ao_renomear(self, novo)
        if problema is not None:
            # Primeiro volta o nome antigo no campo e SÓ DEPOIS mostra a
            # mensagem. Se fosse ao contrário, a janela de erro tiraria o
            # foco do campo e o aviso apareceria de novo, sem parar.
            self.campo_nome.delete(0, "end")
            self.campo_nome.insert(0, self.nome)
            messagebox.showerror("Nome inválido", problema)

    # -----------------------------------------------------------------------
    # Sobras
    # -----------------------------------------------------------------------
    def _adicionar_sobra(self):
        texto = self.campo_sobra.get()
        # re.split quebra o texto em pedaços separados por ";" ou espaços.
        # (Não usamos vírgula como separador porque ela é o decimal.)
        pedacos = [p for p in re.split(r"[;\s]+", texto) if p]
        if not pedacos:
            return
        try:
            valores = [ler_numero(p, "Sobra") for p in pedacos]
            for v in valores:
                if v <= 0:
                    raise ValueError("Sobra: o comprimento deve ser maior que zero.")
        except ValueError as erro:
            messagebox.showerror("Valor inválido", str(erro))
            return
        for valor in valores:
            self.adicionar_sobra(valor)
        self.campo_sobra.delete(0, "end")

    def adicionar_sobra(self, valor: float):
        # insert devolve o identificador (iid) da nova linha.
        iid = self.tabela_sobras.insert("", "end", values=(formatar_mm(valor),))
        self.sobras[iid] = valor

    def _remover_sobra(self):
        for iid in self.tabela_sobras.selection():
            self.tabela_sobras.delete(iid)
            del self.sobras[iid]

    # -----------------------------------------------------------------------
    # Peças
    # -----------------------------------------------------------------------
    def _ler_campos_peca(self):
        """Lê comprimento e quantidade dos campos. Devolve None se estiver errado."""
        try:
            comprimento = ler_numero(self.campo_comprimento.get(), "Comprimento")
            quantidade = ler_inteiro(self.campo_quantidade.get(), "Quantidade")
            if comprimento <= 0 or quantidade <= 0:
                raise ValueError("Comprimento e quantidade devem ser maiores que zero.")
        except ValueError as erro:
            messagebox.showerror("Valor inválido", str(erro))
            return None
        return comprimento, quantidade

    def _adicionar_ou_salvar_peca(self):
        valores = self._ler_campos_peca()
        if valores is None:
            return
        comprimento, quantidade = valores

        if self.id_editando is None:
            self.adicionar_peca(comprimento, quantidade)
        else:
            # Editando: troca os valores da linha existente.
            self.tabela_pecas.item(self.id_editando,
                                   values=(formatar_mm(comprimento), quantidade))
            self.pecas[self.id_editando] = (comprimento, quantidade)
            self._cancelar_edicao()

        self.campo_comprimento.delete(0, "end")
        self.campo_quantidade.delete(0, "end")
        self.campo_quantidade.insert(0, "1")
        self.campo_comprimento.focus()   # cursor volta ao comprimento
        self._atualizar_total()

    def adicionar_peca(self, comprimento: float, quantidade: int):
        iid = self.tabela_pecas.insert("", "end",
                                       values=(formatar_mm(comprimento), quantidade))
        self.pecas[iid] = (comprimento, quantidade)
        self._atualizar_total()

    def _editar_peca(self):
        selecionadas = self.tabela_pecas.selection()
        if not selecionadas:
            messagebox.showinfo("Editar", "Selecione uma peça na tabela.")
            return
        self.id_editando = selecionadas[0]
        comprimento, quantidade = self.pecas[self.id_editando]
        # Copia os valores para os campos, para o usuário alterar.
        self.campo_comprimento.delete(0, "end")
        self.campo_comprimento.insert(0, formatar_mm(comprimento))
        self.campo_quantidade.delete(0, "end")
        self.campo_quantidade.insert(0, str(quantidade))
        self.botao_adicionar.configure(text="Salvar")
        self.botao_cancelar.pack(side="left", padx=5)
        self.campo_comprimento.focus()

    def _cancelar_edicao(self):
        self.id_editando = None
        self.botao_adicionar.configure(text="Adicionar")
        self.botao_cancelar.pack_forget()   # esconde o botão
        self.campo_comprimento.delete(0, "end")
        self.campo_quantidade.delete(0, "end")
        self.campo_quantidade.insert(0, "1")

    def _remover_peca(self):
        for iid in self.tabela_pecas.selection():
            if iid == self.id_editando:
                self._cancelar_edicao()
            self.tabela_pecas.delete(iid)
            del self.pecas[iid]
        self._atualizar_total()

    def _atualizar_total(self):
        total = sum(qtd for _, qtd in self.pecas.values())
        self.rotulo_total.configure(text=f"Total: {total} peças")

    # -----------------------------------------------------------------------
    # Dados para o cálculo
    # -----------------------------------------------------------------------
    def esta_vazia(self) -> bool:
        return not self.pecas and not self.sobras

    def obter_dados(self):
        """
        Devolve (comprimento_barra, sobras, pecas) prontos para o cálculo.
        As listas seguem a ordem da tabela (get_children devolve as linhas
        na ordem em que aparecem).
        """
        barra = ler_numero(self.campo_barra.get(), f"Barra nova do perfil \"{self.nome}\"")
        sobras = [self.sobras[iid] for iid in self.tabela_sobras.get_children()]
        pecas = [self.pecas[iid] for iid in self.tabela_pecas.get_children()]
        return barra, sobras, pecas


# ===========================================================================
# Aplicativo: a janela principal.
# ===========================================================================
class Aplicativo(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.title("Plano de Corte de Perfis")
        self.geometry("1150x820")
        self.minsize(950, 650)

        self.abas: list[AbaPerfil] = []   # na mesma ordem das abas na tela
        self.contador_perfis = 0          # para criar nomes "Perfil 1", "Perfil 2"...

        self._configurar_estilo_tabelas()
        self._montar_configuracoes()
        self._montar_botoes()
        self._montar_abas()
        self._montar_resultado()

        self.adicionar_perfil()   # começa com uma aba vazia

    # -----------------------------------------------------------------------
    # Montagem da tela
    # -----------------------------------------------------------------------
    def _configurar_estilo_tabelas(self):
        """Deixa as tabelas (ttk.Treeview) com letra maior e linhas mais altas."""
        estilo = ttk.Style(self)
        estilo.configure("Treeview", font=FONTE_TABELA, rowheight=28)
        estilo.configure("Treeview.Heading", font=(FONTE_TABELA[0], 12, "bold"))

    def _montar_configuracoes(self):
        """Linha de cima: projeto, kerf e perda no fim."""
        quadro = ctk.CTkFrame(self)
        quadro.pack(fill="x", padx=15, pady=(15, 5))

        ctk.CTkLabel(quadro, text="Projeto/obra:").pack(side="left", padx=(10, 5), pady=10)
        self.campo_projeto = ctk.CTkEntry(quadro, width=320)
        self.campo_projeto.pack(side="left")

        ctk.CTkLabel(quadro, text="Kerf - desconto do corte (mm):").pack(side="left", padx=(30, 5))
        self.campo_kerf = ctk.CTkEntry(quadro, width=70)
        self.campo_kerf.insert(0, KERF_PADRAO)
        self.campo_kerf.pack(side="left")

        ctk.CTkLabel(quadro, text="Perda no fim da barra (mm):").pack(side="left", padx=(30, 5))
        self.campo_perda = ctk.CTkEntry(quadro, width=70)
        self.campo_perda.insert(0, PERDA_FIM_PADRAO)
        self.campo_perda.pack(side="left")

    def _montar_botoes(self):
        quadro = ctk.CTkFrame(self, fg_color="transparent")
        quadro.pack(fill="x", padx=15, pady=5)

        ctk.CTkButton(quadro, text="+ Adicionar perfil",
                      command=self.adicionar_perfil).pack(side="left")
        ctk.CTkButton(quadro, text="- Remover perfil", fg_color="gray50",
                      command=self.remover_perfil).pack(side="left", padx=10)
        ctk.CTkButton(quadro, text="Importar CSV...", fg_color="gray50",
                      command=self.importar_csv).pack(side="left")

        # Botões principais à direita, maiores e em verde.
        ctk.CTkButton(quadro, text="Gerar PDF", width=140, height=36,
                      font=ctk.CTkFont(size=14, weight="bold"),
                      fg_color="#2E7D32", hover_color="#1B5E20",
                      command=self.gerar_pdf).pack(side="right")
        ctk.CTkButton(quadro, text="Calcular", width=140, height=36,
                      font=ctk.CTkFont(size=14, weight="bold"),
                      command=self.calcular).pack(side="right", padx=10)

    def _montar_abas(self):
        self.abas_tela = ctk.CTkTabview(self, height=300)
        self.abas_tela.pack(fill="both", expand=True, padx=15, pady=5)

    def _montar_resultado(self):
        ctk.CTkLabel(self, text="Resultado", font=ctk.CTkFont(size=14, weight="bold")
                     ).pack(anchor="w", padx=15)
        self.caixa_resultado = ctk.CTkTextbox(self, height=220, font=FONTE_RESULTADO)
        self.caixa_resultado.pack(fill="both", padx=15, pady=(0, 15))
        self._mostrar_resultado("Preencha os perfis e clique em \"Calcular\".")

    # -----------------------------------------------------------------------
    # Abas (perfis)
    # -----------------------------------------------------------------------
    def _proximo_nome_livre(self) -> str:
        """Gera "Perfil 1", "Perfil 2"... pulando nomes que já existem."""
        while True:
            self.contador_perfis += 1
            nome = f"Perfil {self.contador_perfis}"
            if self._achar_aba(nome) is None:
                return nome

    def _achar_aba(self, nome: str) -> AbaPerfil | None:
        """Procura uma aba pelo nome, ignorando maiúsculas e espaços (D3)."""
        alvo = normalizar_nome(nome)
        for aba in self.abas:
            if normalizar_nome(aba.nome) == alvo:
                return aba
        return None

    def adicionar_perfil(self, nome: str | None = None) -> AbaPerfil:
        if nome is None:
            nome = self._proximo_nome_livre()
        quadro_da_aba = self.abas_tela.add(nome)   # cria a aba na tela
        aba = AbaPerfil(quadro_da_aba, nome, self._renomear_aba)
        aba.pack(fill="both", expand=True)
        self.abas.append(aba)
        self._mostrar_aba(nome)                    # mostra a aba nova
        return aba

    def _mostrar_aba(self, nome: str):
        """
        Abre a aba "nome". Detalhe do CustomTkinter: ao trocar de aba, ele
        esconde as outras 0,1 s depois. Se trocarmos duas vezes muito rápido
        (ex.: ao importar um CSV com vários perfis), a primeira troca pode
        esconder a aba da segunda e a tela fica vazia. Por isso, depois de
        0,15 s, confirmamos a aba atual mais uma vez.
        """
        self.abas_tela.set(nome)
        self.after(150, lambda: self.abas_tela.set(self.abas_tela.get()))

    def remover_perfil(self):
        nome = self.abas_tela.get()   # nome da aba que está aberta
        aba = self._achar_aba(nome)
        if aba is None:
            return
        if not aba.esta_vazia():
            confirmar = messagebox.askyesno(
                "Remover perfil", f"Remover o perfil \"{nome}\" e todas as suas peças?")
            if not confirmar:
                return
        self.abas_tela.delete(nome)
        self.abas.remove(aba)
        if not self.abas:
            self.contador_perfis = 0
            self.adicionar_perfil()   # sempre deixa pelo menos uma aba

    def _renomear_aba(self, aba: AbaPerfil, novo: str) -> str | None:
        """
        Chamada pela AbaPerfil quando o nome muda.
        Devolve None se deu certo, ou um texto explicando o problema.
        """
        if aba not in self.abas:
            return None   # a aba acabou de ser removida: nada a fazer
        if novo == "":
            return "O nome do perfil não pode ficar vazio."
        outra = self._achar_aba(novo)
        if outra is not None and outra is not aba:
            return f"Já existe um perfil chamado \"{outra.nome}\"."
        self.abas_tela.rename(aba.nome, novo)
        aba.nome = novo
        return None

    # -----------------------------------------------------------------------
    # Calcular
    # -----------------------------------------------------------------------
    def _ler_configuracoes(self):
        kerf = ler_numero(self.campo_kerf.get(), "Kerf")
        perda = ler_numero(self.campo_perda.get(), "Perda no fim")
        return kerf, perda

    def _calcular_todos(self) -> list[ResultadoPerfil] | None:
        """
        Calcula todos os perfis que têm peças. Se algum campo estiver errado,
        mostra a mensagem, abre a aba com problema e devolve None.
        """
        # Confirma um nome que o usuário possa ter digitado sem dar Enter.
        for aba in self.abas:
            aba._confirmar_nome()

        try:
            kerf, perda = self._ler_configuracoes()
        except ValueError as erro:
            messagebox.showerror("Configuração inválida", str(erro))
            return None

        resultados = []
        for aba in self.abas:
            # try/except: se der ValueError (valor inválido) dentro do bloco
            # "try", o programa NÃO fecha; ele pula para o "except".
            try:
                barra, sobras, pecas = aba.obter_dados()
                if not pecas:
                    continue   # perfil sem peças: não entra no cálculo
                resultados.append(
                    calcular_perfil(aba.nome, barra, sobras, pecas, kerf, perda))
            except ValueError as erro:
                self._mostrar_aba(aba.nome)
                messagebox.showerror("Valor inválido", f"Perfil \"{aba.nome}\": {erro}")
                return None

        if not resultados:
            messagebox.showinfo("Calcular", "Nenhum perfil tem peças cadastradas.")
            return None
        return resultados

    def calcular(self) -> list[ResultadoPerfil] | None:
        resultados = self._calcular_todos()
        if resultados is None:
            return None
        self._mostrar_resultado(self._texto_resultado(resultados))

        # Avisa se alguma peça não coube.
        erros = [msg for r in resultados for msg in r.mensagens_erro()]
        if erros:
            messagebox.showwarning("Peças que não couberam", "\n\n".join(erros))
        return resultados

    def _texto_resultado(self, resultados: list[ResultadoPerfil]) -> str:
        """Monta o texto que aparece na área de resultado."""
        linhas = []
        for r in resultados:
            linhas.append(
                f"=== {r.nome} === barras novas: {r.barras_novas_usadas} | "
                f"sobras usadas: {r.sobras_usadas} | "
                f"aproveitamento: {r.aproveitamento:.1f}%".replace(".", ",")
            )
            for i, b in enumerate(r.barras, start=1):
                origem = "nova " if b.origem == ORIGEM_NOVA else "sobra"
                pecas = " + ".join(formatar_mm(p) for p in b.pecas)
                linhas.append(
                    f"  Barra {i:>2} ({origem} {formatar_mm(b.comprimento):>6}): {pecas}"
                    f"  | kerf {formatar_mm(b.kerf_total)}"
                    f" | perda {formatar_mm(b.perda_fim)}"
                    f" | sobra final {formatar_mm(round(b.sobra_final, 1))}"
                )
            for msg in r.mensagens_erro():
                linhas.append(f"  ATENÇÃO: {msg}")
            linhas.append("")
        return "\n".join(linhas)

    def _mostrar_resultado(self, texto: str):
        self.caixa_resultado.configure(state="normal")   # libera para escrever
        self.caixa_resultado.delete("1.0", "end")
        self.caixa_resultado.insert("1.0", texto)
        self.caixa_resultado.configure(state="disabled")  # só leitura

    # -----------------------------------------------------------------------
    # Gerar PDF
    # -----------------------------------------------------------------------
    def gerar_pdf(self):
        # Calcula de novo para o PDF sempre refletir o que está na tela.
        resultados = self.calcular()
        if resultados is None:
            return

        projeto = self.campo_projeto.get().strip()
        # Remove do nome do arquivo os caracteres que o Windows não aceita.
        nome_sugerido = re.sub(r'[\\/:*?"<>|]', "-", f"Plano de corte - {projeto or 'sem nome'}.pdf")
        caminho = filedialog.asksaveasfilename(
            title="Salvar relatório PDF",
            defaultextension=".pdf",
            initialfile=nome_sugerido,
            filetypes=[("PDF", "*.pdf")],
        )
        if not caminho:
            return   # o usuário cancelou

        kerf, perda = self._ler_configuracoes()
        try:
            gerar_pdf(caminho, projeto, kerf, perda, resultados)
        except PermissionError:
            messagebox.showerror(
                "Erro ao salvar",
                "Não foi possível salvar o arquivo. Se ele estiver aberto em outro "
                "programa (ex.: leitor de PDF), feche-o e tente de novo.")
            return

        if messagebox.askyesno("PDF gerado", f"Relatório salvo em:\n{caminho}\n\nAbrir agora?"):
            self._abrir_arquivo(caminho)

    @staticmethod
    def _abrir_arquivo(caminho: str):
        """Abre o arquivo no programa padrão do Windows (ex.: leitor de PDF)."""
        if sys.platform == "win32":
            os.startfile(caminho)   # só existe no Windows

    # -----------------------------------------------------------------------
    # Importar CSV
    # -----------------------------------------------------------------------
    def importar_csv(self):
        caminho = filedialog.askopenfilename(
            title="Importar lista de peças (CSV)",
            filetypes=[("CSV", "*.csv"), ("Todos os arquivos", "*.*")],
        )
        if not caminho:
            return
        try:
            linhas = ler_csv(caminho)
        except (ValueError, OSError) as erro:
            messagebox.showerror("Erro ao importar", str(erro))
            return

        # Se só existe a aba inicial e ela está vazia, remove para não sobrar
        # um "Perfil 1" vazio no meio das abas importadas.
        if len(self.abas) == 1 and self.abas[0].esta_vazia():
            aba_vazia = self.abas[0]
            if self._achar_aba(linhas[0].perfil) is not aba_vazia:
                self.abas_tela.delete(aba_vazia.nome)
                self.abas.remove(aba_vazia)

        novos = []
        for linha in linhas:
            aba = self._achar_aba(linha.perfil)
            if aba is None:
                aba = self.adicionar_perfil(linha.perfil)
                novos.append(linha.perfil)
            aba.adicionar_peca(linha.comprimento, linha.quantidade)

        if not self.abas:
            self.adicionar_perfil()
        total = sum(l.quantidade for l in linhas)
        texto = f"{total} peças importadas ({len(linhas)} linhas)."
        if novos:
            texto += "\n\nPerfis criados:\n- " + "\n- ".join(novos)
        texto += "\n\nConfira o comprimento da barra nova de cada perfil."
        messagebox.showinfo("Importação concluída", texto)


def iniciar():
    """Cria a janela e a mantém aberta até o usuário fechar."""
    ctk.set_appearance_mode("light")      # tema claro
    ctk.set_default_color_theme("blue")
    app = Aplicativo()
    app.mainloop()   # "laço principal": fica esperando cliques e teclas
