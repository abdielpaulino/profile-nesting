"""
ponte.py — Liga a página da web (app.js) aos mesmos módulos Python do
programa de PC: nesting.py, relatorio_pdf.py e importar_csv.py.

Na versão web, o Python roda DENTRO do navegador (com o Pyodide). O
JavaScript não consegue passar objetos Python complicados de um lado para o
outro com facilidade, então a conversa é feita em texto JSON:

    app.js  --(JSON com os perfis)-->  ponte.calcular()  --(JSON)-->  app.js

JSON é um formato de texto parecido com os dicionários e listas do Python:
    {"nome": "Tubo 20x20", "pecas": [[1200, 3], [750, 4]]}
"""

import json
import sys
import types

# ---------------------------------------------------------------------------
# "Pillow de mentira".
# O reportlab importa o Pillow (biblioteca de imagens) logo ao ser carregado,
# mas o nosso relatório não tem nenhuma imagem. Para o site abrir mais rápido
# no celular (o Pillow é um download grande), colocamos no lugar dele um
# módulo vazio com o mesmo nome. Isso só acontece quando o Pillow não está
# instalado, ou seja, na versão web.
# ---------------------------------------------------------------------------
try:
    import PIL  # noqa: F401  (no PC o Pillow existe e é usado normalmente)
except ImportError:
    pil_falso = types.ModuleType("PIL")
    pil_falso.Image = types.ModuleType("PIL.Image")
    sys.modules["PIL"] = pil_falso
    sys.modules["PIL.Image"] = pil_falso.Image

from importar_csv import ler_csv  # noqa: E402  (import depois do bloco acima)
from nesting import ORIGEM_NOVA, calcular_perfil, ler_numero  # noqa: E402
from relatorio_pdf import gerar_pdf  # noqa: E402

CAMINHO_PDF = "/tmp/plano_de_corte.pdf"   # arquivo dentro do "disco" do navegador


def _calcular_todos(dados: dict):
    """
    Calcula os perfis que têm peças. Devolve (kerf, perda, resultados).
    Se algum valor estiver errado, levanta ValueError com o nome do perfil.
    """
    kerf = ler_numero(dados["kerf"], "Kerf")
    perda = ler_numero(dados["perda"], "Perda no fim")

    resultados = []
    for perfil in dados["perfis"]:
        if not perfil["pecas"]:
            continue   # perfil sem peças: não entra no cálculo
        try:
            barra = ler_numero(perfil["barra"], "Barra nova")
            # O JSON transforma as tuplas em listas; o cálculo aceita as duas.
            pecas = [(comp, int(qtd)) for comp, qtd in perfil["pecas"]]
            resultados.append(
                calcular_perfil(perfil["nome"], barra, perfil["sobras"], pecas, kerf, perda))
        except ValueError as erro:
            # Acrescenta o nome do perfil, para o usuário saber onde corrigir.
            raise ValueError(f"Perfil \"{perfil['nome']}\": {erro}")
    return kerf, perda, resultados


def _resultado_para_dicionario(r) -> dict:
    """Converte um ResultadoPerfil num dicionário simples (vira JSON)."""
    return {
        "nome": r.nome,
        "barras_novas": r.barras_novas_usadas,
        "sobras_usadas": r.sobras_usadas,
        "aproveitamento": r.aproveitamento,
        "erros": r.mensagens_erro(),
        "barras": [
            {
                "nova": b.origem == ORIGEM_NOVA,
                "comprimento": b.comprimento,
                "pecas": b.pecas,
                "kerfs": b.kerfs_por_peca(),   # o kerf de cada peça
                "kerf_total": b.kerf_total,
                "perda_fim": b.perda_fim,
                "sobra_final": b.sobra_final,
            }
            for b in r.barras
        ],
    }


def calcular(texto_json: str) -> str:
    """
    Recebe os dados da tela (JSON) e devolve o plano de corte (JSON).
    Em caso de erro devolve {"ok": false, "erro": "mensagem"}.
    """
    try:
        _, _, resultados = _calcular_todos(json.loads(texto_json))
    except ValueError as erro:
        return json.dumps({"ok": False, "erro": str(erro)})
    return json.dumps({
        "ok": True,
        "resultados": [_resultado_para_dicionario(r) for r in resultados],
    })


def gerar_pdf_web(texto_json: str) -> str:
    """
    Calcula de novo e grava o PDF em CAMINHO_PDF. O app.js lê o arquivo e
    oferece o download. Devolve JSON com {"ok": true} ou o erro.
    """
    try:
        dados = json.loads(texto_json)
        kerf, perda, resultados = _calcular_todos(dados)
        if not resultados:
            raise ValueError("Nenhum perfil tem peças cadastradas.")
        gerar_pdf(CAMINHO_PDF, dados["projeto"], kerf, perda, resultados)
    except ValueError as erro:
        return json.dumps({"ok": False, "erro": str(erro)})
    return json.dumps({"ok": True, "caminho": CAMINHO_PDF})


def ler_csv_web(caminho: str) -> str:
    """Lê o CSV que o app.js gravou em "caminho" e devolve as linhas em JSON."""
    try:
        linhas = ler_csv(caminho)
    except ValueError as erro:
        return json.dumps({"ok": False, "erro": str(erro)})
    return json.dumps({
        "ok": True,
        "linhas": [[l.perfil, l.comprimento, l.quantidade] for l in linhas],
    })
