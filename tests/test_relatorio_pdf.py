"""
Testes do relatório PDF (relatorio_pdf.py).

Não dá para "olhar" o desenho num teste automático, então conferimos o
básico: o arquivo é criado, é um PDF de verdade e não dá erro em casos
difíceis (muitas barras, peça que não coube, perfil sem barras).
"""

from datetime import date

from nesting import calcular_perfil
from relatorio_pdf import gerar_pdf


def test_gera_pdf_valido(tmp_path):
    resultado = calcular_perfil("Tubo 20x20", 6000, [1500], [(1200, 3), (750, 4)], 3, 400)
    caminho = tmp_path / "plano.pdf"

    gerar_pdf(str(caminho), "Obra Teste", 3, 400, [resultado], data=date(2026, 1, 15))

    conteudo = caminho.read_bytes()
    assert conteudo.startswith(b"%PDF")   # todo PDF começa assim
    assert len(conteudo) > 1000


def test_pdf_com_varias_paginas_e_casos_dificeis(tmp_path):
    resultados = [
        # Muitas barras: obriga a quebrar página.
        calcular_perfil("Viga W150", 6000, [], [(5000, 30)], 3, 0),
        # Peça que não cabe + peças pequenas (texto não cabe no desenho).
        calcular_perfil("Cantoneira 1.1/2 x 1/8", 6000, [], [(7000, 1), (20, 50)], 3, 400),
        # Só peças que não cabem: perfil sem nenhuma barra.
        calcular_perfil("Metalon 50x30 #14", 6000, [], [(9000, 1)], 3, 0),
    ]
    caminho = tmp_path / "grande.pdf"

    gerar_pdf(str(caminho), "", 3, 400, resultados)

    assert caminho.read_bytes().startswith(b"%PDF")
