"""
interface.py — A janela do programa (feita com CustomTkinter).

Este arquivo só cuida da TELA. As contas ficam no nesting.py, o PDF no
relatorio_pdf.py e a leitura do CSV no importar_csv.py.

Layout da janela:

    ┌──────────────────────── Cabeçalho ────────────────────────────┐
    │ Plano de Corte | Projeto | Kerf | Perda | Importar | Calcular | PDF │
    ├──────────┬────────────────────────────────────────────────────┤
    │ PERFIS   │ Nome do perfil ................ Barra nova [Excluir]│
    │ > Tubo   │ ┌── Peças ─────────────┐ ┌── Sobras disponíveis ─┐ │
    │   Viga   │ │ tabela + adicionar   │ │ etiquetas + adicionar │ │
    │ + Perfil │ └──────────────────────┘ └───────────────────────┘ │
    │          │ ┌── Resultado (desenho das barras) ──────────────┐ │
    └──────────┴────────────────────────────────────────────────────┘

Organização das classes:
  - ItemPerfil:   um item da lista da esquerda (nome + "18 peças · 3 medidas").
  - PainelPerfil: a área da direita de UM perfil (peças, sobras, resultado).
  - Aplicativo:   a janela principal, que junta tudo.

Cada perfil tem o seu PainelPerfil. Ao clicar num perfil da lista, o painel
dele aparece e o anterior é escondido (os dados continuam guardados).
"""

import os
import re
import sys
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox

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

# ---------------------------------------------------------------------------
# Valores que aparecem preenchidos quando o programa abre.
# ---------------------------------------------------------------------------
KERF_PADRAO = "3"
PERDA_FIM_PADRAO = "0"
BARRA_NOVA_PADRAO = "6000"   # decisão D4 da especificação

# ---------------------------------------------------------------------------
# Cores (formato "#RRGGBB"). Mude aqui para trocar o visual inteiro.
# ---------------------------------------------------------------------------
COR_FUNDO = "#F3F4F6"          # cinza bem claro, atrás dos cartões
COR_BRANCO = "#FFFFFF"
COR_BORDA = "#E5E7EB"          # bordas e linhas divisórias
COR_TEXTO = "#111827"          # texto principal (quase preto)
COR_TEXTO_FRACO = "#6B7280"    # texto secundário (cinza)
COR_DESTAQUE = "#C2410C"       # laranja do botão Calcular e da seleção
COR_DESTAQUE_ESCURO = "#9A3412"
COR_DESTAQUE_CLARO = "#FFF1EB"  # fundo do perfil selecionado
COR_ESCURA = "#1F2937"         # botão Gerar PDF
COR_VERDE = "#15803D"          # aproveitamento
COR_ERRO = "#B91C1C"
COR_PECA = "#DCE3EE"           # peças no desenho das barras
COR_PECA_TEXTO = "#334155"
COR_HACHURA = "#CBD5E1"        # listras da sobra final
COR_PERDA = "#94A3B8"          # perda no fim
COR_CHIP = "#EEF0F3"           # etiquetas das sobras
COR_LINHA_EDITANDO = "#FFF7ED"  # linha da peça que está sendo editada
COR_ROLAGEM = "#E5E7EB"        # barra de rolagem (discreta)
COR_ROLAGEM_HOVER = "#C4C9D1"

# Fonte: no Windows usamos a Segoe UI (padrão do sistema).
FAMILIA = "Segoe UI" if sys.platform == "win32" else "Inter"


def fonte(tamanho=13, negrito=False):
    """Atalho para criar uma fonte do CustomTkinter."""
    return ctk.CTkFont(family=FAMILIA, size=tamanho, weight="bold" if negrito else "normal")


def campo_com_rotulo(master, rotulo, largura, valor="", dica=""):
    """
    Cria um campo de texto com um rótulo pequeno em cima, como no desenho:

        Projeto / obra
        [________________]

    Devolve (quadro, campo): o quadro para posicionar e o campo para ler.
    """
    quadro = ctk.CTkFrame(master, fg_color="transparent")
    ctk.CTkLabel(quadro, text=rotulo, font=fonte(11), text_color=COR_TEXTO_FRACO,
                 height=16).pack(anchor="w")
    campo = ctk.CTkEntry(quadro, width=largura, height=34, font=fonte(13),
                         border_width=1, border_color=COR_BORDA, fg_color=COR_BRANCO,
                         text_color=COR_TEXTO, placeholder_text=dica)
    if valor:
        campo.insert(0, valor)
    campo.pack(anchor="w")
    return quadro, campo


def botao_contorno(master, texto, comando, cor=COR_DESTAQUE, largura=100):
    """Botão branco com borda e texto coloridos (ex.: "Adicionar")."""
    return ctk.CTkButton(master, text=texto, command=comando, width=largura, height=34,
                         font=fonte(13, True), fg_color=COR_BRANCO, hover_color=COR_DESTAQUE_CLARO,
                         border_width=1, border_color=cor, text_color=cor, corner_radius=6)


def lista_rolavel(master, **opcoes):
    """Quadro com barra de rolagem discreta (cinza claro)."""
    return ctk.CTkScrollableFrame(master, fg_color="transparent",
                                  scrollbar_button_color=COR_ROLAGEM,
                                  scrollbar_button_hover_color=COR_ROLAGEM_HOVER, **opcoes)


