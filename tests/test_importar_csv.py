"""
Testes da leitura do CSV (importar_csv.py).

"tmp_path" é um recurso do pytest: uma pasta temporária, criada para cada
teste, onde podemos gravar arquivos de exemplo sem sujar o projeto.
"""

import pytest

from importar_csv import ler_csv, normalizar_nome


def gravar(tmp_path, texto, codificacao="utf-8"):
    """Grava um CSV de exemplo e devolve o caminho dele."""
    caminho = tmp_path / "pecas.csv"
    caminho.write_text(texto, encoding=codificacao)
    return str(caminho)


def test_le_csv_com_cabecalho(tmp_path):
    caminho = gravar(tmp_path, "perfil;comprimento;quantidade\nTubo 20x20;1200;3\nViga W150;2500,5;1\n")

    linhas = ler_csv(caminho)

    assert len(linhas) == 2
    assert linhas[0].perfil == "Tubo 20x20"
    assert linhas[0].comprimento == 1200
    assert linhas[0].quantidade == 3
    assert linhas[1].comprimento == 2500.5   # vírgula decimal


def test_le_csv_sem_cabecalho_e_com_linha_vazia(tmp_path):
    caminho = gravar(tmp_path, "Tubo 20x20;1200;3\n\n")

    assert len(ler_csv(caminho)) == 1


def test_le_csv_do_windows_com_acento(tmp_path):
    # cp1252 é a codificação que o VBA do SolidWorks usa.
    caminho = gravar(tmp_path, "Perfil U dobrado - aço;800;2\n", codificacao="cp1252")

    assert ler_csv(caminho)[0].perfil == "Perfil U dobrado - aço"


def test_le_csv_do_excel_com_bom(tmp_path):
    caminho = gravar(tmp_path, "perfil;comprimento;quantidade\nTubo;100;1\n", codificacao="utf-8-sig")

    assert ler_csv(caminho)[0].perfil == "Tubo"


@pytest.mark.parametrize(
    "conteudo, trecho_da_mensagem",
    [
        ("Tubo;abc;1\n", "Linha 1"),
        ("perfil;comprimento;quantidade\nTubo;100\n", "Linha 2"),
        ("Tubo;100;1,5\n", "inteiro"),
        ("Tubo;0;1\n", "maiores que zero"),
        (";100;1\n", "vazio"),
        ("perfil;comprimento;quantidade\n", "nenhuma peça"),
    ],
)
def test_erros_dizem_a_linha(tmp_path, conteudo, trecho_da_mensagem):
    caminho = gravar(tmp_path, conteudo)

    # match confere que a mensagem do erro contém o trecho esperado.
    with pytest.raises(ValueError, match=trecho_da_mensagem):
        ler_csv(caminho)


def test_normalizar_nome():
    # Decisão D3: ignora maiúsculas/minúsculas e espaços nas pontas.
    assert normalizar_nome("  Tubo 20x20 ") == normalizar_nome("TUBO 20X20")
    assert normalizar_nome("Tubo 20x20") != normalizar_nome("Tubo 20x30")
