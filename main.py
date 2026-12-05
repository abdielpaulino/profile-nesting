"""
main.py — Ponto de entrada do programa.

É este arquivo que você roda (python main.py) e que o PyInstaller
transforma em .exe. Ele só abre a janela; todo o resto está nos outros
arquivos.
"""

from interface import iniciar

# Esta condição é verdadeira só quando o arquivo é executado diretamente
# (e não quando é importado por outro arquivo).
if __name__ == "__main__":
    iniciar()
