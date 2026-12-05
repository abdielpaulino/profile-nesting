Attribute VB_Name = "ExportarListaCorte"
' ==========================================================================
'  ExportarListaCorte - Macro do SolidWorks
'
'  Lê as listas de corte (pastas "Cut list" de soldagem/estruturas) de todas
'  as peças da montagem aberta e grava um CSV no formato que o programa
'  Plano de Corte importa:
'
'      perfil;comprimento;quantidade
'
'  - "perfil" vem da propriedade Description da lista de corte (se estiver
'    vazia, usa o nome da pasta da lista de corte).
'  - "comprimento" vem da propriedade LENGTH, em mm (a peça deve estar em mm).
'  - Peças iguais (mesmo perfil e comprimento) são somadas numa linha só.
'
'  O CSV é salvo na mesma pasta da montagem, com o nome
'  "<nome da montagem>_lista_corte.csv".
'
'  Também funciona com uma PEÇA soldada aberta (em vez de montagem).
' ==========================================================================
Option Explicit

' --------------------------------------------------------------------------
' Configurações: nomes das propriedades procuradas, separados por "|".
' A macro tenta um por um, na ordem, até achar um valor.
' Se o seu SolidWorks usar outros nomes, acrescente aqui.
' --------------------------------------------------------------------------
Const PROPS_PERFIL As String = "Description|DESCRIPTION|Descrição|DESCRIÇÃO"
Const PROPS_COMPRIMENTO As String = "LENGTH|Length|COMPRIMENTO|Comprimento"
Const CASAS_DECIMAIS As Integer = 1   ' arredondamento do comprimento (mm)

' Códigos do SolidWorks para o tipo de documento.
Const DOC_PECA As Long = 1
Const DOC_MONTAGEM As Long = 2

' Variáveis usadas por várias rotinas (valem para o módulo todo).
Dim swApp As Object
Dim pecas As Object          ' dicionário: "perfil;comprimento" -> quantidade
Dim atualizados As Object    ' peças cuja lista de corte já foi atualizada
Dim ignoradas As Long        ' pastas de lista de corte sem comprimento

' ==========================================================================
' Rotina principal: é ela que roda quando você executa a macro.
' ==========================================================================
Sub main()
    Set swApp = Application.SldWorks
    Set pecas = CreateObject("Scripting.Dictionary")
    Set atualizados = CreateObject("Scripting.Dictionary")
    ignoradas = 0

    Dim modelo As Object
    Set modelo = swApp.ActiveDoc
    If modelo Is Nothing Then
        MsgBox "Abra uma montagem (ou peça soldada) antes de rodar a macro.", vbExclamation
        Exit Sub
    End If
    If modelo.GetPathName = "" Then
        MsgBox "Salve o arquivo antes de rodar a macro (o CSV é gravado na mesma pasta).", vbExclamation
        Exit Sub
    End If

    If modelo.GetType = DOC_PECA Then
        ProcessarPeca modelo
    ElseIf modelo.GetType = DOC_MONTAGEM Then
        ProcessarMontagem modelo
    Else
        MsgBox "Abra uma montagem ou uma peça (não um desenho).", vbExclamation
        Exit Sub
    End If

    If pecas.Count = 0 Then
        MsgBox "Nenhuma peça com lista de corte e comprimento foi encontrada." & vbCrLf & _
               "Confira se as peças são de soldagem (estruturas) e têm a propriedade LENGTH.", _
               vbExclamation
        Exit Sub
    End If

    GravarCsv modelo
End Sub

' --------------------------------------------------------------------------
' Percorre todos os componentes da montagem (inclusive dentro de
' submontagens). Cada instância conta 1 vez: se a mesma peça aparece 4
' vezes na montagem, as quantidades dela são somadas 4 vezes.
' --------------------------------------------------------------------------
Sub ProcessarMontagem(montagem As Object)
    ' Componentes "leves" (lightweight) não dão acesso às propriedades:
    ' resolve todos antes.
    montagem.ResolveAllLightWeightComponents False

    Dim componentes As Variant
    componentes = montagem.GetComponents(False)   ' False = todos os níveis
    If IsEmpty(componentes) Then Exit Sub

    Dim i As Long
    Dim comp As Object
    Dim doc As Object
    For i = LBound(componentes) To UBound(componentes)
        Set comp = componentes(i)
        ' Pula componentes suprimidos e os marcados como "excluir da lista
        ' de materiais".
        If Not comp.IsSuppressed And Not comp.ExcludeFromBOM Then
            Set doc = comp.GetModelDoc2
            If Not doc Is Nothing Then
                ' Submontagens são puladas: as peças delas já estão na lista.
                If doc.GetType = DOC_PECA Then ProcessarPeca doc
            End If
        End If
    Next i
End Sub

' --------------------------------------------------------------------------
' Procura as pastas de lista de corte de uma peça.
' Na árvore do SolidWorks elas ficam dentro da pasta "Lista de corte"
' (tipo "SolidBodyFolder"), e cada grupo de corpos iguais é uma
' "CutListFolder".
' --------------------------------------------------------------------------
Sub ProcessarPeca(peca As Object)
    Dim recurso As Object
    Dim subRecurso As Object

    Set recurso = peca.FirstFeature
    Do While Not recurso Is Nothing
        If recurso.GetTypeName2 = "SolidBodyFolder" Then
            ' Atualiza a lista de corte (uma vez por arquivo) para os
            ' comprimentos estarem corretos.
            If Not atualizados.Exists(peca.GetPathName) Then
                recurso.GetSpecificFeature2.UpdateCutList
                atualizados.Add peca.GetPathName, True
            End If

            Set subRecurso = recurso.GetFirstSubFeature
            Do While Not subRecurso Is Nothing
                If subRecurso.GetTypeName2 = "CutListFolder" Then
                    ProcessarPastaCorte subRecurso
                End If
                Set subRecurso = subRecurso.GetNextSubFeature
            Loop
        End If
        Set recurso = recurso.GetNextFeature
    Loop
