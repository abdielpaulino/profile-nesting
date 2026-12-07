"""
relatorio_pdf.py — Gera o relatório do plano de corte em PDF (A4).

Recebe os resultados já calculados pelo nesting.py e só DESENHA. Não faz
nenhuma conta de corte aqui.

Usamos a biblioteca reportlab no modo "canvas": é como desenhar numa folha
com coordenadas. Atenção: no reportlab o ponto (0, 0) fica no canto
INFERIOR esquerdo da página, e o y cresce para CIMA. Por isso vamos
"descendo" a posição y conforme escrevemos.

Unidades: o reportlab trabalha em "pontos" (1 ponto = 1/72 de polegada).
A constante "mm" converte: 10 * mm = 10 milímetros na folha.
"""

from datetime import date

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import simpleSplit  # quebra texto longo em linhas
from reportlab.pdfgen import canvas

from nesting import ORIGEM_NOVA, ResultadoPerfil, formatar_mm

# ---------------------------------------------------------------------------
# Medidas e estilo da página. Mude aqui para ajustar o visual.
# ---------------------------------------------------------------------------
LARGURA_PAGINA, ALTURA_PAGINA = A4      # 210 x 297 mm
MARGEM = 15 * mm
LARGURA_UTIL = LARGURA_PAGINA - 2 * MARGEM

ALTURA_BARRA = 14 * mm                  # altura do retângulo de cada barra
FONTE = "Helvetica"                     # fontes que já vêm no PDF
FONTE_NEGRITO = "Helvetica-Bold"

COR_PECA = colors.white
COR_SOBRA = colors.Color(0.85, 0.85, 0.85)   # cinza claro (com hachura)
COR_PERDA = colors.Color(0.35, 0.35, 0.35)   # cinza escuro
COR_ERRO = colors.Color(0.75, 0, 0)          # vermelho escuro
COR_TITULO_PERFIL = colors.Color(0.88, 0.88, 0.88)


def gerar_pdf(
    caminho: str,
    projeto: str,
    kerf: float,
    perda_fim: float,
    resultados: list[ResultadoPerfil],
    data: date | None = None,
) -> None:
    """
    Cria o arquivo PDF em "caminho".

    Parâmetros:
        caminho: onde salvar, ex.: "C:/Users/voce/Desktop/plano.pdf".
        projeto: nome do projeto/obra.
        kerf, perda_fim: valores usados no cálculo (vão no cabeçalho).
        resultados: lista de ResultadoPerfil (um por perfil).
        data: data do relatório; se não informar, usa a data de hoje.
    """
    if data is None:
        data = date.today()
    relatorio = _Relatorio(caminho, projeto, kerf, perda_fim, data)
    relatorio.desenhar(resultados)


