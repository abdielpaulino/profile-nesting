"""
nesting.py — O cálculo do plano de corte (nesting linear).

Este arquivo NÃO tem nada de janela nem de PDF. Ele só recebe números,
faz a conta e devolve o resultado. Separar assim tem duas vantagens:
  1. Dá para testar o cálculo com o pytest sem abrir janela nenhuma.
  2. Se a interface mudar um dia, o cálculo continua igual.

Algoritmo usado: First Fit Decreasing (FFD), "primeiro que couber,
da maior para a menor":
  - Ordena as peças da maior para a menor.
  - Cada peça vai para a PRIMEIRA barra da lista onde ainda cabe.
  - A lista começa com as sobras (da menor para a maior) e depois as
    barras novas já abertas.
  - Se não couber em nenhuma, abre uma barra nova.

Para ver um exemplo funcionando, rode no terminal:
    python nesting.py
"""

# "dataclass" é um jeito rápido de criar uma classe que serve para guardar
# dados. O Python cria sozinho o __init__ (o "construtor") para nós.
# "field" serve para dar um valor inicial que é uma lista vazia.
from dataclasses import dataclass, field

# Os textos usados para dizer de onde veio a barra. Guardar em constantes
# evita erro de digitação ("sobra" vs "Sobra") espalhado pelo código.
ORIGEM_NOVA = "nova"
ORIGEM_SOBRA = "sobra"

# Números com vírgula (float) no computador às vezes dão resultados como
# 0.30000000000000004 em vez de 0.3. Essa folga minúscula (um milionésimo
# de milímetro) evita que uma peça que cabe "exatamente" seja recusada
# por causa desse arredondamento.
TOLERANCIA = 1e-6


# ---------------------------------------------------------------------------
# Barra: uma barra (nova ou sobra) e as peças que já foram colocadas nela.
# ---------------------------------------------------------------------------
@dataclass
class Barra:
    origem: str           # ORIGEM_NOVA ou ORIGEM_SOBRA
    comprimento: float    # comprimento total da barra, em mm
    kerf: float           # desconto de cada corte, em mm
    perda_fim: float      # trecho no fim da barra que não pode ser usado, em mm
    # Lista das peças cortadas desta barra, na ordem de corte.
    pecas: list[float] = field(default_factory=list)

    # "@property" faz um método ser usado como se fosse um atributo:
    # escrevemos barra.comprimento_util (sem parênteses). O valor é
    # recalculado toda vez, então está sempre atualizado.

    @property
    def comprimento_util(self) -> float:
        """Parte da barra que pode ser usada = comprimento − perda no fim."""
        # max(0, ...) garante que nunca fica negativo (ex.: sobra de 300 mm
        # com perda no fim de 400 mm não tem nada útil).
        return max(0.0, self.comprimento - self.perda_fim)

    @property
    def kerf_total(self) -> float:
        """
        Quanto material virou pó nos cortes.

        Regra (decisão D2 da especificação): cada peça leva um kerf, mas o
        corte nunca consome mais do que resta na barra. Exemplos com kerf 3:
          - peça de 2000 numa sobra de 2000: não há corte, kerf 0;
          - peça de 1999 numa sobra de 2000: a lâmina come o 1 mm que
            sobrou, kerf 1;
          - peça de 1000 numa barra de 6000: corte normal, kerf 3.
        Só a ÚLTIMA peça pode ficar com kerf menor: depois dela não sobra
        nada e nenhuma outra peça cabe.
        """
        resto_sem_cortes = self.comprimento_util - sum(self.pecas)
        # min(): no máximo um kerf por peça, e no máximo o que resta.
        # max(0, ...): nunca negativo.
        return max(0.0, min(len(self.pecas) * self.kerf, resto_sem_cortes))

    def kerfs_por_peca(self) -> list[float]:
        """
        O kerf de cada peça, na ordem de corte (usado nos desenhos).
        Todas levam o kerf inteiro, menos a última, que fica com o que faltar
        para completar o kerf_total (pode ser 0).
        """
        kerfs = [self.kerf] * len(self.pecas)   # [3, 3, 3] para 3 peças
        if kerfs:
            kerfs[-1] = max(0.0, self.kerf_total - self.kerf * (len(kerfs) - 1))
        return kerfs

    @property
    def espaco_usado(self) -> float:
        """Soma das peças mais o material gasto nos cortes."""
        return sum(self.pecas) + self.kerf_total

    @property
    def sobra_final(self) -> float:
        """O que resta da parte útil depois de cortar todas as peças."""
        return self.comprimento_util - self.espaco_usado

    def cabe(self, peca: float) -> bool:
        """
        Responde True (sim) se a peça ainda cabe nesta barra.
        Basta a PEÇA caber no que resta: o kerf depois dela é descontado só
        se ainda sobrar material (ver kerf_total).
        """
        return peca <= self.sobra_final + TOLERANCIA