End Sub

' --------------------------------------------------------------------------
' Lê uma pasta da lista de corte: perfil, comprimento e quantos corpos
' (peças) iguais ela tem, e soma no dicionário.
' --------------------------------------------------------------------------
Sub ProcessarPastaCorte(pastaRecurso As Object)
    Dim quantidade As Long
    quantidade = pastaRecurso.GetSpecificFeature2.GetBodyCount
    If quantidade = 0 Then Exit Sub

    Dim propriedades As Object
    Set propriedades = pastaRecurso.CustomPropertyManager

    Dim textoComprimento As String
    textoComprimento = LerPropriedade(propriedades, PROPS_COMPRIMENTO)
    If textoComprimento = "" Then
        ' Sem comprimento (ex.: chapa): não é perfil, ignora.
        ignoradas = ignoradas + 1
        Exit Sub
    End If

    Dim comprimento As Double
    comprimento = Round(ConverterNumero(textoComprimento), CASAS_DECIMAIS)
    If comprimento <= 0 Then
        ignoradas = ignoradas + 1
        Exit Sub
    End If

    Dim perfil As String
    perfil = LerPropriedade(propriedades, PROPS_PERFIL)
    If perfil = "" Then perfil = NomeSemNumero(pastaRecurso.Name)
    ' O ";" é o separador do CSV: não pode aparecer dentro do nome.
    perfil = Trim(Replace(Replace(perfil, ";", ","), """", ""))

    ' A chave junta perfil e comprimento: peças iguais caem na mesma chave.
    Dim chave As String
    chave = perfil & ";" & Trim(Str(comprimento))
    If pecas.Exists(chave) Then
        pecas(chave) = pecas(chave) + quantidade
    Else
        pecas.Add chave, quantidade
    End If
End Sub

' --------------------------------------------------------------------------
' Funções auxiliares
' --------------------------------------------------------------------------

' Tenta cada nome da lista (separada por "|") e devolve o primeiro valor
' encontrado, já "resolvido" (ex.: a fórmula do LENGTH vira o número).
Function LerPropriedade(propriedades As Object, nomes As String) As String
    Dim lista As Variant
    Dim i As Integer
    Dim valor As String
    Dim resolvido As String
    Dim foiResolvido As Boolean

    lista = Split(nomes, "|")
    For i = LBound(lista) To UBound(lista)
        valor = ""
        resolvido = ""
        propriedades.Get5 lista(i), False, valor, resolvido, foiResolvido
        If Trim(resolvido) <> "" Then
            LerPropriedade = Trim(resolvido)
            Exit Function
        End If
    Next i
    LerPropriedade = ""
End Function

' Converte "1200,50", "1200.50" ou "1200.50mm" em número.
' Val() sempre usa ponto como decimal, por isso trocamos a vírgula.
Function ConverterNumero(texto As String) As Double
    Dim limpo As String
    Dim i As Integer
    Dim c As String
    For i = 1 To Len(texto)
        c = Mid(texto, i, 1)
        If (c >= "0" And c <= "9") Or c = "." Or c = "," Then limpo = limpo & c
    Next i
    ConverterNumero = Val(Replace(limpo, ",", "."))
End Function

' "TUBO 20X20<3>" vira "TUBO 20X20" (tira o número que o SolidWorks
' coloca no nome das pastas).
Function NomeSemNumero(nome As String) As String
    Dim posicao As Integer
    posicao = InStr(nome, "<")
    If posicao > 1 Then
        NomeSemNumero = Trim(Left(nome, posicao - 1))
    Else
        NomeSemNumero = Trim(nome)
    End If
End Function

' --------------------------------------------------------------------------
' Grava o CSV na pasta do arquivo aberto.
' --------------------------------------------------------------------------
Sub GravarCsv(modelo As Object)
    Dim caminhoModelo As String
    Dim caminhoCsv As String
    caminhoModelo = modelo.GetPathName
    ' Tira a extensão (.SLDASM / .SLDPRT) e acrescenta o final do nome.
    caminhoCsv = Left(caminhoModelo, InStrRev(caminhoModelo, ".") - 1) & "_lista_corte.csv"

    Dim arquivo As Integer
    Dim chave As Variant
    Dim totalPecas As Long

    On Error GoTo ErroGravar
    arquivo = FreeFile
    Open caminhoCsv For Output As #arquivo
    Print #arquivo, "perfil;comprimento;quantidade"
    For Each chave In pecas.Keys
        Print #arquivo, chave & ";" & pecas(chave)
        totalPecas = totalPecas + pecas(chave)
    Next chave
    Close #arquivo
    On Error GoTo 0

    Dim mensagem As String
    mensagem = "Lista de corte exportada:" & vbCrLf & caminhoCsv & vbCrLf & vbCrLf & _
               pecas.Count & " linhas, " & totalPecas & " peças."
    If ignoradas > 0 Then
        mensagem = mensagem & vbCrLf & ignoradas & _
                   " grupo(s) da lista de corte sem comprimento foram ignorados (ex.: chapas)."
    End If
    MsgBox mensagem, vbInformation
    Exit Sub

ErroGravar:
    MsgBox "Não foi possível gravar o arquivo:" & vbCrLf & caminhoCsv & vbCrLf & vbCrLf & _
           "Se ele estiver aberto no Excel, feche e rode a macro de novo.", vbCritical
End Sub