def cartao(master):
    """Um "cartão": quadro branco com borda fina e cantos arredondados."""
    return ctk.CTkFrame(master, fg_color=COR_BRANCO, border_width=1,
                        border_color=COR_BORDA, corner_radius=8)


# ===========================================================================
# ItemPerfil: um item da lista de perfis (coluna da esquerda).
# ===========================================================================
class ItemPerfil(ctk.CTkFrame):
    def __init__(self, master, ao_clicar):
        super().__init__(master, fg_color="transparent", corner_radius=6, cursor="hand2")
        # Barrinha colorida à esquerda, que só aparece no item selecionado.
        self.marca = ctk.CTkFrame(self, width=3, height=1, fg_color="transparent", corner_radius=0)
        # place() posiciona por coordenadas: x=0 (encostado à esquerda) e
        # relheight=1 (100% da altura do item), sem aumentar o tamanho dele.
        self.marca.place(x=0, y=0, relheight=1)
        self.rotulo_nome = ctk.CTkLabel(self, text="", font=fonte(13, True), anchor="w",
                                        text_color=COR_TEXTO, height=18)
        self.rotulo_nome.pack(fill="x", padx=(8, 8), pady=(7, 0))
        self.rotulo_info = ctk.CTkLabel(self, text="", font=fonte(11), anchor="w",
                                        text_color=COR_TEXTO_FRACO, height=14)
        self.rotulo_info.pack(fill="x", padx=(8, 8), pady=(0, 7))
        # O clique em qualquer parte do item (inclusive nos textos) seleciona.
        for elemento in (self, self.rotulo_nome, self.rotulo_info):
            elemento.bind("<Button-1>", lambda evento: ao_clicar())

    def atualizar(self, nome, info, selecionado):
        self.rotulo_nome.configure(text=nome)
        self.rotulo_info.configure(text=info)
        if selecionado:
            self.configure(fg_color=COR_DESTAQUE_CLARO)
            self.marca.configure(fg_color=COR_DESTAQUE)
            self.rotulo_nome.configure(text_color=COR_DESTAQUE)
            self.rotulo_info.configure(text_color=COR_DESTAQUE)
        else:
            self.configure(fg_color="transparent")
            self.marca.configure(fg_color="transparent")
            self.rotulo_nome.configure(text_color=COR_TEXTO)
            self.rotulo_info.configure(text_color=COR_TEXTO_FRACO)


