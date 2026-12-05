"""
importar_csv.py — Lê o arquivo CSV com a lista de peças.

Formato esperado (separado por ponto e vírgula):

    perfil;comprimento;quantidade
    Tubo 20x20;1200;3
    Viga W150;2500,5;1

- A primeira linha (cabeçalho) é opcional.
- O comprimento aceita vírgula ou ponto.
- A coluna "perfil" é texto livre.

Este arquivo não tem janela: só lê o arquivo e devolve uma lista. Quem decide
em qual aba cada peça entra é a interface (interface.py).
"""

# "csv" é um módulo que já vem com o Python e sabe ler arquivos CSV,
# inclusive campos entre aspas.
import csv
from dataclasses import dataclass

from nesting import ler_inteiro, ler_numero


@dataclass
class LinhaCSV:
    """Uma linha do CSV já convertida: nome do perfil, comprimento e quantidade."""
    perfil: str
    comprimento: float
    quantidade: int


def normalizar_nome(nome: str) -> str:
    """
    Deixa o nome do perfil num formato padrão só para COMPARAR
    (decisão D3 da especificação): ignora maiúsculas/minúsculas e espaços
    nas pontas. Assim "tubo 20x20 " e "Tubo 20x20" são considerados iguais.
    casefold() é parecido com lower(), mas trata melhor letras especiais.
    """
    return nome.strip().casefold()


def _ler_texto(caminho: str) -> str:
    """
    Lê o arquivo como texto. Tenta primeiro UTF-8 (padrão moderno) e, se der
    erro, tenta cp1252 (padrão antigo do Windows, usado pelo VBA do
    SolidWorks). Assim os acentos funcionam nos dois casos.
    "utf-8-sig" também remove o caractere invisível (BOM) que o Excel coloca
    no começo de arquivos UTF-8.
    """
    for codificacao in ("utf-8-sig", "cp1252"):
        try:
            # "with" abre o arquivo e garante que ele será fechado no final.
            with open(caminho, encoding=codificacao, newline="") as arquivo:
                return arquivo.read()
        except UnicodeDecodeError:
            continue  # não deu com essa codificação: tenta a próxima
    raise ValueError("Não foi possível ler o arquivo (codificação desconhecida).")


def ler_csv(caminho: str) -> list[LinhaCSV]:
    """
    Lê o CSV e devolve a lista de LinhaCSV.
    Se alguma linha tiver problema, levanta ValueError dizendo QUAL linha.
    """
    texto = _ler_texto(caminho)
    # splitlines() quebra o texto em linhas; csv.reader separa as colunas.
    leitor = csv.reader(texto.splitlines(), delimiter=";")

    linhas: list[LinhaCSV] = []
    # enumerate(..., start=1) numera as linhas a partir de 1, como no editor.
    for numero_linha, colunas in enumerate(leitor, start=1):
        # Ignora linhas totalmente vazias (ex.: linha em branco no fim).
        if not any(c.strip() for c in colunas):
            continue

        # Se a primeira linha for o cabeçalho, pula.
        if numero_linha == 1 and colunas[0].strip().casefold() == "perfil":
            continue

        if len(colunas) < 3:
            raise ValueError(
                f"Linha {numero_linha}: esperado perfil;comprimento;quantidade, "
                f"mas veio \"{';'.join(colunas)}\"."
            )

        perfil = colunas[0].strip()
        if perfil == "":
            raise ValueError(f"Linha {numero_linha}: o nome do perfil está vazio.")

        # Reaproveitamos as funções do nesting.py; só acrescentamos o número
        # da linha na mensagem de erro para facilitar achar o problema.
        try:
            comprimento = ler_numero(colunas[1], "comprimento")
            quantidade = ler_inteiro(colunas[2], "quantidade")
        except ValueError as erro:
            raise ValueError(f"Linha {numero_linha}: {erro}")

        if comprimento <= 0 or quantidade <= 0:
            raise ValueError(
                f"Linha {numero_linha}: comprimento e quantidade devem ser maiores que zero."
            )

        linhas.append(LinhaCSV(perfil, comprimento, quantidade))

    if not linhas:
        raise ValueError("O arquivo não tem nenhuma peça.")
    return linhas