# ---------------------------------------------------------------------------
# ResultadoPerfil: tudo o que o cálculo devolve para UM perfil.
# ---------------------------------------------------------------------------
@dataclass
class ResultadoPerfil:
    nome: str                      # nome do perfil, ex.: "Tubo 20x20"
    comprimento_barra_nova: float  # comprimento da barra nova usada no cálculo
    kerf: float
    perda_fim: float
    barras: list[Barra] = field(default_factory=list)          # barras usadas
    nao_alocadas: list[float] = field(default_factory=list)    # peças que não couberam

    @property
    def barras_novas_usadas(self) -> int:
        """Quantas barras novas foram abertas."""
        # Conta 1 para cada barra cuja origem é "nova".
        return sum(1 for b in self.barras if b.origem == ORIGEM_NOVA)

    @property
    def sobras_usadas(self) -> int:
        """Quantas sobras receberam pelo menos uma peça."""
        return sum(1 for b in self.barras if b.origem == ORIGEM_SOBRA)

    @property
    def aproveitamento(self) -> float:
        """
        Aproveitamento em %:
            soma das peças ÷ soma dos comprimentos das barras usadas × 100
        O comprimento da barra é o total (inclui a perda no fim).
        """
        total_barras = sum(b.comprimento for b in self.barras)
        if total_barras == 0:
            # Nenhuma barra usada: evita divisão por zero.
            return 0.0
        total_pecas = sum(sum(b.pecas) for b in self.barras)
        return total_pecas / total_barras * 100

    @property
    def tem_erro(self) -> bool:
        """True se alguma peça ficou sem lugar."""
        return len(self.nao_alocadas) > 0

    def mensagens_erro(self) -> list[str]:
        """Frases claras explicando cada peça que não coube (para a tela e o PDF)."""
        util_nova = max(0.0, self.comprimento_barra_nova - self.perda_fim)
        mensagens = []
        for peca in self.nao_alocadas:
            mensagens.append(
                f"{self.nome}: a peça de {formatar_mm(peca)} mm não cabe. "
                f"Ela é maior que a barra nova, que tem {formatar_mm(util_nova)} mm úteis "
                f"({formatar_mm(self.comprimento_barra_nova)} - "
                f"{formatar_mm(self.perda_fim)} de perda no fim)."
            )
        return mensagens


# ---------------------------------------------------------------------------
# Funções auxiliares
# ---------------------------------------------------------------------------
def formatar_mm(valor: float) -> str:
    """
    Escreve um número de forma amigável: 1500.0 vira "1500" e
    1250.5 vira "1250,5" (com vírgula, como usamos no Brasil).
    """
    if valor == int(valor):
        return str(int(valor))
    # :g tira zeros desnecessários no fim (1250.50 -> 1250.5).
    return f"{valor:g}".replace(".", ",")


def ler_numero(texto: str, descricao: str = "valor") -> float:
    """
    Converte um texto digitado pelo usuário em número.
    Aceita vírgula ou ponto como separador decimal: "1250,5" e "1250.5"
    viram 1250.5. Se o texto não for um número, levanta um ValueError com
    uma mensagem clara, usando a "descricao" para dizer qual campo está errado.
    """
    # strip() tira espaços do começo e do fim; replace troca vírgula por ponto,
    # porque o Python só entende ponto como separador decimal.
    limpo = str(texto).strip().replace(",", ".")
    if limpo == "":
        raise ValueError(f"Preencha o campo: {descricao}.")
    try:
        return float(limpo)
    except ValueError:
        # Trocamos a mensagem em inglês do Python por uma em português.
        raise ValueError(f"{descricao}: \"{texto}\" não é um número válido.")


def ler_inteiro(texto: str, descricao: str = "valor") -> int:
    """Igual a ler_numero, mas exige número inteiro (para quantidades)."""
    numero = ler_numero(texto, descricao)
    if numero != int(numero):
        raise ValueError(f"{descricao}: \"{texto}\" deve ser um número inteiro.")
    return int(numero)


def _validar(comprimento_barra_nova, sobras, pecas, kerf, perda_fim):
    """
    Confere se os números fazem sentido. Se algo estiver errado, "levanta"
    (raise) um ValueError com uma mensagem clara. A interface vai capturar
    esse erro e mostrar a mensagem, sem o programa fechar.

    O "_" no começo do nome é uma convenção: indica que a função é de uso
    interno deste arquivo.
    """
    if kerf < 0:
        raise ValueError("O kerf não pode ser negativo.")
    if perda_fim < 0:
        raise ValueError("A perda no fim não pode ser negativa.")
    if comprimento_barra_nova <= 0:
        raise ValueError("O comprimento da barra nova deve ser maior que zero.")
    for sobra in sobras:
        if sobra <= 0:
            raise ValueError(f"Sobra inválida: {sobra}. Deve ser maior que zero.")
    for comprimento, quantidade in pecas:
        if comprimento <= 0:
            raise ValueError(f"Peça inválida: {comprimento}. Deve ser maior que zero.")
        # isinstance confere o tipo: a quantidade tem que ser número inteiro.
        if not isinstance(quantidade, int) or quantidade <= 0:
            raise ValueError(
                f"Quantidade inválida para a peça de {comprimento}: {quantidade}. "
                "Deve ser um número inteiro maior que zero."
            )


