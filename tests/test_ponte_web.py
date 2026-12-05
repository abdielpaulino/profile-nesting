"""
Testes do ponte.py (a ligação entre a versão web e os módulos Python).

Aqui rodamos o ponte.py no Python normal, sem navegador: como ele só troca
texto JSON com o app.js, dá para testar chamando as funções diretamente.
"""

import json

import ponte


def dados_exemplo(**mudancas):
    """Dados no mesmo formato que o app.js envia."""
    dados = {
        "projeto": "Obra Teste",
        "kerf": "3",
        "perda": "0",
        "perfis": [
            {"nome": "Tubo 20x20", "barra": "6000", "sobras": [1800, 2300],
             "pecas": [[1200, 4], [850, 6], [500, 8]]},
            {"nome": "Vazio", "barra": "6000", "sobras": [], "pecas": []},
        ],
    }
    dados.update(mudancas)
    return json.dumps(dados)


def test_calcular_devolve_resultados():
    resposta = json.loads(ponte.calcular(dados_exemplo()))

    assert resposta["ok"]
    # O perfil sem peças não entra.
    assert len(resposta["resultados"]) == 1
    r = resposta["resultados"][0]
    assert r["nome"] == "Tubo 20x20"
    assert r["barras_novas"] == 2
    assert r["sobras_usadas"] == 2
    assert round(r["aproveitamento"], 1) == 86.3
    assert r["barras"][0]["nova"] is False   # sobras vêm primeiro


def test_calcular_com_valor_invalido_diz_onde():
    resposta = json.loads(ponte.calcular(dados_exemplo(kerf="abc")))

    assert not resposta["ok"]
    assert "Kerf" in resposta["erro"]


def test_calcular_barra_invalida_diz_o_perfil():
    dados = json.loads(dados_exemplo())
    dados["perfis"][0]["barra"] = ""
    resposta = json.loads(ponte.calcular(json.dumps(dados)))

    assert not resposta["ok"]
    assert "Tubo 20x20" in resposta["erro"]


def test_gerar_pdf_web(tmp_path, monkeypatch):
    # monkeypatch troca, só durante o teste, onde o PDF é gravado.
    caminho = tmp_path / "plano.pdf"
    monkeypatch.setattr(ponte, "CAMINHO_PDF", str(caminho))

    resposta = json.loads(ponte.gerar_pdf_web(dados_exemplo()))

    assert resposta["ok"]
    assert caminho.read_bytes().startswith(b"%PDF")


def test_ler_csv_web(tmp_path):
    arquivo = tmp_path / "pecas.csv"
    arquivo.write_text("perfil;comprimento;quantidade\nTubo;1200,5;3\n", encoding="utf-8")

    resposta = json.loads(ponte.ler_csv_web(str(arquivo)))

    assert resposta == {"ok": True, "linhas": [["Tubo", 1200.5, 3]]}
