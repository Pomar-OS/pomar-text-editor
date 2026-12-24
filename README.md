🇧🇷 Português · [🇺🇸 English](README.en.md)

# Pomar Editor de Texto

Textos simples e formatados como no TextEdit: abre e salva .txt, .rtf, .odt, .docx e .html.

Faz parte do **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, que dá o jeito do Mac a qualquer computador com Ubuntu 24.04, principalmente aos Macs antigos. O desenvolvimento acontece no `pomar-os`; este repositório é uma cópia sincronizada a cada versão, para quem quer estudar ou reaproveitar só este programa.

![Editor de Texto](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/editor-de-texto.webp)

## O que faz

- Texto formatado ou simples, com Converter em Texto Simples / Formatado (⇧⌘T)
- Abre e salva .txt (mantendo a codificação), .html, .odt, .docx e .rtf; o LibreOffice converte sem abrir janela
- Barra de formatação: estilos, fonte, tamanho, cores, negrito, itálico, sublinhado, alinhamento, espaçamento e listas
- Régua (⌘R) com recuos que se arrastam e painel Fontes (⌘T)
- Encontrar e Substituir (⌘F, ⌥⌘F) com todas as ocorrências marcadas
- Ortografia em português ao digitar, com sugestões no clique direito
- Contagem de palavras, Ajustar à Página, Abrir Recente, abas, Imprimir e Exportar como PDF

## Atalhos

| Atalho | O que faz |
|---|---|
| ⇧⌘T | texto simples / formatado |
| ⌘T | fontes |
| ⌘R | régua |
| ⌘F / ⌥⌘F | encontrar / substituir |
| ⌘B / ⌘I / ⌘U | negrito / itálico / sublinhado |
| ⇧⌘W | ajustar à página |
| ⌘P | imprimir |

## Usar

O jeito mais simples é instalar o Pomar OS inteiro: veja o [guia de instalação](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALAR.md).

Para estudar ou rodar só este programa num Ubuntu 24.04 com KDE Plasma 5, o código está em `src/` (com `src/comum/`, a biblioteca comum dos apps). As dependências de cada app estão na etapa `75-macos.sh` do pomar-os.

Os nomes que aparecem na tela vêm do pacote de marca (`src/comum/marca.py`).

## Testes

Os arquivos `teste_*.py` rodam sem tela (`QT_QPA_PLATFORM=offscreen`), com dados e serviços falsos.

## Licença e autores

GPL-3.0. Criado por **Alan Grossi** e **Claude** (Anthropic), 2026.

