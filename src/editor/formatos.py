"""Abrir e salvar documentos do Editor de Texto.

- .txt (e .md, .log, .csv...): texto simples; a codificação (UTF-8, com ou sem BOM, UTF-16, Windows-1252) e o fim de
  linha (LF ou CRLF) do arquivo são mantidos ao salvar.
- .html: o QTextDocument lê e grava direto.
- .odt: o Qt grava direto (QTextDocumentWriter, ODF); para ler, o LibreOffice converte para HTML.
- .docx, .doc e .rtf: o LibreOffice sem janela (`soffice --headless --convert-to`) é o motor invisível nos dois
  sentidos: ler (→ HTML) e salvar (ODT do Qt → docx/rtf). Usa um perfil próprio, para não brigar com um LibreOffice
  aberto. Sem LibreOffice, a mensagem diz o que instalar.
Gravação sempre por arquivo temporário + rename: um erro no meio não estraga o original.
"""
import os
import re
import shutil
import subprocess
import tempfile

from PyQt5.QtCore import QUrl
from PyQt5.QtGui import QTextDocument, QTextDocumentWriter

SIMPLES = {'txt', 'text', 'md', 'markdown', 'log', 'csv', 'tsv', 'ini', 'conf', 'cfg', 'json', 'xml', 'yaml', 'yml',
           'py', 'sh', 'c', 'h', 'cpp', 'js', 'css', 'tex', 'srt', 'nfo', ''}
RICOS = {'rtf': 'rtf', 'odt': 'odt', 'docx': 'docx', 'doc': 'doc', 'html': 'html', 'htm': 'html', 'xhtml': 'html'}
PRECISA_LO_LER = {'rtf', 'odt', 'docx', 'doc'}
PRECISA_LO_SALVAR = {'rtf', 'docx', 'doc'}
# Formatos do diálogo Salvar: (formato, nome no menu, extensão)
SALVAR_RICO = [('rtf', 'Texto Formatado (RTF)', 'rtf'), ('docx', 'Documento do Word (.docx)', 'docx'),
               ('odt', 'Documento OpenDocument (.odt)', 'odt'), ('html', 'Página Web (.html)', 'html')]
SALVAR_SIMPLES = [('txt', 'Texto Simples (.txt)', 'txt')]
MIME = {'txt': 'text/plain', 'rtf': 'text/rtf', 'odt': 'application/vnd.oasis.opendocument.text',
        'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'doc': 'application/msword', 'html': 'text/html'}


class SemLibreOffice(Exception):
    def __init__(self, acao='abrir'):
        super().__init__(f'Para {acao} este formato é preciso o LibreOffice (pacote libreoffice-writer), que '
                         'converte o documento sem abrir janela. Instale-o pela Loja ou salve como .odt, .html ou .txt.')


class ErroFormato(Exception):
    pass


def formato(caminho):
    """'txt', 'rtf', 'odt', 'docx', 'doc' ou 'html', pela extensão (desconhecida = texto simples)."""
    ext = os.path.splitext(caminho or '')[1][1:].lower()
    return RICOS.get(ext, 'txt')


def e_rico(fmt):
    return fmt != 'txt'


def soffice():
    """O executável do LibreOffice, ou None. MACBOOK_EDITOR_SOFFICE troca (testes)."""
    p = os.environ.get('MACBOOK_EDITOR_SOFFICE')
    if p is not None:
        return p if p and (os.path.isfile(p) or shutil.which(p)) else None
    for n in ('soffice', 'libreoffice'):
        w = shutil.which(n)
        if w:
            return w
    return None


def pasta_cache():
    base = os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache')
    p = os.path.join(base, 'macbook-editor')
    os.makedirs(p, exist_ok=True)
    return p


def converter_lo(origem, destino_fmt, pasta_saida, tempo=180):
    """Converte com o LibreOffice sem janela; devolve o caminho do arquivo convertido."""
    so = soffice()
    if not so:
        raise SemLibreOffice('abrir' if destino_fmt == 'html' else 'salvar')
    perfil = 'file://' + os.path.join(pasta_cache(), 'perfil-libreoffice')
    filtro = {'html': 'html:HTML (StarWriter)', 'docx': 'docx:MS Word 2007 XML', 'rtf': 'rtf:Rich Text Format',
              'doc': 'doc:MS Word 97', 'odt': 'odt:writer8'}.get(destino_fmt, destino_fmt)
    cmd = [so, '-env:UserInstallation=' + perfil, '--headless', '--norestore', '--nologo', '--nodefault',
           '--convert-to', filtro, '--outdir', pasta_saida, origem]
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=tempo,
                           env=dict(os.environ, SAL_USE_VCLPLUGIN='svp'))
    except subprocess.TimeoutExpired:
        raise ErroFormato('O LibreOffice demorou demais para converter o documento.')
    except OSError as e:
        raise ErroFormato(f'Não foi possível rodar o LibreOffice: {e}')
    saida = os.path.join(pasta_saida, os.path.splitext(os.path.basename(origem))[0] + '.' + destino_fmt)
    if not os.path.isfile(saida):
        erro = (r.stderr or b'').decode(errors='replace').strip().splitlines()[-1:] or ['sem mensagem']
        raise ErroFormato(f'O LibreOffice não converteu o documento ({erro[0]}).')
    return saida