# ===========================================================================
# PainelPerfil: tudo o que aparece à direita para UM perfil.
# ===========================================================================
class PainelPerfil(ctk.CTkFrame):
    """
    "class PainelPerfil(ctk.CTkFrame)" quer dizer que o PainelPerfil É um
    quadro do CustomTkinter, com tudo que ele já sabe fazer, mais o que
    acrescentamos aqui.
    """

    def __init__(self, master, app, nome: str):
        super().__init__(master, fg_color="transparent")
        self.app = app          # a janela principal (para avisar mudanças)
        self.nome = nome

        # Listas com os NÚMEROS de verdade. A tela só mostra texto.
        self.pecas: list[list] = []      # cada item: [comprimento, quantidade]
        self.sobras: list[float] = []
        self.indice_editando: int | None = None   # peça sendo editada
        self.resultado: ResultadoPerfil | None = None

        self._montar_topo()
        self._montar_cartoes()
        self._montar_resultado()
        self._desenhar_pecas()
        self._desenhar_sobras()
        self.limpar_resultado()

    # -----------------------------------------------------------------------
    # Montagem da tela
    # -----------------------------------------------------------------------
    def _montar_topo(self):
        """Linha com o nome do perfil, a barra nova e o botão Excluir."""
        topo = ctk.CTkFrame(self, fg_color="transparent")
        topo.pack(fill="x", pady=(0, 12))

        quadro_nome, self.campo_nome = campo_com_rotulo(topo, "Nome do perfil", 400, self.nome)
        quadro_nome.pack(side="left", fill="x", expand=True)
        # expand/fill no campo para ele esticar junto com a janela.
        self.campo_nome.pack_configure(fill="x")
        self.campo_nome.bind("<Return>", self._confirmar_nome)
        self.campo_nome.bind("<FocusOut>", self._confirmar_nome)

        quadro_barra, self.campo_barra = campo_com_rotulo(topo, "Barra nova (mm)", 130,
                                                          BARRA_NOVA_PADRAO)
        quadro_barra.pack(side="left", padx=(12, 8))
        # Qualquer tecla digitada na barra invalida o resultado já calculado.
        self.campo_barra.bind("<KeyRelease>", lambda evento: self.dados_mudaram())

        # O "Excluir" fica alinhado com os campos (embaixo do rótulo).
        botao_excluir = ctk.CTkButton(topo, text="Excluir perfil", width=110, height=34,
                                      font=fonte(12), fg_color=COR_BRANCO, text_color=COR_TEXTO_FRACO,
                                      hover_color="#FEE2E2", border_width=1, border_color=COR_BORDA,
                                      corner_radius=6, command=lambda: self.app.remover_perfil(self))
        botao_excluir.pack(side="left", anchor="s")

    def _montar_cartoes(self):
        """Os dois cartões lado a lado: Peças (esquerda) e Sobras (direita)."""
        linha = ctk.CTkFrame(self, fg_color="transparent")
        linha.pack(fill="x")
        # grid com 2 colunas de mesmo "peso": as duas dividem a largura.
        linha.grid_columnconfigure((0, 1), weight=1, uniform="cartoes")

        # ----- Cartão Peças -----
        c = cartao(linha)
        c.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        ctk.CTkLabel(c, text="Peças", font=fonte(14, True), text_color=COR_TEXTO,
                     anchor="w").pack(fill="x", padx=14, pady=(12, 0))

        cabecalho = ctk.CTkFrame(c, fg_color="transparent")
        cabecalho.pack(fill="x", padx=14)
        self._configurar_colunas(cabecalho)
        for coluna, texto in enumerate(("Comprimento (mm)", "Qtd")):
            ctk.CTkLabel(cabecalho, text=texto, font=fonte(11), text_color=COR_TEXTO_FRACO,
                         anchor="w").grid(row=0, column=coluna, sticky="w", padx=4)

        # Lista com barra de rolagem, para quando houver muitas peças.
        self.lista_pecas = lista_rolavel(c, height=170)
        self.lista_pecas.pack(fill="x", padx=(10, 6))

        entrada = ctk.CTkFrame(c, fg_color="transparent")
        entrada.pack(fill="x", padx=14, pady=(8, 14))
        self.campo_comprimento = ctk.CTkEntry(entrada, height=34, font=fonte(13),
                                              placeholder_text="Comprimento", border_width=1,
                                              border_color=COR_BORDA, fg_color=COR_BRANCO)
        self.campo_comprimento.pack(side="left", fill="x", expand=True)
        self.campo_quantidade = ctk.CTkEntry(entrada, width=70, height=34, font=fonte(13),
                                             placeholder_text="Qtd", border_width=1,
                                             border_color=COR_BORDA, fg_color=COR_BRANCO)
        self.campo_quantidade.pack(side="left", padx=6)
        self.botao_adicionar = botao_contorno(entrada, "Adicionar", self._adicionar_ou_salvar_peca)
        self.botao_adicionar.pack(side="left")
        for campo in (self.campo_comprimento, self.campo_quantidade):
            campo.bind("<Return>", lambda evento: self._adicionar_ou_salvar_peca())
            campo.bind("<Escape>", lambda evento: self._cancelar_edicao())

        self.dica_edicao = ctk.CTkLabel(c, text="", font=fonte(11), text_color=COR_TEXTO_FRACO,
                                        height=0)

        # ----- Cartão Sobras -----
        c = cartao(linha)
        c.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        ctk.CTkLabel(c, text="Sobras disponíveis", font=fonte(14, True), text_color=COR_TEXTO,
                     anchor="w").pack(fill="x", padx=14, pady=(12, 0))
        ctk.CTkLabel(c, text="Usadas antes das barras novas. Pode digitar várias: 1500; 800",
                     font=fonte(11), text_color=COR_TEXTO_FRACO, anchor="w").pack(fill="x", padx=14)

        self.lista_sobras = lista_rolavel(c, height=170)
        self.lista_sobras.pack(fill="x", padx=(10, 6))

        entrada = ctk.CTkFrame(c, fg_color="transparent")
        entrada.pack(fill="x", side="bottom", padx=14, pady=(8, 14))
        self.campo_sobra = ctk.CTkEntry(entrada, height=34, font=fonte(13),
                                        placeholder_text="Comprimento da sobra", border_width=1,
                                        border_color=COR_BORDA, fg_color=COR_BRANCO)
        self.campo_sobra.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.campo_sobra.bind("<Return>", lambda evento: self._adicionar_sobra())
        botao_contorno(entrada, "Adicionar", self._adicionar_sobra).pack(side="left")

    @staticmethod
    def _configurar_colunas(quadro):
        """Mesmas colunas no cabeçalho e nas linhas da tabela de peças."""
        quadro.grid_columnconfigure(0, weight=1)       # comprimento: estica
        quadro.grid_columnconfigure(1, minsize=80)     # quantidade
        quadro.grid_columnconfigure(2, minsize=36)     # botão ×

    def _montar_resultado(self):
        """Cartão do resultado: números no topo e o desenho das barras."""
        c = cartao(self)
        c.pack(fill="both", expand=True, pady=(12, 0))

        topo = ctk.CTkFrame(c, fg_color="transparent")
        topo.pack(fill="x", padx=14, pady=(12, 4))
        ctk.CTkLabel(topo, text="Resultado", font=fonte(14, True),
                     text_color=COR_TEXTO).pack(side="left")
        # Os números do resumo ficam à direita (preenchidos ao calcular).
        self.quadro_resumo = ctk.CTkFrame(topo, fg_color="transparent")
        self.quadro_resumo.pack(side="right")

        self.rolagem_resultado = lista_rolavel(c)
        self.rolagem_resultado.pack(fill="both", expand=True, padx=(10, 6), pady=(0, 10))

        # Canvas é uma "tela de desenho" do tkinter: desenhamos retângulos,
        # linhas e textos nela, com coordenadas em pixels.
        self.desenho = tk.Canvas(self.rolagem_resultado, bg=COR_BRANCO, highlightthickness=0,
                                 height=10)
        self.desenho.pack(fill="x")
        # Quando a largura do canvas muda (janela redimensionada), redesenha.
        self.desenho.bind("<Configure>", lambda evento: self._desenhar_barras())

        self.quadro_erros = ctk.CTkFrame(self.rolagem_resultado, fg_color="transparent")
        self.quadro_erros.pack(fill="x", pady=(6, 0))

    # -----------------------------------------------------------------------
    # Nome do perfil
    # -----------------------------------------------------------------------
    def _confirmar_nome(self, evento=None):
        novo = self.campo_nome.get().strip()
        if novo == self.nome:
            return
        # Pergunta à janela principal se o nome pode ser usado. Ela devolve
        # None se deu certo, ou o texto do problema.
        problema = self.app.renomear_perfil(self, novo)
        if problema is not None:
            # Primeiro volta o nome antigo e SÓ DEPOIS mostra a mensagem. Se
            # fosse ao contrário, a janela de erro tiraria o foco do campo e
            # o aviso apareceria de novo, sem parar.
            self.campo_nome.delete(0, "end")
            self.campo_nome.insert(0, self.nome)
            messagebox.showerror("Nome inválido", problema)

    # -----------------------------------------------------------------------
    # Peças
    # -----------------------------------------------------------------------
    def _desenhar_pecas(self):
        """Apaga e recria as linhas da tabela de peças."""
        for filho in self.lista_pecas.winfo_children():
            filho.destroy()

        if not self.pecas:
            ctk.CTkLabel(self.lista_pecas, text="Nenhuma peça. Digite o comprimento e a "
                         "quantidade abaixo.", font=fonte(12), text_color=COR_TEXTO_FRACO
                         ).pack(anchor="w", padx=4, pady=8)
            return

        for indice, (comprimento, quantidade) in enumerate(self.pecas):
            editando = indice == self.indice_editando
            linha = ctk.CTkFrame(self.lista_pecas, corner_radius=4, cursor="hand2",
                                 fg_color=COR_LINHA_EDITANDO if editando else "transparent")
            linha.pack(fill="x")
            self._configurar_colunas(linha)
            texto_comp = ctk.CTkLabel(linha, text=formatar_mm(comprimento), font=fonte(13),
                                      text_color=COR_TEXTO, anchor="w", height=36)
            texto_comp.grid(row=0, column=0, sticky="w", padx=4)
            texto_qtd = ctk.CTkLabel(linha, text=str(quantidade), font=fonte(13),
                                     text_color=COR_TEXTO, anchor="w", height=36)
            texto_qtd.grid(row=0, column=1, sticky="w", padx=4)
            # "i=indice" guarda o número DESTA linha dentro da função lambda.
            # Sem isso, todas as linhas usariam o último valor do laço.
            ctk.CTkButton(linha, text="×", width=28, height=28, font=fonte(15),
                          fg_color="transparent", hover_color="#FEE2E2",
                          text_color=COR_TEXTO_FRACO,
                          command=lambda i=indice: self._remover_peca(i)
                          ).grid(row=0, column=2)
            # Clicar na linha = editar a peça.
            for elemento in (linha, texto_comp, texto_qtd):
                elemento.bind("<Button-1>", lambda evento, i=indice: self._editar_peca(i))
            # Linha cinza fina separando as peças.
            ctk.CTkFrame(self.lista_pecas, height=1, fg_color=COR_BORDA,
                         corner_radius=0).pack(fill="x")

    def _ler_campos_peca(self):
        """Lê comprimento e quantidade dos campos. Devolve None se estiver errado."""
        texto_qtd = self.campo_quantidade.get().strip() or "1"   # vazio = 1 peça
        try:
            comprimento = ler_numero(self.campo_comprimento.get(), "Comprimento")
            quantidade = ler_inteiro(texto_qtd, "Quantidade")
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
        if self.indice_editando is None:
            self.pecas.append(list(valores))
        else:
            self.pecas[self.indice_editando] = list(valores)
        self._cancelar_edicao()          # limpa os campos e sai da edição
        self.campo_comprimento.focus()   # cursor volta ao comprimento
        self.dados_mudaram()

    def adicionar_peca(self, comprimento: float, quantidade: int):
        """Usada pela importação do CSV."""
        self.pecas.append([comprimento, quantidade])
        self.dados_mudaram()

    def _editar_peca(self, indice):
        self.indice_editando = indice
        comprimento, quantidade = self.pecas[indice]
        self._preencher(self.campo_comprimento, formatar_mm(comprimento))
        self._preencher(self.campo_quantidade, str(quantidade))
        self.botao_adicionar.configure(text="Salvar")
        self.dica_edicao.configure(text="Editando a peça destacada. Enter salva, Esc cancela.")
        self.dica_edicao.pack(anchor="w", padx=14, pady=(0, 10))
        self.campo_comprimento.focus()
        self._desenhar_pecas()

    def _cancelar_edicao(self):
        self.indice_editando = None
        self.botao_adicionar.configure(text="Adicionar")
        self.dica_edicao.pack_forget()
        self._preencher(self.campo_comprimento, "")
        self._preencher(self.campo_quantidade, "")
        self._desenhar_pecas()

    def _remover_peca(self, indice):
        del self.pecas[indice]
        if self.indice_editando is not None:
            self._cancelar_edicao()
        self.dados_mudaram()

    @staticmethod
    def _preencher(campo, texto):
        """Troca o texto de um campo."""
        campo.delete(0, "end")
        if texto:
            campo.insert(0, texto)
        elif campo.focus_get() is not campo:
            # O texto de dica cinza ("Comprimento", "Qtd") só volta sozinho
            # quando o campo perde o foco; aqui pedimos para mostrar já.
            campo._activate_placeholder()

    # -----------------------------------------------------------------------
    # Sobras
    # -----------------------------------------------------------------------
    def _desenhar_sobras(self):
        """Apaga e recria as "etiquetas" das sobras, 3 por linha."""
        for filho in self.lista_sobras.winfo_children():
            filho.destroy()
        if not self.sobras:
            ctk.CTkLabel(self.lista_sobras, text="Nenhuma sobra.", font=fonte(12),
                         text_color=COR_TEXTO_FRACO).grid(row=0, column=0, sticky="w", padx=4, pady=8)
            return
        por_linha = 3
        for indice, sobra in enumerate(self.sobras):
            etiqueta = ctk.CTkFrame(self.lista_sobras, fg_color=COR_CHIP, corner_radius=14)
            # divmod devolve (divisão inteira, resto): define linha e coluna.
            linha, coluna = divmod(indice, por_linha)
            etiqueta.grid(row=linha, column=coluna, padx=4, pady=4, sticky="w")
            ctk.CTkLabel(etiqueta, text=f"{formatar_mm(sobra)} mm", font=fonte(13),
                         text_color=COR_TEXTO, height=28).pack(side="left", padx=(12, 0))
            ctk.CTkButton(etiqueta, text="×", width=24, height=24, font=fonte(14),
                          fg_color="transparent", hover_color="#FEE2E2",
                          text_color=COR_TEXTO_FRACO, corner_radius=12,
                          command=lambda i=indice: self._remover_sobra(i)
                          ).pack(side="left", padx=(2, 4))

    def _adicionar_sobra(self):
        texto = self.campo_sobra.get()
        # re.split quebra o texto em pedaços separados por ";" ou espaços.
        # (Não usamos vírgula como separador porque ela é o decimal.)
        pedacos = [p for p in re.split(r"[;\s]+", texto) if p]
        if not pedacos:
            return
        try:
            valores = [ler_numero(p, "Sobra") for p in pedacos]
            if any(v <= 0 for v in valores):
                raise ValueError("Sobra: o comprimento deve ser maior que zero.")
        except ValueError as erro:
            messagebox.showerror("Valor inválido", str(erro))
            return
        self.sobras.extend(valores)
        self._preencher(self.campo_sobra, "")
        self.dados_mudaram()

    def _remover_sobra(self, indice):
        del self.sobras[indice]
        self.dados_mudaram()

    # -----------------------------------------------------------------------
    # Mudanças e dados para o cálculo
    # -----------------------------------------------------------------------
    def dados_mudaram(self):
        """
        Chamada sempre que peças, sobras ou barra mudam: redesenha as listas,
        apaga o resultado antigo (não vale mais) e atualiza a lista de perfis.
        """
        self._desenhar_pecas()
        self._desenhar_sobras()
        self.limpar_resultado()
        self.app.atualizar_lista_perfis()

    def esta_vazio(self) -> bool:
        return not self.pecas and not self.sobras

    def resumo_curto(self) -> str:
        """Texto da lista da esquerda, ex.: "18 peças · 3 medidas"."""
        total = sum(qtd for _, qtd in self.pecas)
        medidas = len({comp for comp, _ in self.pecas})   # {} = conjunto, sem repetidos
        return (f"{total} {'peça' if total == 1 else 'peças'} · "
                f"{medidas} {'medida' if medidas == 1 else 'medidas'}")

    def obter_dados(self):
        """Devolve (comprimento_barra, sobras, pecas) prontos para o cálculo."""
        barra = ler_numero(self.campo_barra.get(), "Barra nova")
        pecas = [(comp, qtd) for comp, qtd in self.pecas]
        return barra, list(self.sobras), pecas

    # -----------------------------------------------------------------------
    # Resultado
    # -----------------------------------------------------------------------
    def limpar_resultado(self, mensagem="Clique em Calcular para ver o plano deste perfil."):
        self.resultado = None
        self.mensagem_resultado = mensagem
        for filho in self.quadro_resumo.winfo_children():
            filho.destroy()
        for filho in self.quadro_erros.winfo_children():
            filho.destroy()
        self._desenhar_barras()

    def mostrar_resultado(self, resultado: ResultadoPerfil):
        self.limpar_resultado()
        self.resultado = resultado

        # Resumo à direita: "2 barras novas   2 sobras usadas   Aproveitamento 86,3%"
        def numero_e_texto(numero, texto, cor=COR_TEXTO):
            ctk.CTkLabel(self.quadro_resumo, text=numero, font=fonte(13, True),
                         text_color=cor).pack(side="left", padx=(16, 4))
            ctk.CTkLabel(self.quadro_resumo, text=texto, font=fonte(13),
                         text_color=COR_TEXTO_FRACO).pack(side="left")

        numero_e_texto(str(resultado.barras_novas_usadas), "barras novas")
        numero_e_texto(str(resultado.sobras_usadas), "sobras usadas")
        ctk.CTkLabel(self.quadro_resumo, text="Aproveitamento", font=fonte(13),
                     text_color=COR_TEXTO_FRACO).pack(side="left", padx=(16, 4))
        ctk.CTkLabel(self.quadro_resumo, text=f"{resultado.aproveitamento:.1f}%".replace(".", ","),
                     font=fonte(13, True), text_color=COR_VERDE).pack(side="left")

        # Peças que não couberam, em vermelho embaixo do desenho.
        for mensagem in resultado.mensagens_erro():
            ctk.CTkLabel(self.quadro_erros, text=f"Atenção: {mensagem}", font=fonte(12, True),
                         text_color=COR_ERRO, anchor="w", justify="left",
                         wraplength=800).pack(fill="x", padx=4, pady=2)

        self._desenhar_barras()

    def _desenhar_barras(self):
        """Desenha uma linha por barra no canvas, no estilo do resultado."""
        tela = self.desenho
        tela.delete("all")   # apaga o desenho anterior
        largura = max(tela.winfo_width(), 400)

        if self.resultado is None or not self.resultado.barras:
            texto = self.mensagem_resultado if self.resultado is None else "Nenhuma barra usada."
            tela.configure(height=40)
            tela.create_text(4, 20, text=texto, anchor="w", fill=COR_TEXTO_FRACO,
                             font=(FAMILIA, 11))
            return

        barras = self.resultado.barras
        altura_linha = 36
        altura_barra = 24
        tela.configure(height=len(barras) * altura_linha + 4)

        fonte_negrito = tkfont.Font(family=FAMILIA, size=10, weight="bold")
        fonte_normal = tkfont.Font(family=FAMILIA, size=10)
        fonte_peca = tkfont.Font(family=FAMILIA, size=9)

        x_inicio = 120                 # espaço para "Barra 1 · 6000"
        x_fim = largura - 90           # espaço para "sobra 244" à direita
        maior = max(b.comprimento for b in barras)
        escala = (x_fim - x_inicio) / maior   # pixels por milímetro

        numero_nova = 0
        for i, barra in enumerate(barras):
            y_meio = i * altura_linha + altura_linha / 2
            y0 = y_meio - altura_barra / 2
            y1 = y_meio + altura_barra / 2

            # Título da linha: "Sobra · 2300" ou "Barra 1 · 6000".
            if barra.origem == ORIGEM_NOVA:
                numero_nova += 1
                titulo = f"Barra {numero_nova}"
            else:
                titulo = "Sobra"
            tela.create_text(4, y_meio, text=titulo, anchor="w", fill=COR_TEXTO, font=fonte_negrito)
            tela.create_text(4 + fonte_negrito.measure(titulo), y_meio,
                             text=f" · {formatar_mm(barra.comprimento)}", anchor="w",
                             fill=COR_TEXTO_FRACO, font=fonte_normal)

            # Peças: retângulos azul-acinzentados com a medida escrita.
            x = x_inicio
            # zip() anda nas duas listas juntas: cada peça com o seu kerf.
            for peca, kerf in zip(barra.pecas, barra.kerfs_por_peca()):
                w = peca * escala
                # "- 2" deixa um respiro branco entre as peças (o corte).
                tela.create_rectangle(x, y0, x + max(w - 2, 1), y1, fill=COR_PECA, outline="")
                texto = formatar_mm(peca)
                if fonte_peca.measure(texto) + 6 <= w:
                    tela.create_text(x + w / 2, y_meio, text=texto, fill=COR_PECA_TEXTO,
                                     font=fonte_peca)
                x += w + kerf * escala

            # Sobra final: listras diagonais.
            w_sobra = max(barra.sobra_final, 0) * escala
            if w_sobra >= 1:
                self._hachurar(x, y0, x + w_sobra, y1)
                x += w_sobra

            # Perda no fim: bloco cinza.
            w_perda = min(barra.perda_fim, barra.comprimento) * escala
            if w_perda >= 1:
                tela.create_rectangle(x, y0, x + w_perda, y1, fill=COR_PERDA, outline="")
                if fonte_peca.measure("perda") + 6 <= w_perda:
                    tela.create_text(x + w_perda / 2, y_meio, text="perda", fill=COR_BRANCO,
                                     font=fonte_peca)

            # Texto à direita: "sobra 244".
            tela.create_text(largura - 6, y_meio,
                             text=f"sobra {formatar_mm(round(barra.sobra_final, 1))}",
                             anchor="e", fill=COR_TEXTO_FRACO, font=fonte_normal)

    def _hachurar(self, x0, y0, x1, y1, passo=6):
        """
        Desenha listras diagonais (/) dentro do retângulo (x0, y0)-(x1, y1).
        Cada listra sobe 45 graus; cortamos as pontas que sairiam do retângulo.
        """
        altura = y1 - y0
        inicio = x0 - altura
        while inicio < x1:
            # Ponto de baixo (xa, y1) e de cima (xb, y0) da listra.
            xa, ya = inicio, y1
            xb, yb = inicio + altura, y0
            if xa < x0:                       # corta a parte à esquerda
                ya -= x0 - xa
                xa = x0
            if xb > x1:                       # corta a parte à direita
                yb += xb - x1
                xb = x1
            if xb > xa:
                self.desenho.create_line(xa, ya, xb, yb, fill=COR_HACHURA, width=1.5)
            inicio += passo


