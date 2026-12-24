# Editor de Texto

O TextEdit do macOS, feito para o Pomar OS (PyQt5). Substitui o Kate, que continua instalado como reserva (fora da
Colheita e da Dock). Na marca `apple`, o nome visível pode ser "TextEdit" (chave `editor` do pacote de marca).

## O que tem
- Texto **formatado** e **simples**, como o TextEdit; Formatar ▸ **Converter em Texto Simples / Formatado** (⇧⌘T).
- Abre e salva **.txt** (mantém a codificação e o fim de linha do arquivo), **.html**, **.odt**, **.docx** e **.rtf**
  (e abre .doc). O Qt grava HTML e ODT; o LibreOffice sem janela (`soffice --headless --convert-to`, perfil
  próprio) é o motor invisível para ler ODT/DOCX/RTF e gravar DOCX/RTF. Sem LibreOffice, a mensagem diz o que fazer.
- Barra de formatação: estilos de parágrafo (Título, Cabeçalho, Subcabeçalho, Corpo, Legenda, Monoespaçado), fonte,
  tipo, tamanho, cor do texto e de fundo, **B** *I* U, alinhamentos, espaçamento entre linhas e listas.
- **Régua** (⌘R) em centímetros, com os recuos do parágrafo que se arrastam. **Fontes** (⌘T): Família | Tipo | Tamanho.
- **Encontrar** (⌘F) e **Substituir** (⌥⌘F): todas as ocorrências marcadas, contagem, ⌘G / ⇧⌘G, ⌘E, Tudo
  (desfaz de uma vez), maiúsculas e palavra inteira.
- **Ortografia** ao digitar pelo Hunspell (`hunspell-pt-br`, por ctypes, sem pacote Python extra), sugestões,
  Aprender e Ignorar no clique direito; Verificar Documento Agora (⌘;).
- Visualizar ▸ Mostrar Contagem de Palavras; Formatar ▸ **Ajustar à Página / Ajustar à Janela** (⇧⌘W).
- Abrir Recente, Duplicar (⇧⌘S), Salvar Como (⌥⇧⌘S), Reverter, Mostrar no Finder/Celeiro, Exportar como PDF, Imprimir
  (⌘P), abas (Janela ▸ Mesclar Todas as Janelas / Mover Aba para Nova Janela), Transformações e Fala.
- Uma instância só: abrir outro arquivo pelo Celeiro abre uma janela nova no mesmo processo.
- Claro/escuro seguindo o sistema na hora; menus no padrão do projeto (barra global, ⌘ = Ctrl pelo keyd).

## Arquivos
- `editor.py` → `/usr/local/bin/macbook-editor`
- `formatos.py`, `ortografia.py` → `/usr/local/share/pomar/editor/`
- `macbook-editor.desktop` (MimeType de texto simples, RTF, ODT, DOCX, DOC, HTML, Markdown)
- `instalar.sh` (root: `instalar.sh <usuário>`, `--remover <usuário>`): instala, esconde o Kate da Colheita, troca o
  Kate pelo Editor na Dock e torna o Editor o padrão de text/plain, text/rtf, application/rtf, text/markdown e text/x-log.
- `teste_editor.py`: `python3 teste_editor.py [/usr/local/bin/macbook-editor]` (offscreen; as conversões pelo
  LibreOffice são puladas se não houver `soffice`).

Configuração: `~/.config/macbook-editor.json`; palavras aprendidas: `~/.config/macbook-editor/palavras.txt`;
conversões temporárias: `~/.cache/macbook-editor/`.

## Limites
- RTF e DOCX passam pelo LibreOffice: a primeira conversão da sessão leva alguns segundos. Recursos que o
  QTextDocument não tem (cabeçalho/rodapé, colunas, comentários, controle de alterações) não voltam ao salvar.
- No modo escuro, texto com cor preta explícita (vinda de um .docx) fica escuro no fundo escuro.