# ---------------------------------------------------------------- texto simples

def ler_texto(caminho):
    """(texto, codificação, fim de linha)."""
    with open(caminho, 'rb') as f:
        dados = f.read()
    if dados.startswith(b'\xef\xbb\xbf'):
        cod = 'utf-8-sig'
    elif dados.startswith((b'\xff\xfe', b'\xfe\xff')):
        cod = 'utf-16'
    else:
        try:
            dados.decode('utf-8')
            cod = 'utf-8'
        except UnicodeDecodeError:
            cod = 'cp1252'
    texto = dados.decode(cod, errors='replace')
    fim = '\r\n' if '\r\n' in texto else '\n'
    return texto.replace('\r\n', '\n').replace('\r', '\n'), cod, fim


def _gravar(caminho, dados):
    pasta = os.path.dirname(os.path.abspath(caminho))
    fd, tmp = tempfile.mkstemp(prefix='.salvando-', dir=pasta)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(dados)
        try:
            if os.path.exists(caminho):
                shutil.copymode(caminho, tmp)
            else:                          # arquivo novo: as permissões de sempre (umask), não as 0600 do mkstemp
                m = os.umask(0)
                os.umask(m)
                os.chmod(tmp, 0o666 & ~m)
        except OSError:
            pass
        os.replace(tmp, caminho)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def gravar_texto(caminho, texto, cod='utf-8', fim='\n'):
    t = texto.replace('\u2029', '\n').replace('\u2028', '\n')
    if fim != '\n':
        t = t.replace('\n', fim)
    try:
        dados = t.encode(cod)
    except (UnicodeEncodeError, LookupError):
        dados = t.encode('utf-8')          # caractere que a codificação antiga não tem: passa a UTF-8
        cod = 'utf-8'
    _gravar(caminho, dados)
    return cod


# ---------------------------------------------------------------- abrir

def _pol_para_pt(css):
    return re.sub(r'(-?\d*\.?\d+)in\b', lambda m: f'{float(m.group(1)) * 72:.1f}pt', css)


def ajustar_html_lo(texto):
    """O HTML do LibreOffice no jeito que o QTextDocument entende:
    - o `p.western { font-size: 12pt }` do cabeçalho venceria o tamanho de cada trecho (títulos ficariam em 12 pt);
    - <font size="6" style="font-size: 24pt">: vale o pt, não o size relativo;
    - medidas em polegadas (margin-top: 0.19in) viram pt, que o Qt lê."""
    texto = re.sub(r'(<style[^>]*>)(.*?)(</style>)',
                   lambda m: m.group(1) + _pol_para_pt(re.sub(r'font-size:\s*[^;}]+;?', '', m.group(2))) + m.group(3),
                   texto, flags=re.S | re.I)
    texto = re.sub(r'<font([^>]*?)\s+size="[^"]*"([^>]*style="[^"]*font-size)', r'<font\1\2', texto)
    texto = re.sub(r'style="([^"]*)"', lambda m: 'style="' + _pol_para_pt(m.group(1)) + '"', texto)
    return texto


