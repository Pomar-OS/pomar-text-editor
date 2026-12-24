# Integrar: Editor de Texto (no lugar do Kate)

Tudo está em `scripts/remote/arquivos/editor/`. Fora desta pasta nada foi alterado.
O Kate continua instalado (40-desktop), só sai da Colheita e da Dock e deixa de ser o padrão do texto simples.
O LibreOffice (já instalado pelo 40-desktop) é o motor invisível de .docx/.rtf; o `hunspell-pt-br` (o `instalar.sh`
instala se faltar; ~1 MB, o mesmo dicionário do LibreOffice), o da ortografia.

## 1. Instalação (75-macos.sh)

Depois de instalar os apps do macOS (antes do bloco "7) Aplica agora na sessão aberta"):

```bash
# Editor de Texto (estilo TextEdit) no lugar do Kate, que fica de reserva; padrão de text/plain e RTF
bash "$ARQ/editor/instalar.sh" "$DESKTOP_USER" || aviso "Editor de Texto do Pomar não instalado (fica o Kate)"
```

No bloco `--remover`:

```bash
  bash "$ARQ/editor/instalar.sh" --remover "$DESKTOP_USER" || true
```

Pacote (opcional na linha `apt_i`, o `instalar.sh` também cuida): `hunspell-pt-br`.

## 2. Padrões, Dock e Colheita (fora desta pasta; não editei)

`70-usuario.sh`, junto dos outros `padrao` (o `instalar.sh` já grava o mesmo no mimeapps.list do usuário; estas
linhas mantêm o 70-usuario como fonte única):

```bash
padrao macbook-editor.desktop text/plain text/rtf application/rtf text/markdown text/x-log
```

(.docx e .odt continuam abrindo no LibreOffice Writer, que mostra tudo do arquivo; o Editor aparece em "Abrir com".
Para o Editor abrir .docx/.odt por padrão, acrescentar
`application/vnd.openxmlformats-officedocument.wordprocessingml.document application/vnd.oasis.opendocument.text`.)

Na Dock padrão (mesma linha do `for a in arquivos macbook-launchpad ...`): trocar `org.kde.kate` por `macbook-editor`:

```
... libreoffice-startcenter macbook-editor macbook-calculadora org.kde.konsole macbook-loja systemsettings; do
```

`macos/launchpad.py`, lista `PRIMEIRA`: trocar `'org.kde.kate.desktop'` por `'macbook-editor.desktop'`.

## 3. Marca (proposta; não editei os arquivos de marca)

No macOS o app se chama "TextEdit" (também em português). Para a marca `apple` mostrar "TextEdit" e a `pomar`
"Editor de Texto", acrescentar a chave `editor` — **as três mudanças juntas** (o `teste_marca.py` confere que
`PADRAO` = `marca/pomar/nomes`):

- `marca/pomar/nomes`: `editor=Editor de Texto` e `editor.genero=m`
- `marca/apple/nomes`: `editor=TextEdit` e `editor.genero=m`
- `comum/marca.py`, `PADRAO`: `'editor': 'Editor de Texto', 'editor.genero': 'm',`

Só depois disso, no `editor/macbook-editor.desktop`, logo abaixo de `Name=Editor de Texto`, acrescentar
`X-Pomar-Nome=editor` e `X-Pomar-Name[en]={editor}` (antes da chave existir, o aplicar-marca.sh escreveria "editor").
O app já lê o nome por `marca.nome('editor', 'Editor de Texto')` (títulos de diálogos, "Sair do …").
A Calculadora não precisa de chave: o nome é o mesmo nas duas marcas.

## 4. Testes (85-testes.sh)

```bash
teste_app "Editor de Texto"      editor/teste_editor.py   /usr/local/bin/macbook-editor
chk "Texto simples abre no Editor"     "[ \"\$(sess xdg-mime query default text/plain)\" = macbook-editor.desktop ]"
chk "Editor na Dock no lugar do Kate"  "ls $C/plank/dock1/launchers/ | grep -q macbook-editor.dockitem && ! ls $C/plank/dock1/launchers/ | grep -q org.kde.kate.dockitem"
chk "Kate fora da Colheita"            "grep -q '^NoDisplay=true' /usr/local/share/applications/org.kde.kate.desktop"
chk "Dicionário pt-BR para a ortografia" "[ -f /usr/share/hunspell/pt_BR.dic ]"
```

Nas capturas (`app 42-editor-de-texto kate`), trocar por (o Editor é de instância única; o arquivo de exemplo pode
ser qualquer .txt ou .docx):

```bash
  printf 'Lista de compras\n- pão\n- café\n' > /tmp/exemplo.txt
  app 42-editor-de-texto         macbook-editor /tmp/exemplo.txt
```

## 5. docs/DECISOES.md

