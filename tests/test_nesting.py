"""
Testes do cálculo (nesting.py).

Como o pytest funciona:
  - Ele procura arquivos que começam com "test_" e, dentro deles, funções
    que começam com "test_".
  - Cada função monta um caso, chama o cálculo e usa "assert" para conferir
    o resultado. "assert X" quer dizer "garanto que X é verdade"; se não
    for, o teste falha e o pytest mostra onde.

Para rodar, no terminal (na pasta do projeto):
    python -m pytest
"""

import pytest

from nesting import (
    ORIGEM_NOVA,
    ORIGEM_SOBRA,
    calcular_perfil,
    formatar_mm,
    ler_inteiro,
    ler_numero,
)


# ---------------------------------------------------------------------------
# Casos simples
# ---------------------------------------------------------------------------
def test_uma_peca_numa_barra_nova():
    res = calcular_perfil("Tubo", 6000, [], [(1000, 1)], kerf=3, perda_fim=0)

    assert len(res.barras) == 1
    barra = res.barras[0]
    assert barra.origem == ORIGEM_NOVA
    assert barra.pecas == [1000]
    assert barra.kerf_total == 3
    # 6000 − (1000 + 3) = 4997
    assert barra.sobra_final == 4997


def test_quantidade_e_expandida():
    # 3 peças de 500 numa barra só.
    res = calcular_perfil("Tubo", 6000, [], [(500, 3)], kerf=3)

    assert res.barras[0].pecas == [500, 500, 500]
    assert res.barras[0].kerf_total == 9


def test_pecas_em_ordem_decrescente():
    res = calcular_perfil("Tubo", 6000, [], [(300, 1), (2000, 1), (900, 1)], kerf=0)

    assert res.barras[0].pecas == [2000, 900, 300]


def test_abre_segunda_barra_quando_nao_cabe():
    # 2 peças de 4000 não cabem juntas em 6000: precisa de 2 barras.
    res = calcular_perfil("Tubo", 6000, [], [(4000, 2)], kerf=3)

    assert res.barras_novas_usadas == 2
    assert [b.pecas for b in res.barras] == [[4000], [4000]]


def test_first_fit_preenche_espaco_da_primeira_barra():
    # 4000 vai para a barra 1, 4000 abre a barra 2, e a de 1500 volta para
    # preencher a barra 1 (a primeira onde cabe).
    res = calcular_perfil("Tubo", 6000, [], [(4000, 2), (1500, 1)], kerf=3)

    assert res.barras[0].pecas == [4000, 1500]
    assert res.barras[1].pecas == [4000]


# ---------------------------------------------------------------------------
# Kerf
# ---------------------------------------------------------------------------
def test_kerf_impede_peca_que_caberia_sem_ele():
    # Sem kerf: 3000 + 3000 = 6000, cabe certinho numa barra.
    # Com kerf 3: precisa de 6006, não cabe -> 2 barras.
    sem_kerf = calcular_perfil("Tubo", 6000, [], [(3000, 2)], kerf=0)
    com_kerf = calcular_perfil("Tubo", 6000, [], [(3000, 2)], kerf=3)

    assert sem_kerf.barras_novas_usadas == 1
    assert com_kerf.barras_novas_usadas == 2


def test_peca_do_tamanho_exato_da_sobra_nao_tem_corte():
    # Decisão D2: peça de 2000 numa sobra de 2000 usa a sobra inteira,
    # sem corte, então não há kerf.
    res = calcular_perfil("Tubo", 6000, [2000], [(2000, 1)], kerf=3)

    assert res.nao_alocadas == []
    assert res.sobras_usadas == 1
    barra = res.barras[0]
    assert barra.kerf_total == 0
    assert barra.sobra_final == 0
    assert barra.kerfs_por_peca() == [0]


def test_peca_do_tamanho_exato_da_barra_nova():
    res = calcular_perfil("Tubo", 6000, [], [(6000, 1)], kerf=3)

    assert res.nao_alocadas == []
    assert res.barras[0].kerf_total == 0


def test_resto_menor_que_kerf_e_consumido_pela_lamina():
    # 1999 numa sobra de 2000: sobra 1 mm, menor que o kerf de 3.
    # A lâmina come esse 1 mm: kerf 1 e sobra final 0.
    res = calcular_perfil("Tubo", 6000, [2000], [(1999, 1)], kerf=3)

    barra = res.barras[0]
    assert barra.kerf_total == 1
    assert barra.sobra_final == 0