def abrir(caminho, doc):
    """Carrega o arquivo no QTextDocument. Devolve {'formato', 'rico', 'codificacao', 'fim', 'temp'}."""
    fmt = formato(caminho)
    info = {'formato': fmt, 'rico': e_rico(fmt), 'codificacao': 'utf-8', 'fim': '\n', 'temp': None}
    if fmt == 'txt':
        texto, info['codificacao'], info['fim'] = ler_texto(caminho)
        doc.setPlainText(texto)
        return info
    if fmt == 'html':
        texto, info['codificacao'], _ = ler_texto(caminho)
        doc.setBaseUrl(QUrl.fromLocalFile(os.path.dirname(os.path.abspath(caminho)) + '/'))
        doc.setHtml(texto)
        return info
    # rtf, odt, docx, doc: o LibreOffice converte para HTML numa pasta temporária (com as imagens)
    temp = tempfile.mkdtemp(prefix='abrir-', dir=pasta_cache())
    # cópia com nome simples: o LibreOffice tropeça em alguns nomes (vírgula, dois pontos)
    copia = os.path.join(temp, 'documento.' + os.path.splitext(caminho)[1][1:].lower())
    shutil.copyfile(caminho, copia)
    try:
        html = converter_lo(copia, 'html', temp)
    except Exception:
        shutil.rmtree(temp, ignore_errors=True)
        raise
    texto, _, _ = ler_texto(html)
    texto = ajustar_html_lo(texto)
    doc.setBaseUrl(QUrl.fromLocalFile(temp + '/'))
    doc.setHtml(texto)
    info['temp'] = temp
    return info


# ---------------------------------------------------------------- salvar

def salvar(doc, caminho, fmt, cod='utf-8', fim='\n'):
    """Grava o documento no formato pedido. Devolve a codificação usada (texto simples)."""
    if fmt == 'txt':
        return gravar_texto(caminho, doc.toPlainText(), cod, fim)
    if fmt == 'html':
        _gravar(caminho, doc.toHtml(b'utf-8').encode('utf-8'))
        return 'utf-8'
    temp = tempfile.mkdtemp(prefix='salvar-', dir=pasta_cache())
    try:
        doc = tamanhos_explicitos(doc)
        odt = os.path.join(temp, 'documento.odt')
        w = QTextDocumentWriter(odt, b'odf')
        if not w.write(doc):
            raise ErroFormato('Não foi possível gerar o documento OpenDocument.')
        if fmt == 'odt':
            with open(odt, 'rb') as f:
                _gravar(caminho, f.read())
            return 'utf-8'
        if fmt not in PRECISA_LO_SALVAR:
            raise ErroFormato(f'Formato desconhecido: {fmt}')
        saida = converter_lo(odt, fmt, os.path.join(temp, 'saida'))
        with open(saida, 'rb') as f:
            _gravar(caminho, f.read())
        return 'utf-8'
    finally:
        shutil.rmtree(temp, ignore_errors=True)


# Títulos vindos de HTML (<h1>...) têm tamanho relativo, que o ODF/Word não guardam: vira tamanho em pontos
_AJUSTE = {-2: 0.7, -1: 0.85, 1: 1.2, 2: 1.5, 3: 2.0, 4: 2.4}


def tamanhos_explicitos(doc):
    from PyQt5.QtGui import QTextCharFormat, QTextCursor, QTextFormat
    if not any(_tem_ajuste(doc)):
        return doc
    d = doc.clone()
    base = d.defaultFont().pointSizeF() if d.defaultFont().pointSizeF() > 0 else 12
    b = d.begin()
    while b.isValid():
        it = b.begin()
        while not it.atEnd():
            fr = it.fragment()
            f = fr.charFormat()
            if f.hasProperty(QTextFormat.FontSizeAdjustment) and not f.hasProperty(QTextFormat.FontPointSize):
                adj = f.intProperty(QTextFormat.FontSizeAdjustment)
                n = QTextCharFormat()
                n.setFontPointSize(round(base * _AJUSTE.get(adj, 1.0)))
                c = QTextCursor(d)
                c.setPosition(fr.position())
                c.setPosition(fr.position() + fr.length(), QTextCursor.KeepAnchor)
                c.mergeCharFormat(n)
            it += 1
        b = b.next()
    return d


def _tem_ajuste(doc):
    from PyQt5.QtGui import QTextFormat
    b = doc.begin()
    while b.isValid():
        it = b.begin()
        while not it.atEnd():
            if it.fragment().charFormat().hasProperty(QTextFormat.FontSizeAdjustment):
                yield True
                return
            it += 1
        b = b.next()


def documento_de(caminho):
    """Atalho para os testes: abre num QTextDocument novo."""
    d = QTextDocument()
    info = abrir(caminho, d)
    return d, info