| Data | Decisão | Motivo |
|---|---|---|
| 2026-12-24 | Editor de Texto próprio (`macbook-editor`, PyQt5, estilo TextEdit) no lugar do Kate, que fica de reserva (NoDisplay) e deixa de ser o padrão de text/plain e RTF | O Kate é um editor de programador, cheio de painéis. O nosso segue o TextEdit: texto formatado ou simples (⇧⌘T), barra de formatação, régua, painel Fontes, Encontrar/Substituir, Ajustar à Página, contagem de palavras, abas e PDF |
| 2026-12-24 | .docx/.rtf pelo LibreOffice sem janela (`soffice --headless --convert-to`, perfil próprio em ~/.cache/macbook-editor) | O Qt lê e grava HTML e grava ODT, mas não DOCX/RTF. O LibreOffice já está instalado; vira motor invisível (ODT do Qt → docx/rtf; docx/rtf/odt → HTML). O HTML do LibreOffice é ajustado para o Qt (tamanhos em pt, polegadas → pt). Sem LibreOffice, a mensagem diz o que instalar |
| 2026-12-24 | Ortografia pela libhunspell por ctypes, sem pacote Python novo | O dicionário `hunspell-pt-br` e a biblioteca já vêm com o LibreOffice; carregar leva ~1 s e roda numa linha de execução à parte, sem travar a janela |
| 2026-12-24 | Uma instância só (QLocalServer `macbook-editor-<uid>`) | Abrir vários arquivos pelo Celeiro não sobe um processo por arquivo: cada um abre numa janela nova do mesmo processo, como no Mac |

## 6. scripts/publicar/apps.py

```python
    dict(repo='pomar-text-editor', nome='Editor de Texto', en='Text Editor', pagina='editor-de-texto',
         papel='TextEdit', papel_en='TextEdit-like text editor',
         fontes=['editor'], bin='macbook-editor', imagens=['editor-de-texto', 'editor-de-texto-simples'],
         resumo='Textos simples e formatados como no TextEdit: abre e salva .txt, .rtf, .odt, .docx e .html.',
         resumo_en='Plain and rich text like TextEdit: opens and saves .txt, .rtf, .odt, .docx and .html.',
         itens=['Texto formatado ou simples, com Converter em Texto Simples / Formatado (⇧⌘T)',
                'Abre e salva .txt (mantendo a codificação), .html, .odt, .docx e .rtf; o LibreOffice converte sem abrir janela',
                'Barra de formatação: estilos, fonte, tamanho, cores, negrito, itálico, sublinhado, alinhamento, espaçamento e listas',
                'Régua (⌘R) com recuos que se arrastam e painel Fontes (⌘T)',
                'Encontrar e Substituir (⌘F, ⌥⌘F) com todas as ocorrências marcadas',
                'Ortografia em português ao digitar, com sugestões no clique direito',
                'Contagem de palavras, Ajustar à Página, Abrir Recente, abas, Imprimir e Exportar como PDF'],
         itens_en=['Rich or plain text, with Make Plain Text / Make Rich Text (⇧⌘T)',
                   'Opens and saves .txt (keeping the encoding), .html, .odt, .docx and .rtf; LibreOffice converts without opening a window',
                   'Format bar: styles, font, size, colors, bold, italic, underline, alignment, line spacing and lists',
                   'Ruler (⌘R) with draggable indents and a Fonts panel (⌘T)',
                   'Find and Replace (⌘F, ⌥⌘F) with every match highlighted',
                   'Portuguese spell checking as you type, with suggestions on right-click',
                   'Word count, Wrap to Page, Open Recent, tabs, Print and Export as PDF'],
         atalhos=[('⇧⌘T', 'texto simples / formatado', 'plain / rich text'), ('⌘T', 'fontes', 'fonts'),
                  ('⌘R', 'régua', 'ruler'), ('⌘F / ⌥⌘F', 'encontrar / substituir', 'find / replace'),
                  ('⌘B / ⌘I / ⌘U', 'negrito / itálico / sublinhado', 'bold / italic / underline'),
                  ('⇧⌘W', 'ajustar à página', 'wrap to page'), ('⌘P', 'imprimir', 'print')]),
```

EQUIVALENCIAS (macOS → Pomar):

| pt | en |
|---|---|
| TextEdit → Editor de Texto (`macbook-editor`) | TextEdit → Editor de Texto (`macbook-editor`) |
| TextEdit ▸ Formatar ▸ Converter em Texto Simples → o mesmo (⇧⌘T) | TextEdit ▸ Format ▸ Make Plain Text → the same (⇧⌘T) |
| TextEdit ▸ Formatar ▸ Ajustar à Página → o mesmo (⇧⌘W) | TextEdit ▸ Format ▸ Wrap to Page → the same (⇧⌘W) |
| Abrir/salvar .docx no TextEdit → pelo LibreOffice, sem janela | Opening/saving .docx in TextEdit → through LibreOffice, without a window |
| Painel Fontes (⌘T) → painel Fontes próprio (Família, Tipo, Tamanho) | Fonts panel (⌘T) → our own Fonts panel (Family, Typeface, Size) |