# ===========================================================================
# Aplicativo: a janela principal.
# ===========================================================================
class Aplicativo(ctk.CTk):

    def __init__(self):
        super().__init__(fg_color=COR_FUNDO)
        self.title("Plano de Corte")
        self.geometry("1280x820")
        self.minsize(1100, 700)

        self.paineis: list[PainelPerfil] = []    # um por perfil, na ordem da lista
        self.itens: list[ItemPerfil] = []        # itens da lista da esquerda
        self.selecionado: PainelPerfil | None = None
        self.contador_perfis = 0

        self._montar_cabecalho()
        self._montar_corpo()
        self.adicionar_perfil()   # começa com um perfil vazio

    # -----------------------------------------------------------------------
    # Montagem da tela
    # -----------------------------------------------------------------------
    def _montar_cabecalho(self):
        cabecalho = ctk.CTkFrame(self, fg_color=COR_BRANCO, corner_radius=0)
        cabecalho.pack(fill="x")
        # Linha fina embaixo do cabeçalho.
        ctk.CTkFrame(self, height=1, fg_color=COR_BORDA, corner_radius=0).pack(fill="x")

        titulo = ctk.CTkFrame(cabecalho, fg_color="transparent")
        titulo.pack(side="left", padx=(20, 24), pady=12)
        ctk.CTkLabel(titulo, text="Plano de Corte", font=fonte(17, True),
                     text_color=COR_TEXTO, height=22).pack(anchor="w")
        ctk.CTkLabel(titulo, text="Nesting linear de perfis", font=fonte(11),
                     text_color=COR_TEXTO_FRACO, height=14).pack(anchor="w")

        quadro, self.campo_projeto = campo_com_rotulo(cabecalho, "Projeto / obra", 300,
                                                      dica="Nome da obra (vai no relatório)")
        quadro.pack(side="left", pady=10)
        quadro, self.campo_kerf = campo_com_rotulo(cabecalho, "Corte (kerf) mm", 100, KERF_PADRAO)
        quadro.pack(side="left", padx=12, pady=10)
        quadro, self.campo_perda = campo_com_rotulo(cabecalho, "Perda no fim mm", 100,
                                                    PERDA_FIM_PADRAO)
        quadro.pack(side="left", pady=10)
        # Mudar kerf ou perda invalida todos os resultados calculados.
        for campo in (self.campo_kerf, self.campo_perda):
            campo.bind("<KeyRelease>", lambda evento: self._limpar_todos_resultados())

        # Botões à direita (o primeiro com side="right" fica mais à direita).
        ctk.CTkButton(cabecalho, text="Gerar PDF", width=120, height=36, font=fonte(13, True),
                      fg_color=COR_ESCURA, hover_color="#111827", corner_radius=6,
                      command=self.gerar_pdf).pack(side="right", padx=(8, 20))
        ctk.CTkButton(cabecalho, text="Calcular", width=110, height=36, font=fonte(13, True),
                      fg_color=COR_DESTAQUE, hover_color=COR_DESTAQUE_ESCURO, corner_radius=6,
                      command=self.calcular).pack(side="right", padx=8)
        botao_contorno(cabecalho, "↓  Importar CSV", self.importar_csv, cor=COR_TEXTO,
                       largura=140).pack(side="right")

    def _montar_corpo(self):
        corpo = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        corpo.pack(fill="both", expand=True)

        # ----- Coluna da esquerda: lista de perfis -----
        lateral = ctk.CTkFrame(corpo, fg_color=COR_BRANCO, corner_radius=0, width=230)
        lateral.pack(side="left", fill="y")
        lateral.pack_propagate(False)   # mantém a largura fixa de 230
        ctk.CTkFrame(corpo, width=1, fg_color=COR_BORDA, corner_radius=0).pack(side="left", fill="y")

        ctk.CTkLabel(lateral, text="PERFIS", font=fonte(11, True), text_color=COR_TEXTO_FRACO,
                     anchor="w").pack(fill="x", padx=18, pady=(16, 6))
        self.lista_perfis = lista_rolavel(lateral)
        self.lista_perfis.pack(fill="both", expand=True, padx=(8, 4))
        ctk.CTkButton(lateral, text="+ Adicionar perfil", height=36, font=fonte(13),
                      fg_color="transparent", hover_color=COR_FUNDO, text_color=COR_TEXTO,
                      border_width=1, border_color="#D1D5DB", corner_radius=6,
                      command=self.adicionar_perfil).pack(fill="x", padx=14, pady=14)

        # ----- Área da direita: o painel do perfil selecionado -----
        self.area = ctk.CTkFrame(corpo, fg_color="transparent", corner_radius=0)
        self.area.pack(side="left", fill="both", expand=True, padx=20, pady=16)

    # -----------------------------------------------------------------------
    # Perfis
    # -----------------------------------------------------------------------
    def _proximo_nome_livre(self) -> str:
        """Gera "Perfil 1", "Perfil 2"... pulando nomes que já existem."""
        while True:
            self.contador_perfis += 1
            nome = f"Perfil {self.contador_perfis}"
            if self._achar_perfil(nome) is None:
                return nome

    def _achar_perfil(self, nome: str) -> PainelPerfil | None:
        """Procura um perfil pelo nome, ignorando maiúsculas e espaços (D3)."""
        alvo = normalizar_nome(nome)
        for painel in self.paineis:
            if normalizar_nome(painel.nome) == alvo:
                return painel
        return None

    def adicionar_perfil(self, nome: str | None = None) -> PainelPerfil:
        if nome is None:
            nome = self._proximo_nome_livre()
        painel = PainelPerfil(self.area, self, nome)
        self.paineis.append(painel)
        self.selecionar(painel)
        return painel

    def selecionar(self, painel: PainelPerfil):
        """Mostra o painel escolhido e esconde o anterior."""
        if self.selecionado is not None and self.selecionado is not painel:
            self.selecionado._confirmar_nome()   # salva nome digitado sem Enter
            self.selecionado.pack_forget()
        self.selecionado = painel
        painel.pack(fill="both", expand=True)
        self.atualizar_lista_perfis()

    def remover_perfil(self, painel: PainelPerfil):
        if not painel.esta_vazio():
            confirmar = messagebox.askyesno(
                "Excluir perfil", f"Excluir o perfil \"{painel.nome}\" e todas as suas peças?")
            if not confirmar:
                return
        indice = self.paineis.index(painel)
        self.paineis.remove(painel)
        painel.destroy()
        self.selecionado = None
        if not self.paineis:
            self.contador_perfis = 0
            self.adicionar_perfil()   # sempre deixa pelo menos um perfil
        else:
            # Seleciona o vizinho (o de cima, ou o primeiro).
            self.selecionar(self.paineis[max(indice - 1, 0)])

    def renomear_perfil(self, painel: PainelPerfil, novo: str) -> str | None:
        """
        Chamada pelo PainelPerfil quando o nome muda.
        Devolve None se deu certo, ou um texto explicando o problema.
        """
        if painel not in self.paineis:
            return None   # o perfil acabou de ser excluído: nada a fazer
        if novo == "":
            return "O nome do perfil não pode ficar vazio."
        outro = self._achar_perfil(novo)
        if outro is not None and outro is not painel:
            return f"Já existe um perfil chamado \"{outro.nome}\"."
        painel.nome = novo
        self.atualizar_lista_perfis()
        return None

    def atualizar_lista_perfis(self):
        """Recria/atualiza os itens da lista da esquerda."""
        # Cria itens que faltam e apaga os que sobram.
        while len(self.itens) < len(self.paineis):
            item = ItemPerfil(self.lista_perfis, ao_clicar=lambda: None)
            item.pack(fill="x", pady=2)
            self.itens.append(item)
        while len(self.itens) > len(self.paineis):
            self.itens.pop().destroy()
        # Liga cada item ao seu painel e atualiza textos e cores.
        for item, painel in zip(self.itens, self.paineis):
            for elemento in (item, item.rotulo_nome, item.rotulo_info):
                elemento.bind("<Button-1>", lambda evento, p=painel: self.selecionar(p))
            item.atualizar(painel.nome, painel.resumo_curto(), painel is self.selecionado)

    # -----------------------------------------------------------------------
    # Calcular
    # -----------------------------------------------------------------------
    def _limpar_todos_resultados(self):
        for painel in self.paineis:
            painel.limpar_resultado()

    def _ler_configuracoes(self):
        kerf = ler_numero(self.campo_kerf.get(), "Kerf")
        perda = ler_numero(self.campo_perda.get(), "Perda no fim")
        return kerf, perda

    def calcular(self) -> list[ResultadoPerfil] | None:
        """
        Calcula todos os perfis que têm peças e mostra o resultado de cada um
        no seu painel. Se algum campo estiver errado, mostra a mensagem, abre
        o perfil com problema e devolve None.
        """
        if self.selecionado is not None:
            self.selecionado._confirmar_nome()

        try:
            kerf, perda = self._ler_configuracoes()
        except ValueError as erro:
            messagebox.showerror("Configuração inválida", str(erro))
            return None

        resultados = []
        for painel in self.paineis:
            # try/except: se der ValueError (valor inválido) dentro do "try",
            # o programa NÃO fecha; ele pula para o "except".
            try:
                barra, sobras, pecas = painel.obter_dados()
                if not pecas:
                    painel.limpar_resultado("Este perfil não tem peças.")
                    continue
                resultado = calcular_perfil(painel.nome, barra, sobras, pecas, kerf, perda)
            except ValueError as erro:
                self.selecionar(painel)
                messagebox.showerror("Valor inválido", f"Perfil \"{painel.nome}\": {erro}")
                return None
            painel.mostrar_resultado(resultado)
            resultados.append(resultado)

        if not resultados:
            messagebox.showinfo("Calcular", "Nenhum perfil tem peças cadastradas.")
            return None

        # Avisa se alguma peça não coube (também aparece em vermelho no painel).
        erros = [msg for r in resultados for msg in r.mensagens_erro()]
        if erros:
            messagebox.showwarning("Peças que não couberam", "\n\n".join(erros))
        return resultados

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
            if sys.platform == "win32":
                os.startfile(caminho)   # abre no leitor de PDF (só existe no Windows)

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

        # Se só existe o perfil inicial e ele está vazio, ele é removido para
        # não sobrar um "Perfil 1" vazio no meio dos importados.
        if len(self.paineis) == 1 and self.paineis[0].esta_vazio():
            vazio = self.paineis[0]
            if self._achar_perfil(linhas[0].perfil) is not vazio:
                self.paineis.remove(vazio)
                vazio.destroy()
                self.selecionado = None

        novos = []
        primeiro = None
        for linha in linhas:
            painel = self._achar_perfil(linha.perfil)
            if painel is None:
                painel = self.adicionar_perfil(linha.perfil)
                novos.append(linha.perfil)
            painel.adicionar_peca(linha.comprimento, linha.quantidade)
            primeiro = primeiro or painel
        self.selecionar(primeiro)

        total = sum(l.quantidade for l in linhas)
        texto = f"{total} peças importadas ({len(linhas)} linhas)."
        if novos:
            texto += "\n\nPerfis criados:\n- " + "\n- ".join(novos)
        texto += "\n\nConfira o comprimento da barra nova de cada perfil."
        messagebox.showinfo("Importação concluída", texto)


def iniciar():
    """Cria a janela e a mantém aberta até o usuário fechar."""
    ctk.set_appearance_mode("light")      # tema claro
    app = Aplicativo()
    app.mainloop()   # "laço principal": fica esperando cliques e teclas
