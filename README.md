# Plano de Corte de Perfis (Nesting Linear)

Programa para Windows que calcula o plano de corte de perfis metálicos
(tubos, vigas, cantoneiras, metalons etc.): usa primeiro as sobras e depois
barras novas, e gera um relatório em PDF para a oficina.

A especificação completa está em [`docs/especificacao.md`](docs/especificacao.md).

## Estado atual

- [x] Cálculo do plano de corte (`nesting.py`) + testes
- [ ] Interface (janela)
- [ ] Relatório PDF
- [ ] Gerar o .exe

## Estrutura

| Arquivo | O que faz |
|---|---|
| `nesting.py` | O cálculo, sem interface. |
| `tests/test_nesting.py` | Testes do cálculo (pytest). |
| `interface.py` | A janela (próxima etapa). |
| `relatorio_pdf.py` | Gera o PDF (etapa futura). |
| `main.py` | Ponto de entrada (etapa futura). |

## Instalação no Windows (uma vez só)

1. **Python**: baixe em <https://www.python.org/downloads/> (versão 3.12 ou
   mais nova). Na instalação, **marque "Add python.exe to PATH"**.
2. **VS Code**: baixe em <https://code.visualstudio.com/>. Depois de abrir,
   instale a extensão **Python** (da Microsoft) na aba de extensões
   (`Ctrl+Shift+X`).
3. **Git**: baixe em <https://git-scm.com/download/win>.
4. Baixe o projeto e abra a pasta no VS Code (`Arquivo > Abrir Pasta`).
5. Abra o terminal do VS Code (`` Ctrl+` ``) e crie o **ambiente virtual**
   (uma pasta `.venv` só com as bibliotecas deste projeto):

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

   Se aparecer um erro dizendo que a execução de scripts está desabilitada,
   rode uma vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`,
   responda `S` e tente de novo.

   Quando o ambiente estiver ativo, o terminal mostra `(.venv)` no começo
   da linha. Ative-o toda vez que abrir um terminal novo.

6. Instale as bibliotecas:

   ```powershell
   pip install -r requirements.txt
   ```

7. Diga ao VS Code para usar esse ambiente: `Ctrl+Shift+P` →
   **Python: Select Interpreter** → escolha o que tem `.venv`.

## Rodar

Exemplo do cálculo no terminal:

```powershell
python nesting.py
```

Testes:

```powershell
python -m pytest
```

Ou pela aba **Testing** (ícone de frasco) do VS Code: configure com
**pytest** e a pasta `tests`.