def test_kerf_entre_pecas_continua_valendo():
    # 3000 + 2997 = 5997: o corte entre as duas (3 mm) completa os 6000,
    # e a segunda peça termina no fim da barra (sem corte depois dela).
    res = calcular_perfil("Tubo", 6000, [], [(3000, 1), (2997, 1)], kerf=3)

    assert res.barras_novas_usadas == 1
    barra = res.barras[0]
    assert barra.kerfs_por_peca() == [3, 0]
    assert barra.sobra_final == 0


def test_kerf_normal_quando_sobra_material():
    res = calcular_perfil("Tubo", 6000, [], [(1000, 2)], kerf=3)

    assert res.barras[0].kerfs_por_peca() == [3, 3]
    assert res.barras[0].kerf_total == 6


def test_peca_do_tamanho_util_com_perda_no_fim():
    # Sobra de 2400 com perda 400: útil 2000. A peça de 2000 cabe; o corte
    # que a separa da perda cai dentro da perda (que já é descartada).
    res = calcular_perfil("Tubo", 6000, [2400], [(2000, 1)], kerf=3, perda_fim=400)

    assert res.sobras_usadas == 1
    assert res.barras[0].sobra_final == 0


def test_peca_que_cabe_exatamente():
    # 5997 + 3 = 6000: cabe exatamente, sobra final zero.
    res = calcular_perfil("Tubo", 6000, [], [(5997, 1)], kerf=3)

    assert res.nao_alocadas == []
    assert res.barras[0].sobra_final == 0


# ---------------------------------------------------------------------------
# Perda no fim
# ---------------------------------------------------------------------------
def test_perda_no_fim_reduz_comprimento_util():
    # Barra de 6000 com perda de 400: útil 5600.
    res = calcular_perfil("Tubo", 6000, [], [(5000, 1)], kerf=3, perda_fim=400)

    barra = res.barras[0]
    assert barra.comprimento_util == 5600
    assert barra.perda_fim == 400
    # 5600 − 5003 = 597
    assert barra.sobra_final == 597


def test_perda_no_fim_obriga_barra_extra():
    # Sem perda: 2 × 2900 (+kerf) = 5806, cabe em 6000.
    # Com perda 400: útil 5600, não cabe -> 2 barras.
    res = calcular_perfil("Tubo", 6000, [], [(2900, 2)], kerf=3, perda_fim=400)

    assert res.barras_novas_usadas == 2


def test_perda_no_fim_vale_para_sobras():
    # Sobra de 1500 com perda 400: útil 1100. Peça de 1200 não cabe nela.
    res = calcular_perfil("Tubo", 6000, [1500], [(1200, 1)], kerf=3, perda_fim=400)

    assert res.sobras_usadas == 0
    assert res.barras_novas_usadas == 1


def test_sobra_menor_que_perda_no_fim_nao_quebra():
    # Sobra de 300 com perda 400: útil 0 (não negativo). Nada cabe nela.
    res = calcular_perfil("Tubo", 6000, [300], [(100, 1)], kerf=3, perda_fim=400)

    assert res.sobras_usadas == 0
    assert res.barras_novas_usadas == 1


# ---------------------------------------------------------------------------
# Sobras
# ---------------------------------------------------------------------------
def test_usa_sobra_antes_de_barra_nova():
    res = calcular_perfil("Tubo", 6000, [2000], [(1500, 1)], kerf=3)

    assert res.sobras_usadas == 1
    assert res.barras_novas_usadas == 0
    assert res.barras[0].origem == ORIGEM_SOBRA


def test_sobras_da_menor_para_a_maior():
    # Decisão D1: a peça de 900 cabe nas duas sobras, mas vai para a menor.
    res = calcular_perfil("Tubo", 6000, [3000, 1000], [(900, 1)], kerf=3)

    assert len(res.barras) == 1
    assert res.barras[0].comprimento == 1000


def test_sobra_nao_usada_nao_aparece():
    res = calcular_perfil("Tubo", 6000, [500], [(1000, 1)], kerf=3)

    assert res.sobras_usadas == 0
    assert all(b.origem == ORIGEM_NOVA for b in res.barras)


def test_sobras_aparecem_antes_das_novas_no_resultado():
    res = calcular_perfil("Tubo", 6000, [1000], [(5000, 1), (800, 1)], kerf=3)

    assert [b.origem for b in res.barras] == [ORIGEM_SOBRA, ORIGEM_NOVA]
    assert res.barras[0].pecas == [800]
    assert res.barras[1].pecas == [5000]