class _Relatorio:
    """
    Guarda o "estado" enquanto o PDF é desenhado: o canvas (a folha),
    a posição y atual e o número da página.
    """

    def __init__(self, caminho, projeto, kerf, perda_fim, data):
        self.c = canvas.Canvas(caminho, pagesize=A4)
        self.c.setTitle(f"Plano de corte - {projeto}")
        self.projeto = projeto or "(sem nome)"
        self.kerf = kerf
        self.perda_fim = perda_fim
        self.data_txt = data.strftime("%d/%m/%Y")   # ex.: 04/12/2026
        self.pagina = 1
        self.y = ALTURA_PAGINA - MARGEM               # começa no topo

    # -----------------------------------------------------------------------
    # Estrutura geral
    # -----------------------------------------------------------------------
    def desenhar(self, resultados):
        """Desenha o relatório inteiro e salva o arquivo."""
        self._cabecalho_completo()
        self._legenda()
        for resultado in resultados:
            self._perfil(resultado)
        self._rodape()
        self.c.save()   # grava o arquivo no disco

    def _nova_pagina(self):
        """Fecha a página atual e começa outra, com um cabeçalho resumido."""
        self._rodape()
        self.c.showPage()
        self.pagina += 1
        self.y = ALTURA_PAGINA - MARGEM
        self._cabecalho_resumido()

    def _garantir_espaco(self, altura):
        """Se não couber "altura" na página atual, pula para a próxima."""
        if self.y - altura < MARGEM + 8 * mm:   # 8 mm reservados ao rodapé
            self._nova_pagina()

    # -----------------------------------------------------------------------
    # Cabeçalho, legenda e rodapé
    # -----------------------------------------------------------------------
    def _cabecalho_completo(self):
        c = self.c
        c.setFont(FONTE_NEGRITO, 20)
        c.drawString(MARGEM, self.y - 7 * mm, "PLANO DE CORTE")
        c.setFont(FONTE_NEGRITO, 14)
        c.drawString(MARGEM, self.y - 15 * mm, f"Projeto: {self.projeto}")
        c.setFont(FONTE, 12)
        c.drawString(
            MARGEM,
            self.y - 22 * mm,
            f"Data: {self.data_txt}     Kerf (desconto do corte): {formatar_mm(self.kerf)} mm"
            f"     Perda no fim da barra: {formatar_mm(self.perda_fim)} mm",
        )
        self.y -= 26 * mm
        self._linha_horizontal()

    def _cabecalho_resumido(self):
        c = self.c
        c.setFont(FONTE, 10)
        c.drawString(
            MARGEM,
            self.y - 4 * mm,
            f"Plano de corte - {self.projeto} - {self.data_txt} - "
            f"kerf {formatar_mm(self.kerf)} mm - perda no fim {formatar_mm(self.perda_fim)} mm",
        )
        self.y -= 7 * mm
        self._linha_horizontal()

    def _linha_horizontal(self):
        self.c.setLineWidth(1)
        self.c.setStrokeColor(colors.black)
        self.c.line(MARGEM, self.y, LARGURA_PAGINA - MARGEM, self.y)
        self.y -= 5 * mm

    def _legenda(self):
        """Quadradinhos explicando as cores do desenho."""
        c = self.c
        x = MARGEM
        y = self.y - 5 * mm
        lado = 5 * mm
        itens = [("Peça", "peca"), ("Sobra final", "sobra"), ("Perda no fim", "perda")]
        c.setFont(FONTE, 11)
        c.drawString(x, y + 1.2 * mm, "Legenda:")
        x += 20 * mm
        for texto, tipo in itens:
            self._retangulo(tipo, x, y, lado, lado)
            c.setFillColor(colors.black)
            c.drawString(x + lado + 2 * mm, y + 1.2 * mm, texto)
            x += lado + 2 * mm + c.stringWidth(texto, FONTE, 11) + 10 * mm
        # Explica a linha preta grossa entre as peças.
        c.setLineWidth(2)
        c.line(x, y, x, y + lado)
        c.drawString(x + 2 * mm, y + 1.2 * mm, "Corte (kerf)")
        self.y -= 12 * mm

    def _rodape(self):
        c = self.c
        c.setFont(FONTE, 9)
        c.setFillColor(colors.black)
        c.drawString(MARGEM, MARGEM - 5 * mm, f"{self.projeto} - {self.data_txt}")
        c.drawRightString(LARGURA_PAGINA - MARGEM, MARGEM - 5 * mm, f"Página {self.pagina}")

    # -----------------------------------------------------------------------
    # Um perfil: título, resumo, erros e as barras
    # -----------------------------------------------------------------------
    def _perfil(self, r: ResultadoPerfil):
        c = self.c
        # Reserva espaço para o título, o resumo e pelo menos a primeira barra,
        # para o título nunca ficar sozinho no fim da página.
        self._garantir_espaco(60 * mm)

        # Faixa cinza com o nome do perfil.
        c.setFillColor(COR_TITULO_PERFIL)
        c.rect(MARGEM, self.y - 9 * mm, LARGURA_UTIL, 9 * mm, stroke=0, fill=1)
        c.setFillColor(colors.black)
        c.setFont(FONTE_NEGRITO, 15)
        c.drawString(MARGEM + 2 * mm, self.y - 6.5 * mm, f"Perfil: {r.nome}")
        self.y -= 15 * mm

        # Resumo do perfil.
        total_pecas = sum(len(b.pecas) for b in r.barras)
        c.setFont(FONTE, 12)
        c.drawString(
            MARGEM,
            self.y,
            f"Barra nova: {formatar_mm(r.comprimento_barra_nova)} mm     "
            f"Barras novas usadas: {r.barras_novas_usadas}     "
            f"Sobras usadas: {r.sobras_usadas}",
        )
        self.y -= 6 * mm
        c.drawString(
            MARGEM,
            self.y,
            f"Peças cortadas: {total_pecas}     "
            f"Aproveitamento: {r.aproveitamento:.1f}%".replace(".", ","),
        )
        self.y -= 8 * mm

        # Peças que não couberam: em vermelho, para chamar atenção.
        for mensagem in r.mensagens_erro():
            linhas = simpleSplit(f"ATENÇÃO: {mensagem}", FONTE_NEGRITO, 11, LARGURA_UTIL)
            self._garantir_espaco(len(linhas) * 5 * mm + 2 * mm)
            c.setFillColor(COR_ERRO)
            c.setFont(FONTE_NEGRITO, 11)
            for linha in linhas:
                c.drawString(MARGEM, self.y, linha)
                self.y -= 5 * mm
            c.setFillColor(colors.black)
        if r.tem_erro:
            self.y -= 3 * mm

        if not r.barras:
            c.setFont(FONTE, 12)
            c.drawString(MARGEM, self.y, "Nenhuma barra usada neste perfil.")
            self.y -= 10 * mm
            return

        # Escala: a MAIOR barra do perfil ocupa a largura toda; as outras
        # ficam proporcionais. Assim dá para comparar os tamanhos.
        maior = max(b.comprimento for b in r.barras)
        escala = LARGURA_UTIL / maior   # pontos por milímetro de barra

        for numero, barra in enumerate(r.barras, start=1):
            self._barra(numero, barra, escala)

        self.y -= 4 * mm

    # -----------------------------------------------------------------------
    # Uma barra: título, desenho e a linha com os detalhes
    # -----------------------------------------------------------------------
    def _barra(self, numero, barra, escala):
        c = self.c
        texto_detalhe = self._texto_detalhe(barra)
        linhas_detalhe = simpleSplit(texto_detalhe, FONTE, 10, LARGURA_UTIL)
        altura_total = 7 * mm + ALTURA_BARRA + len(linhas_detalhe) * 4.5 * mm + 5 * mm
        self._garantir_espaco(altura_total)

        # Título da barra, ex.: "Barra 1 - NOVA 6000 mm"
        origem = "NOVA" if barra.origem == ORIGEM_NOVA else "SOBRA"
        c.setFont(FONTE_NEGRITO, 12)
        c.setFillColor(colors.black)
        c.drawString(
            MARGEM, self.y - 4 * mm,
            f"Barra {numero} - {origem} {formatar_mm(barra.comprimento)} mm",
        )
        self.y -= 7 * mm

        # Desenho da barra, da esquerda para a direita.
        y_barra = self.y - ALTURA_BARRA
        x = MARGEM
        # zip() anda nas duas listas juntas: cada peça com o seu kerf
        # (a última peça pode ter kerf 0, se terminar no fim da barra).
        for peca, kerf in zip(barra.pecas, barra.kerfs_por_peca()):
            largura = peca * escala
            self._retangulo("peca", x, y_barra, largura, ALTURA_BARRA)
            self._texto_no_meio(formatar_mm(peca), x, y_barra, largura, colors.black)
            x += largura
            # Corte (kerf): linha preta grossa. A largura real do kerf
            # costuma ser pequena demais para ver, então desenhamos com
            # pelo menos 1,5 ponto de espessura.
            largura_kerf = kerf * escala
            if kerf > 0:
                c.setStrokeColor(colors.black)
                c.setLineWidth(max(1.5, largura_kerf))
                meio = x + largura_kerf / 2
                c.line(meio, y_barra, meio, y_barra + ALTURA_BARRA)
            x += largura_kerf

        # Sobra final (hachurada).
        largura_sobra = barra.sobra_final * escala
        if largura_sobra > 0.5:
            self._retangulo("sobra", x, y_barra, largura_sobra, ALTURA_BARRA)
            self._texto_no_meio(
                f"sobra {formatar_mm(barra.sobra_final)}", x, y_barra, largura_sobra,
                colors.black, fundo=colors.white,
            )
            x += largura_sobra

        # Perda no fim (cinza escuro, texto branco).
        largura_perda = min(barra.perda_fim, barra.comprimento) * escala
        if largura_perda > 0.5:
            self._retangulo("perda", x, y_barra, largura_perda, ALTURA_BARRA)
            self._texto_no_meio(
                f"perda {formatar_mm(barra.perda_fim)}", x, y_barra, largura_perda,
                colors.white,
            )

        # Contorno da barra inteira, mais grosso.
        c.setStrokeColor(colors.black)
        c.setLineWidth(1.5)
        c.rect(MARGEM, y_barra, barra.comprimento * escala, ALTURA_BARRA, stroke=1, fill=0)

        self.y = y_barra - 5 * mm

        # Linha(s) de detalhe embaixo do desenho.
        c.setFont(FONTE, 10)
        c.setFillColor(colors.black)
        for linha in linhas_detalhe:
            c.drawString(MARGEM, self.y, linha)
            self.y -= 4.5 * mm
        self.y -= 3 * mm

    def _texto_detalhe(self, barra) -> str:
        """
        Monta o texto com as peças em ordem de corte, juntando as iguais:
        [1200, 1200, 750] vira "2x 1200 + 750".
        """
        grupos = []   # lista de [comprimento, quantidade]
        for peca in barra.pecas:
            # As peças já estão em ordem decrescente, então as iguais ficam
            # juntas: basta comparar com o último grupo.
            if grupos and grupos[-1][0] == peca:
                grupos[-1][1] += 1
            else:
                grupos.append([peca, 1])
        partes = [
            formatar_mm(comp) if qtd == 1 else f"{qtd}x {formatar_mm(comp)}"
            for comp, qtd in grupos
        ]
        return (
            f"Peças: {' + '.join(partes)}  |  "
            f"Kerf total: {formatar_mm(barra.kerf_total)} mm  |  "
            f"Perda no fim: {formatar_mm(barra.perda_fim)} mm  |  "
            f"Sobra final: {formatar_mm(round(barra.sobra_final, 1))} mm"
        )

    # -----------------------------------------------------------------------
    # Desenhos básicos
    # -----------------------------------------------------------------------
    def _retangulo(self, tipo, x, y, largura, altura):
        """Desenha um retângulo no estilo de "peca", "sobra" ou "perda"."""
        c = self.c
        c.saveState()   # guarda cores/espessuras atuais para restaurar depois
        c.setStrokeColor(colors.black)
        c.setLineWidth(0.8)
        if tipo == "peca":
            c.setFillColor(COR_PECA)
            c.rect(x, y, largura, altura, stroke=1, fill=1)
        elif tipo == "perda":
            c.setFillColor(COR_PERDA)
            c.rect(x, y, largura, altura, stroke=1, fill=1)
        elif tipo == "sobra":
            c.setFillColor(COR_SOBRA)
            c.rect(x, y, largura, altura, stroke=1, fill=1)
            # Hachura: linhas diagonais "recortadas" (clip) dentro do retângulo.
            caminho = c.beginPath()
            caminho.rect(x, y, largura, altura)
            c.clipPath(caminho, stroke=0, fill=0)
            c.setLineWidth(0.5)
            c.setStrokeColor(colors.Color(0.45, 0.45, 0.45))
            passo = 2.5 * mm
            inicio = x - altura
            while inicio < x + largura:
                c.line(inicio, y, inicio + altura, y + altura)
                inicio += passo
        c.restoreState()

    def _texto_no_meio(self, texto, x, y, largura, cor, fundo=None):
        """
        Escreve o texto centralizado num pedaço da barra.
        - Se couber deitado, escreve deitado (fonte grande).
        - Se não couber deitado mas a peça for larga o bastante, escreve em pé.
        - Se for estreita demais, não escreve (a medida aparece na linha de
          detalhe embaixo da barra).
        """
        c = self.c
        tamanho = 12
        largura_texto = c.stringWidth(texto, FONTE_NEGRITO, tamanho)
        c.saveState()
        c.setFont(FONTE_NEGRITO, tamanho)
        if largura_texto + 2 * mm <= largura:
            if fundo is not None:
                # Fundo branco atrás do texto para ler bem sobre a hachura.
                c.setFillColor(fundo)
                c.rect(x + (largura - largura_texto) / 2 - 1 * mm, y + ALTURA_BARRA / 2 - 2.5 * mm,
                       largura_texto + 2 * mm, 5.5 * mm, stroke=0, fill=1)
            c.setFillColor(cor)
            c.drawCentredString(x + largura / 2, y + ALTURA_BARRA / 2 - 1.5 * mm, texto)
        else:
            tamanho = 9
            largura_texto = c.stringWidth(texto, FONTE_NEGRITO, tamanho)
            if largura >= tamanho + 2 and largura_texto + 2 * mm <= ALTURA_BARRA:
                # Gira o sistema de coordenadas 90 graus para escrever em pé.
                c.setFont(FONTE_NEGRITO, tamanho)
                c.setFillColor(cor)
                c.translate(x + largura / 2 + tamanho / 3, y + ALTURA_BARRA / 2)
                c.rotate(90)
                c.drawCentredString(0, 0, texto)
        c.restoreState()