# ---------------------------------------------------------------------------
# A função principal: calcula o plano de corte de um perfil.
# ---------------------------------------------------------------------------
def calcular_perfil(
    nome: str,
    comprimento_barra_nova: float,
    sobras: list[float],
    pecas: list[tuple[float, int]],
    kerf: float = 3.0,
    perda_fim: float = 0.0,
) -> ResultadoPerfil:
    """
    Calcula o plano de corte de UM perfil.

    Parâmetros:
        nome: nome do perfil (texto livre, só para identificar).
        comprimento_barra_nova: comprimento da barra nova, em mm.
        sobras: lista de comprimentos das sobras disponíveis, ex.: [1200, 850].
        pecas: lista de (comprimento, quantidade), ex.: [(500, 3), (1200, 2)].
        kerf: desconto de cada corte, em mm (padrão 3).
        perda_fim: perda no fim de toda barra, em mm (padrão 0).

    Devolve um ResultadoPerfil com as barras usadas e as peças não alocadas.
    """
    _validar(comprimento_barra_nova, sobras, pecas, kerf, perda_fim)

    resultado = ResultadoPerfil(
        nome=nome,
        comprimento_barra_nova=comprimento_barra_nova,
        kerf=kerf,
        perda_fim=perda_fim,
    )

    # 1) "Expandir" as peças pela quantidade: (500, 3) vira 500, 500, 500.
    lista_pecas = []
    for comprimento, quantidade in pecas:
        for _ in range(quantidade):   # "_" = variável que não vamos usar
            lista_pecas.append(comprimento)

    # 2) Ordenar da MAIOR para a MENOR (reverse=True). É o "Decreasing" do FFD:
    #    encaixar primeiro as peças grandes deixa as pequenas para preencher
    #    os espaços que sobram.
    lista_pecas.sort(reverse=True)

    # 3) Montar a lista inicial de barras: só as sobras, da MENOR para a MAIOR
    #    (decisão D1 da especificação). sorted() devolve uma cópia ordenada,
    #    sem mexer na lista original de quem chamou a função.
    barras: list[Barra] = []
    for comprimento_sobra in sorted(sobras):
        barras.append(Barra(ORIGEM_SOBRA, comprimento_sobra, kerf, perda_fim))

    # 4) Colocar cada peça na primeira barra onde ela cabe ("First Fit").
    for peca in lista_pecas:
        colocada = False
        for barra in barras:
            if barra.cabe(peca):
                barra.pecas.append(peca)
                colocada = True
                break  # achou lugar: para de procurar e vai para a próxima peça

        if colocada:
            continue  # pula o resto do laço e vai para a próxima peça

        # Não coube em nenhuma barra que já existe: tenta uma barra nova.
        barra_nova = Barra(ORIGEM_NOVA, comprimento_barra_nova, kerf, perda_fim)
        if barra_nova.cabe(peca):
            barra_nova.pecas.append(peca)
            barras.append(barra_nova)  # entra no fim da lista (depois das sobras)
        else:
            # Nem numa barra nova vazia ela cabe: guarda como erro e segue
            # com as outras peças, sem travar o programa.
            resultado.nao_alocadas.append(peca)

    # 5) Guardar só as barras que receberam alguma peça. Sobras que não
    #    foram usadas não aparecem no resultado.
    resultado.barras = [b for b in barras if b.pecas]
    return resultado


# ---------------------------------------------------------------------------
# Exemplo: este bloco só roda quando você executa "python nesting.py".
# Quando outro arquivo faz "import nesting", ele NÃO roda.
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    res = calcular_perfil(
        nome="Tubo 20x20",
        comprimento_barra_nova=6000,
        sobras=[1500, 800],
        pecas=[(1200, 3), (750, 4), (2500, 1), (7000, 1)],
        kerf=3,
        perda_fim=0,
    )

    print(f"Perfil: {res.nome}")
    for i, barra in enumerate(res.barras, start=1):
        pecas_txt = " + ".join(formatar_mm(p) for p in barra.pecas)
        print(
            f"  Barra {i} ({barra.origem}, {formatar_mm(barra.comprimento)} mm): "
            f"{pecas_txt} | kerf total {formatar_mm(barra.kerf_total)} | "
            f"perda no fim {formatar_mm(barra.perda_fim)} | "
            f"sobra final {formatar_mm(barra.sobra_final)}"
        )
    print(f"  Barras novas: {res.barras_novas_usadas}")
    print(f"  Sobras usadas: {res.sobras_usadas}")
    print(f"  Aproveitamento: {res.aproveitamento:.1f}%")
    for msg in res.mensagens_erro():
        print(f"  ERRO: {msg}")