def test_lista_de_sobras_original_nao_e_alterada():
    sobras = [3000, 1000]
    calcular_perfil("Tubo", 6000, sobras, [(900, 1)], kerf=3)

    assert sobras == [3000, 1000]


# ---------------------------------------------------------------------------
# Peça maior que a barra
# ---------------------------------------------------------------------------
def test_peca_maior_que_barra_nao_trava():
    # A peça de 7000 não cabe; as outras continuam sendo calculadas.
    res = calcular_perfil("Viga W150", 6000, [], [(7000, 1), (1000, 2)], kerf=3)

    assert res.tem_erro
    assert res.nao_alocadas == [7000]
    assert res.barras[0].pecas == [1000, 1000]


def test_mensagem_de_erro_clara():
    res = calcular_perfil("Viga W150", 6000, [], [(7000, 1)], kerf=3, perda_fim=400)

    mensagens = res.mensagens_erro()
    assert len(mensagens) == 1
    assert "Viga W150" in mensagens[0]
    assert "7000" in mensagens[0]
    assert "5600" in mensagens[0]  # comprimento útil da barra nova


def test_peca_maior_que_barra_nova_mas_cabe_em_sobra():
    # Sobra (8000) maior que a barra nova (6000): a peça vai para a sobra.
    res = calcular_perfil("Tubo", 6000, [8000], [(7000, 1)], kerf=3)

    assert res.nao_alocadas == []
    assert res.sobras_usadas == 1


# ---------------------------------------------------------------------------
# Resumo e aproveitamento
# ---------------------------------------------------------------------------
def test_aproveitamento():
    # 2 peças de 3000 em 2 barras de 6000: 6000 / 12000 = 50%.
    res = calcular_perfil("Tubo", 6000, [], [(3000, 2)], kerf=3)

    assert res.aproveitamento == pytest.approx(50.0)


def test_aproveitamento_sem_pecas_e_zero():
    res = calcular_perfil("Tubo", 6000, [1000], [], kerf=3)

    assert res.barras == []
    assert res.aproveitamento == 0


def test_medidas_com_decimais():
    # 0.1 + 0.2 em float dá 0.30000000000000004; a tolerância resolve.
    res = calcular_perfil("Tubo", 0.3, [], [(0.1, 1), (0.2, 1)], kerf=0)

    assert res.barras_novas_usadas == 1


# ---------------------------------------------------------------------------
# Validação de entradas
# ---------------------------------------------------------------------------
# @pytest.mark.parametrize roda o MESMO teste várias vezes, uma para cada
# linha da lista. Evita repetir código.
@pytest.mark.parametrize(
    "barra, sobras, pecas, kerf, perda",
    [
        (6000, [], [(100, 1)], -1, 0),      # kerf negativo
        (6000, [], [(100, 1)], 3, -1),      # perda negativa
        (0, [], [(100, 1)], 3, 0),          # barra zero
        (6000, [-5], [(100, 1)], 3, 0),     # sobra negativa
        (6000, [], [(0, 1)], 3, 0),         # peça zero
        (6000, [], [(100, 0)], 3, 0),       # quantidade zero
        (6000, [], [(100, 1.5)], 3, 0),     # quantidade não inteira
    ],
)
def test_entradas_invalidas_dao_erro_claro(barra, sobras, pecas, kerf, perda):
    # pytest.raises confere que o código "levanta" esse erro.
    with pytest.raises(ValueError):
        calcular_perfil("Tubo", barra, sobras, pecas, kerf=kerf, perda_fim=perda)


# ---------------------------------------------------------------------------
# Formatação
# ---------------------------------------------------------------------------
def test_formatar_mm():
    assert formatar_mm(1500.0) == "1500"
    assert formatar_mm(1250.5) == "1250,5"


# ---------------------------------------------------------------------------
# Leitura de números digitados
# ---------------------------------------------------------------------------
def test_ler_numero_aceita_virgula_e_ponto():
    assert ler_numero("1250,5") == 1250.5
    assert ler_numero(" 1250.5 ") == 1250.5


@pytest.mark.parametrize("texto", ["", "abc", "12,5,3"])
def test_ler_numero_invalido(texto):
    with pytest.raises(ValueError):
        ler_numero(texto, "Kerf")


def test_ler_inteiro():
    assert ler_inteiro("3") == 3
    with pytest.raises(ValueError):
        ler_inteiro("2,5", "Quantidade")
