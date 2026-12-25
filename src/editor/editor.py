#!/usr/bin/env python3
"""Editor de Texto: o TextEdit do macOS. Texto formatado e texto simples, em janelas ou abas.

- Abre e salva .txt, .rtf, .odt, .docx e .html (o LibreOffice sem janela converte .rtf/.docx; ver formatos.py).
- Formatar ▸ Converter em Texto Simples / Formatado (⇧⌘T), como no TextEdit.
- Barra de formatação: estilos de parágrafo, fonte, tipo, tamanho, cor do texto e de fundo, B I U, alinhamento,
  espaçamento entre linhas e listas. Régua (⌘R) com recuos que se arrastam. Painel Fontes (⌘T).
- Encontrar (⌘F) e Substituir (⌥⌘F), com todas as ocorrências marcadas; ⌘G / ⇧⌘G; ⌘E usa a seleção.
- Ortografia ao digitar pelo Hunspell (pt-BR), com sugestões no clique direito.
- Contagem de palavras, Ajustar à Janela / à Página (⇧⌘W), Abrir Recente, Imprimir (⌘P) e Exportar como PDF.
- Uma instância só: abrir outro arquivo pelo app Arquivos abre uma janela nova no mesmo processo.
"""
import json
import os
import shutil
import sys
import threading

AQUI = os.path.dirname(os.path.abspath(__file__))
for _p in (AQUI, '/usr/local/share/pomar/editor', os.path.join(AQUI, '..', 'comum')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import formatos as F                 # noqa: E402
import ortografia as O               # noqa: E402

try:
    import marca                     # comum/marca.py
except ImportError:
    marca = None
try:
    import som                        # comum/som.py: sons do sistema (Ajustes ▸ Som)
except ImportError:
    som = None
if som:
    som.ligar_beep()                  # QApplication.beep() toca o som de alerta escolhido
try:
    import macmenu
except ImportError:
    macmenu = None

from PyQt5.QtCore import (QEvent, QFileSystemWatcher, QPointF, QRectF, QSize, QTimer, QUrl, Qt,  # noqa: E402
                          pyqtSignal)
from PyQt5.QtGui import (QBrush, QColor, QFont, QFontDatabase, QFontMetricsF, QIcon, QKeySequence, QPainter,  # noqa: E402
                         QPainterPath, QPalette, QPen, QPixmap, QPolygonF, QSyntaxHighlighter, QTextBlockFormat,
                         QTextCharFormat, QTextCursor, QTextDocument, QTextFormat, QTextListFormat)
from PyQt5.QtNetwork import QLocalServer, QLocalSocket   # noqa: E402
from PyQt5.QtPrintSupport import QPrintDialog, QPrinter   # noqa: E402
from PyQt5.QtWidgets import (QAction, QApplication, QCheckBox, QColorDialog, QComboBox, QDialog,  # noqa: E402
                             QFileDialog, QFontComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QMainWindow, QMenu, QMessageBox, QPushButton, QSizePolicy, QTabWidget,
                             QTextEdit, QToolButton, QVBoxLayout, QWidget, QWidgetAction)

__version__ = '1.0.0'
AZUL = QColor('#0a84ff')
CFG_DIR = os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')
CONFIG = os.path.join(CFG_DIR, 'macbook-editor.json')
APARENCIA = os.path.join(CFG_DIR, 'macbook-aparencia')
SERVIDOR = f'macbook-editor-{os.getuid()}'
TAMANHOS = [9, 10, 11, 12, 13, 14, 18, 24, 36, 48, 64, 72, 96, 144, 288]
LARGURA_PAGINA = 612                     # 8,5" a 72 pt menos margens, como o "Ajustar à Página" do TextEdit
JANELAS = []


def nome_app():
    return marca.nome('editor', 'Editor de Texto') if marca else 'Editor de Texto'


def tema_escuro():
    v = os.environ.get('MACBOOK_APARENCIA', '').strip()
    if v in ('claro', 'escuro'):
        return v == 'escuro'
    try:
        with open(APARENCIA) as f:
            return f.read().strip() == 'escuro'
    except OSError:
        app = QApplication.instance()
        return bool(app) and app.palette().color(QPalette.Window).lightness() < 128


def paleta(escuro):
    p = QPalette()
    if escuro:
        cores = dict(Window='#2b2b2d', WindowText='#f2f2f4', Base='#1e1e1e', AlternateBase='#262628', Text='#f2f2f4',
                     Button='#3a3a3c', ButtonText='#f2f2f4', ToolTipBase='#2c2c2e', ToolTipText='#f2f2f4',
                     PlaceholderText='#8e8e93', Mid='#48484a', Dark='#1c1c1e', Light='#5a5a5e')
    else:
        cores = dict(Window='#ececee', WindowText='#1c1c1e', Base='#ffffff', AlternateBase='#f4f4f6', Text='#1c1c1e',
                     Button='#ffffff', ButtonText='#1c1c1e', ToolTipBase='#ffffff', ToolTipText='#1c1c1e',
                     PlaceholderText='#8e8e93', Mid='#c7c7cc', Dark='#a0a0a6', Light='#ffffff')
    for k, v in cores.items():
        p.setColor(getattr(QPalette, k), QColor(v))
    p.setColor(QPalette.Highlight, QColor('#3f638b') if escuro else QColor('#b3d7ff'))
    p.setColor(QPalette.HighlightedText, QColor('#ffffff') if escuro else QColor('#000000'))
    p.setColor(QPalette.Link, AZUL)
    for k in ('Text', 'WindowText', 'ButtonText'):
        p.setColor(QPalette.Disabled, getattr(QPalette, k), QColor('#6e6e73' if escuro else '#a0a0a6'))
    return p


# ---------------------------------------------------------------- configuração

def ler_cfg():
    try:
        with open(CONFIG, encoding='utf-8') as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def gravar_cfg(d):
    try:
        os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
        with open(CONFIG + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(CONFIG + '.tmp', CONFIG)
    except OSError:
        pass


CFG = {}


def cfg(chave, padrao=None):
    return CFG.get(chave, padrao)


def definir_cfg(chave, valor):
    CFG[chave] = valor
    gravar_cfg(CFG)


def recentes():
    return [c for c in CFG.get('recentes', []) if os.path.exists(c)]


def lembrar_recente(caminho):
    r = [c for c in CFG.get('recentes', []) if c != caminho]
    definir_cfg('recentes', ([caminho] + r)[:12])


# ---------------------------------------------------------------- ícones desenhados

def icone(nome, cor, tam=18):
    """Ícones da barra de formatação, desenhados aqui (alinhamentos, listas, espaçamento, cores)."""
    px = QPixmap(tam * 2, tam * 2)
    px.setDevicePixelRatio(2)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(cor), 1.4, Qt.SolidLine, Qt.RoundCap))
    s = tam
    linhas = lambda xs: [p.drawLine(QPointF(a, y), QPointF(b, y)) for a, b, y in xs]   # noqa: E731
    if nome == 'esquerda':
        linhas([(3, s - 3, 4.5), (3, s - 7, 7.5), (3, s - 3, 10.5), (3, s - 8, 13.5)])
    elif nome == 'centro':
        linhas([(3, s - 3, 4.5), (5.5, s - 5.5, 7.5), (3, s - 3, 10.5), (6, s - 6, 13.5)])
    elif nome == 'direita':
        linhas([(3, s - 3, 4.5), (7, s - 3, 7.5), (3, s - 3, 10.5), (8, s - 3, 13.5)])
    elif nome == 'justificar':
        linhas([(3, s - 3, 4.5), (3, s - 3, 7.5), (3, s - 3, 10.5), (3, s - 3, 13.5)])
    elif nome == 'lista':
        p.setBrush(QColor(cor))
        for y in (5, 9, 13):
            p.drawEllipse(QPointF(4.5, y), 1.1, 1.1)
        linhas([(8, s - 3, 5), (8, s - 3, 9), (8, s - 3, 13)])
    elif nome == 'espacamento':
        linhas([(8, s - 3, 5), (8, s - 3, 9), (8, s - 3, 13)])
        p.drawLine(QPointF(4, 3.5), QPointF(4, 14.5))
        p.drawPolyline(QPolygonF([QPointF(2.3, 5.3), QPointF(4, 3.5), QPointF(5.7, 5.3)]))
        p.drawPolyline(QPolygonF([QPointF(2.3, 12.7), QPointF(4, 14.5), QPointF(5.7, 12.7)]))
    elif nome == 'estilos':
        f = QFont()
        f.setPixelSize(13)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(0, 0, s, s), Qt.AlignCenter, '¶')
    p.end()
    return QIcon(px)


class BotaoCor(QToolButton):
    """Quadradinho com a cor atual; o menu tem a grade de cores do Mac e "Mostrar Cores…"."""
    escolhida = pyqtSignal(QColor)
    GRADE = ['#000000', '#434343', '#7f7f7f', '#b7b7b7', '#d9d9d9', '#ffffff',
             '#ff3b30', '#ff9500', '#ffcc00', '#34c759', '#00c7be', '#007aff',
             '#5856d6', '#af52de', '#ff2d55', '#a2845e', '#8e0000', '#0b3d91']

    def __init__(self, dica, cor, fundo=False, pai=None):
        super().__init__(pai)
        self.cor, self.fundo = QColor(cor), fundo
        self.setToolTip(dica)
        self.setFixedSize(30, 24)
        self.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(self)
        w = QWidget()
        g = QGridLayout(w)
        g.setContentsMargins(8, 8, 8, 4)
        g.setSpacing(4)
        for i, c in enumerate(self.GRADE):
            b = QPushButton()
            b.setFixedSize(20, 20)
            b.setStyleSheet(f'background: {c}; border: 1px solid rgba(128,128,128,0.5); border-radius: 4px;')
            b.clicked.connect(lambda _=False, c=c: (m.close(), self._escolher(QColor(c))))
            g.addWidget(b, i // 6, i % 6)
        wa = QWidgetAction(m)
        wa.setDefaultWidget(w)
        m.addAction(wa)
        if fundo:
            m.addAction('Sem Cor de Fundo', lambda: self._escolher(QColor(Qt.transparent)))
        m.addAction('Mostrar Cores…', self._dialogo)
        self.setMenu(m)

    def _dialogo(self):
        c = QColorDialog.getColor(self.cor, self, 'Cores', QColorDialog.ShowAlphaChannel)
        if c.isValid():
            self._escolher(c)

    def _escolher(self, c):
        self.definir(c)
        self.escolhida.emit(c)

    def definir(self, c):
        self.cor = QColor(c)
        self.update()

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(6, 5, 18, 14)
        p.setPen(QPen(QColor(128, 128, 128, 160), 1))
        if self.cor.alpha() == 0:
            p.setBrush(Qt.white)
            p.drawRoundedRect(r, 3, 3)
            p.setPen(QPen(QColor('#ff3b30'), 1.4))
            p.drawLine(r.bottomLeft() + QPointF(2, -2), r.topRight() + QPointF(-2, 2))
        else:
            p.setBrush(self.cor)
            p.drawRoundedRect(r, 3, 3)


# ---------------------------------------------------------------- ortografia

class Sublinhado(QSyntaxHighlighter):
    """Sublinha em vermelho pontilhado as palavras que o Hunspell não conhece."""

    def __init__(self, doc, ort):
        super().__init__(doc)
        self.ort = ort
        self.fmt = QTextCharFormat()
        self.fmt.setUnderlineStyle(QTextCharFormat.SpellCheckUnderline)
        self.fmt.setUnderlineColor(QColor('#ff3b30'))

    def highlightBlock(self, texto):
        if not self.ort or len(texto) > 20000:
            return
        for ini, tam, _ in self.ort.erros(texto):
            self.setFormat(ini, tam, self.fmt)


ORTOGRAFIA = {'obj': None, 'carregando': False, 'esperando': []}


def ortografia(callback=None):
    """O verificador (carregado uma vez, numa linha de execução à parte: o dicionário leva ~1 s)."""
    if ORTOGRAFIA['obj'] is not None or os.environ.get('MACBOOK_EDITOR_SEM_ORTOGRAFIA'):
        if callback and ORTOGRAFIA['obj']:
            callback(ORTOGRAFIA['obj'])
        return ORTOGRAFIA['obj']
    if callback:
        ORTOGRAFIA['esperando'].append(callback)
    if not ORTOGRAFIA['carregando']:
        ORTOGRAFIA['carregando'] = True

        def carregar():
            ORTOGRAFIA['pronto'] = O.Ortografia.carregar()
        t = threading.Thread(target=carregar, daemon=True)
        t.start()

        def ver():
            if t.is_alive():
                QTimer.singleShot(100, ver)
                return
            ORTOGRAFIA['obj'] = ORTOGRAFIA.get('pronto') or False
            for cb in ORTOGRAFIA['esperando']:
                if ORTOGRAFIA['obj']:
                    cb(ORTOGRAFIA['obj'])
            ORTOGRAFIA['esperando'] = []
        QTimer.singleShot(100, ver)
    return None


# ---------------------------------------------------------------- documento

class Documento(QTextEdit):
    """Um documento: o texto, onde está gravado, o formato e o modo (formatado ou simples)."""
    estado = pyqtSignal()

    def __init__(self, rico=True, pai=None):
        super().__init__(pai)
        self.caminho, self.sugestao = None, None
        self.formato = 'rtf' if rico else 'txt'
        self.rico = rico
        self.codificacao, self.fim, self.temp = 'utf-8', '\n', None
        self.pagina = False
        self.sublinhado = None
        self.realces = []
        self.setFrameShape(QFrame.NoFrame)
        self.setTabStopDistance(36)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)
        self.document().setDocumentMargin(18)
        self._modo(rico)
        self.document().setModified(False)
        self.document().modificationChanged.connect(lambda *_: self.estado.emit())

    # ---------- modo formatado / simples
    def fonte_padrao(self):
        if self.rico:
            f = QFont(QApplication.font().family())
            f.setPointSize(12)
        else:
            f = QFontDatabase.systemFont(QFontDatabase.FixedFont)
            f.setPointSize(11)
        return f

    def _modo(self, rico):
        self.rico = rico
        self.setAcceptRichText(rico)
        self.document().setDefaultFont(self.fonte_padrao())
        self.setFont(self.fonte_padrao())
        if not rico:
            self.setCurrentCharFormat(QTextCharFormat())

    def nome(self):
        if self.caminho:
            return os.path.basename(self.caminho)
        return self.sugestao or 'Sem Título'

    def modificado(self):
        return self.document().isModified()

    def vazio(self):
        return self.caminho is None and not self.modificado() and not self.toPlainText()

    def para_simples(self):
        texto = self.toPlainText()
        self._modo(False)
        self.setPlainText(texto)
        self.formato = 'txt'
        self._renomear_sugestao('txt')
        self.document().setModified(True)

    def para_formatado(self):
        texto = self.toPlainText()
        self._modo(True)
        self.document().clear()
        self.setCurrentCharFormat(QTextCharFormat())
        self.setPlainText(texto)
        c = QTextCursor(self.document())
        c.select(QTextCursor.Document)
        f = QTextCharFormat()
        f.setFont(self.fonte_padrao())
        c.mergeCharFormat(f)
        self.formato = 'rtf' if F.soffice() else 'odt'
        self._renomear_sugestao(self.formato)
        self.document().setModified(True)

    def _renomear_sugestao(self, ext):
        base = os.path.splitext(self.nome())[0]
        if self.caminho:
            self.sugestao = base + '.' + ext
            self.pasta_sugerida = os.path.dirname(self.caminho)
            self.caminho = None          # o próximo ⌘S pergunta onde salvar, com a extensão nova
        elif self.sugestao:
            self.sugestao = base + '.' + ext

    # ---------- página
    def ajustar_pagina(self, v):
        self.pagina = v
        if v:
            self.setLineWrapMode(QTextEdit.FixedPixelWidth)
            self.setLineWrapColumnOrWidth(LARGURA_PAGINA)
        else:
            self.setLineWrapMode(QTextEdit.WidgetWidth)
        self._margens()

    def _margens(self):
        if self.pagina:
            sobra = max(0, self.width() - LARGURA_PAGINA - 2 * self.document().documentMargin()
                        - self.verticalScrollBar().sizeHint().width())
            m = int(sobra / 2)
            self.setViewportMargins(m, 0, m, 0)
        else:
            self.setViewportMargins(0, 0, 0, 0)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._margens()

    # ---------- ortografia
    def verificar(self, ort):
        if ort and self.sublinhado is None:
            self.sublinhado = Sublinhado(self.document(), ort)
        elif not ort and self.sublinhado is not None:
            self.sublinhado.setDocument(None)
            self.sublinhado = None

    def palavra_no_cursor(self, c):
        c = QTextCursor(c)
        bloco = c.block().text()
        pos = c.positionInBlock()
        for m in O.PALAVRA.finditer(bloco):
            if m.start() <= pos <= m.end():
                c.setPosition(c.block().position() + m.start())
                c.setPosition(c.block().position() + m.end(), QTextCursor.KeepAnchor)
                return c, m.group(0)
        return None, ''

    def _menu(self, pos):
        if macmenu:
            m = macmenu.menu_texto(self)
        else:
            m = self.createStandardContextMenu()
        c = self.cursorForPosition(pos)
        if not self.textCursor().hasSelection():
            self.setTextCursor(c)
        ort = ORTOGRAFIA['obj'] if self.sublinhado else None
        if ort:
            cw, palavra = self.palavra_no_cursor(c)
            if cw and not ort.correta(palavra):
                primeiro = m.actions()[0] if m.actions() else None
                sug = ort.sugestoes(palavra)
                novos = []
                for s in sug or []:
                    a = QAction(s, m)
                    a.triggered.connect(lambda _=False, s=s, cw=cw: self._trocar(cw, s))
                    novos.append(a)
                if not sug:
                    a = QAction('Nenhuma Sugestão', m)
                    a.setEnabled(False)
                    novos.append(a)
                sep = QAction(m)
                sep.setSeparator(True)
                a1 = QAction('Aprender Ortografia', m)
                a1.triggered.connect(lambda: (ort.aprender(palavra), self.sublinhado.rehighlight()))
                a2 = QAction('Ignorar Ortografia', m)
                a2.triggered.connect(lambda: (ort.ignorar(palavra), self.sublinhado.rehighlight()))
                sep2 = QAction(m)
                sep2.setSeparator(True)
                for a in novos + [sep, a1, a2, sep2]:
                    m.insertAction(primeiro, a) if primeiro else m.addAction(a)
        m.setAttribute(Qt.WA_DeleteOnClose)
        m.popup(self.viewport().mapToGlobal(pos))
        self._ultimo_menu = m

    def _trocar(self, c, texto):
        c.beginEditBlock()
        c.insertText(texto)
        c.endEditBlock()

    # ---------- colar
    def insertFromMimeData(self, fonte):
        if not self.rico:
            if fonte.hasText():
                self.textCursor().insertText(fonte.text())
            return
        super().insertFromMimeData(fonte)

    def canInsertFromMimeData(self, fonte):
        return fonte.hasText() or (self.rico and (fonte.hasHtml() or fonte.hasImage())) or super().canInsertFromMimeData(fonte)

    def fechar(self):
        if self.temp:
            shutil.rmtree(self.temp, ignore_errors=True)
            self.temp = None


# ---------------------------------------------------------------- régua

class Regua(QWidget):
    """Régua em centímetros com os recuos do parágrafo: primeira linha (▼) e esquerdo (▲); arrastar muda."""
    PX_CM = 96 / 2.54

    def __init__(self, janela):
        super().__init__(janela)
        self.janela = janela
        self.setFixedHeight(24)
        self.arrastando = None
        self.setMouseTracking(True)

    def _doc(self):
        return self.janela.doc()

    def _origem(self):
        d = self._doc()
        if not d:
            return 0
        x = self.mapFromGlobal(d.viewport().mapToGlobal(d.viewport().rect().topLeft())).x()
        return x + d.document().documentMargin() - d.horizontalScrollBar().value()

    def _recuos(self):
        d = self._doc()
        b = d.textCursor().blockFormat()
        esq = b.leftMargin() + b.indent() * d.document().indentWidth()
        return esq, esq + b.textIndent()

    def paintEvent(self, _):
        d = self._doc()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        esc = tema_escuro()
        p.fillRect(self.rect(), QColor('#2b2b2d') if esc else QColor('#f4f4f6'))
        p.setPen(QColor(0, 0, 0, 90) if not esc else QColor(0, 0, 0, 160))
        p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)
        if not d:
            return
        x0 = self._origem()
        traco = QColor('#8e8e93')
        f = QFont(self.font())
        f.setPixelSize(9)
        p.setFont(f)
        n = 0
        while True:
            x = x0 + n * self.PX_CM / 4
            if x > self.width():
                break
            if n % 4 == 0:
                p.setPen(traco)
                p.drawLine(QPointF(x, self.height() - 9), QPointF(x, self.height() - 1))
                if n:
                    p.drawText(QRectF(x - 10, 1, 20, 11), Qt.AlignCenter, str(n // 4))
            else:
                p.setPen(traco)
                h = 5 if n % 2 == 0 else 3
                p.drawLine(QPointF(x, self.height() - h - 1), QPointF(x, self.height() - 1))
            n += 1
        esq, prim = self._recuos()
        p.setPen(Qt.NoPen)
        p.setBrush(AZUL)
        for x, cima in ((x0 + prim, True), (x0 + esq, False)):
            if cima:
                tri = QPolygonF([QPointF(x - 5, 2), QPointF(x + 5, 2), QPointF(x, 8)])
            else:
                tri = QPolygonF([QPointF(x - 5, self.height() - 3), QPointF(x + 5, self.height() - 3),
                                 QPointF(x, self.height() - 9)])
            p.drawPolygon(tri)

    def mousePressEvent(self, e):
        if not self._doc():
            return
        x0 = self._origem()
        esq, prim = self._recuos()
        if abs(e.x() - (x0 + prim)) < 7 and e.y() < self.height() / 2:
            self.arrastando = 'primeira'
        elif abs(e.x() - (x0 + esq)) < 7:
            self.arrastando = 'esquerda'

    def mouseMoveEvent(self, e):
        if not self.arrastando:
            return
        d = self._doc()
        x = max(0, e.x() - self._origem())
        passo = self.PX_CM / 4
        x = round(x / passo) * passo
        esq, prim = self._recuos()
        c = d.textCursor()
        b = QTextBlockFormat()
        if self.arrastando == 'esquerda':
            b.setLeftMargin(x)
            b.setIndent(0)
            b.setTextIndent(prim - x)
        else:
            b.setTextIndent(x - esq)
        c.mergeBlockFormat(b)
        self.update()

    def mouseReleaseEvent(self, _):
        self.arrastando = None


# ---------------------------------------------------------------- busca

class BarraBusca(QFrame):
    """A barra de Encontrar do TextEdit: campo, contagem, ◀ ▶, Substituir e Concluído."""

    def __init__(self, janela):
        super().__init__(janela)
        self.janela = janela
        self.setObjectName('busca')
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 6, 10, 6)
        v.setSpacing(5)
        h = QHBoxLayout()
        self.substituir_cb = QCheckBox('Substituir')
        self.campo = QLineEdit()
        self.campo.setPlaceholderText('Encontrar')
        self.campo.setClearButtonEnabled(True)
        self.contagem = QLabel('')
        self.contagem.setObjectName('contagem')
        self.ant, self.prox = QToolButton(), QToolButton()
        self.ant.setText('‹')
        self.prox.setText('›')
        self.ant.setToolTip('Anterior (⇧⌘G)')
        self.prox.setToolTip('Seguinte (⌘G)')
        self.opcoes = QToolButton()
        self.opcoes.setText('Aa')
        self.opcoes.setToolTip('Opções de busca')
        self.opcoes.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(self)
        self.a_maiusc = m.addAction('Ignorar Maiúsculas e Minúsculas')
        self.a_maiusc.setCheckable(True)
        self.a_maiusc.setChecked(True)
        self.a_inteira = m.addAction('Palavra Inteira')
        self.a_inteira.setCheckable(True)
        self.a_maiusc.toggled.connect(self.atualizar)
        self.a_inteira.toggled.connect(self.atualizar)
        self.opcoes.setMenu(m)
        self.concluido = QPushButton('Concluído')
        h.addWidget(self.substituir_cb)
        h.addWidget(self.opcoes)
        h.addWidget(self.campo, 1)
        h.addWidget(self.contagem)
        h.addWidget(self.ant)
        h.addWidget(self.prox)
        h.addWidget(self.concluido)
        v.addLayout(h)
        self.linha2 = QWidget()
        h2 = QHBoxLayout(self.linha2)
        h2.setContentsMargins(0, 0, 0, 0)
        self.campo_subst = QLineEdit()
        self.campo_subst.setPlaceholderText('Substituir')
        self.b_subst = QPushButton('Substituir')
        self.b_tudo = QPushButton('Tudo')
        h2.addSpacing(self.substituir_cb.sizeHint().width() + self.opcoes.sizeHint().width() + 6)
        h2.addWidget(self.campo_subst, 1)
        h2.addWidget(self.b_subst)
        h2.addWidget(self.b_tudo)
        v.addWidget(self.linha2)
        self.linha2.hide()
        self.substituir_cb.toggled.connect(self.linha2.setVisible)
        self.campo.textChanged.connect(self.atualizar)
        self.campo.returnPressed.connect(lambda: self.seguinte(True))
        self.campo_subst.returnPressed.connect(self.substituir)
        self.prox.clicked.connect(lambda: self.seguinte(True))
        self.ant.clicked.connect(lambda: self.seguinte(False))
        self.concluido.clicked.connect(self.fechar)
        self.b_subst.clicked.connect(self.substituir)
        self.b_tudo.clicked.connect(self.substituir_tudo)

    def mostrar(self, substituir=False):
        self.show()
        if substituir:
            self.substituir_cb.setChecked(True)
        self.campo.setFocus()
        self.campo.selectAll()
        self.atualizar()

    def fechar(self):
        self.hide()
        d = self.janela.doc()
        if d:
            d.setExtraSelections([])
            d.setFocus()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.fechar()
            return
        super().keyPressEvent(e)

    def bandeiras(self, para_tras=False):
        f = QTextDocument.FindFlags()
        if not self.a_maiusc.isChecked():
            f |= QTextDocument.FindCaseSensitively
        if self.a_inteira.isChecked():
            f |= QTextDocument.FindWholeWords
        if para_tras:
            f |= QTextDocument.FindBackward
        return f

    def ocorrencias(self):
        d = self.janela.doc()
        t = self.campo.text()
        r = []
        if not d or not t:
            return r
        c = QTextCursor(d.document())
        while True:
            c = d.document().find(t, c, self.bandeiras())
            if c.isNull():
                break
            r.append(QTextCursor(c))
            if len(r) > 5000:
                break
        return r

    def atualizar(self):
        d = self.janela.doc()
        if not d or not self.isVisible():
            return
        oc = self.ocorrencias()
        sels = []
        for c in oc:
            s = QTextEdit.ExtraSelection()
            s.cursor = c
            s.format.setBackground(QColor(255, 214, 10, 150))
            sels.append(s)
        d.setExtraSelections(sels)
        t = self.campo.text()
        self.contagem.setText('' if not t else ('Não encontrado' if not oc else
                                                (f'{len(oc)} resultado' + ('s' if len(oc) > 1 else ''))))
        if t and oc:
            cur = d.textCursor()
            if not (cur.hasSelection() and cur.selectedText().lower() == t.lower()):
                self.seguinte(True, de=cur.selectionStart())

    def seguinte(self, frente=True, de=None):
        d = self.janela.doc()
        t = self.campo.text()
        if not d or not t:
            return False
        cur = d.textCursor()
        if de is not None:
            cur.setPosition(de)
        c = d.document().find(t, cur, self.bandeiras(not frente))
        if c.isNull():                      # dá a volta, como no Mac
            ini = QTextCursor(d.document())
            if not frente:
                ini.movePosition(QTextCursor.End)
            c = d.document().find(t, ini, self.bandeiras(not frente))
        if c.isNull():
            QApplication.beep()
            return False
        d.setTextCursor(c)
        d.ensureCursorVisible()
        return True

    def substituir(self):
        d = self.janela.doc()
        c = d.textCursor()
        t = self.campo.text()
        igual = (c.selectedText() == t) if not self.a_maiusc.isChecked() else (c.selectedText().lower() == t.lower())
        if c.hasSelection() and igual:
            c.insertText(self.campo_subst.text())
        self.seguinte(True)
        self.atualizar()

    def substituir_tudo(self):
        d = self.janela.doc()
        oc = self.ocorrencias()
        if not oc:
            QApplication.beep()
            return 0
        c = QTextCursor(d.document())
        c.beginEditBlock()
        for x in reversed(oc):
            x.insertText(self.campo_subst.text())
        c.endEditBlock()
        self.atualizar()
        self.contagem.setText(f'{len(oc)} substituído' + ('s' if len(oc) > 1 else ''))
        return len(oc)


# ---------------------------------------------------------------- painel Fontes

class Fontes(QDialog):
    """O painel Fontes do Mac (⌘T): Família | Tipo | Tamanho, aplicando na hora."""

    def __init__(self, janela):
        super().__init__(janela, Qt.Tool)
        self.janela = janela
        self.setWindowTitle('Fontes')
        self.db = QFontDatabase()
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 10, 10, 10)
        self.amostra = QLabel('A raposa marrom ágil')
        self.amostra.setAlignment(Qt.AlignCenter)
        self.amostra.setMinimumHeight(48)
        self.amostra.setObjectName('amostra')
        v.addWidget(self.amostra)
        h = QHBoxLayout()
        self.familias, self.tipos, self.tamanhos = QListWidget(), QListWidget(), QListWidget()
        self.tamanho = QLineEdit()
        self.tamanho.setFixedWidth(60)
        for t, w in (('Família', self.familias), ('Tipo', self.tipos)):
            c = QVBoxLayout()
            c.addWidget(QLabel(t))
            c.addWidget(w)
            h.addLayout(c, 3 if w is self.familias else 2)
        c = QVBoxLayout()
        c.addWidget(QLabel('Tamanho'))
        c.addWidget(self.tamanho)
        c.addWidget(self.tamanhos)
        h.addLayout(c, 1)
        v.addLayout(h)
        self.familias.addItems(self.db.families())
        self.tamanhos.addItems([str(t) for t in TAMANHOS])
        self.familias.currentTextChanged.connect(self._familia)
        self.tipos.currentTextChanged.connect(lambda *_: self.aplicar())
        self.tamanhos.currentTextChanged.connect(lambda t: (self.tamanho.setText(t), self.aplicar()))
        self.tamanho.editingFinished.connect(self.aplicar)
        self.resize(520, 330)
        self._carregando = False

    def _familia(self, fam):
        self.tipos.blockSignals(True)
        self.tipos.clear()
        self.tipos.addItems(self.db.styles(fam) or ['Regular'])
        self.tipos.setCurrentRow(0)
        self.tipos.blockSignals(False)
        self.aplicar()

    def sincronizar(self, fmt):
        self._carregando = True
        f = fmt.font()
        itens = self.familias.findItems(f.family(), Qt.MatchExactly)
        if itens:
            self.familias.setCurrentItem(itens[0])
        st = self.db.styleString(f)
        it = self.tipos.findItems(st, Qt.MatchExactly)
        if it:
            self.tipos.setCurrentItem(it[0])
        self.tamanho.setText(str(int(f.pointSizeF())) if f.pointSizeF() > 0 else '12')
        self._carregando = False
        self._amostra()

    def fonte(self):
        fam = self.familias.currentItem().text() if self.familias.currentItem() else QApplication.font().family()
        st = self.tipos.currentItem().text() if self.tipos.currentItem() else ''
        try:
            tam = float(self.tamanho.text().replace(',', '.'))
        except ValueError:
            tam = 12
        f = self.db.font(fam, st, int(tam)) if st else QFont(fam)
        f.setPointSizeF(max(1.0, min(tam, 1000.0)))
        return f

    def _amostra(self):
        f = self.fonte()
        g = QFont(f)
        g.setPointSizeF(min(f.pointSizeF(), 28))
        self.amostra.setFont(g)

    def aplicar(self):
        self._amostra()
        if self._carregando:
            return
        d = self.janela.doc()
        if d and d.rico:
            fmt = QTextCharFormat()
            fmt.setFont(self.fonte(), QTextCharFormat.FontPropertiesSpecifiedOnly)
            f = self.fonte()
            fmt.setFontFamily(f.family())
            fmt.setFontPointSize(f.pointSizeF())
            fmt.setFontWeight(f.weight())
            fmt.setFontItalic(f.italic())
            d.mergeCurrentCharFormat(fmt)


# ---------------------------------------------------------------- janela

ESTILOS = [('Corpo', 0, 12, False, False), ('Título', 1, 24, True, False), ('Cabeçalho', 2, 18, True, False),
           ('Subcabeçalho', 3, 14, True, False), ('Legenda', 0, 10, False, True), ('Monoespaçado', 0, 11, False, False)]
LISTAS = [('Nenhuma', None), ('•  Marcadores', QTextListFormat.ListDisc), ('◦  Círculos', QTextListFormat.ListCircle),
          ('▪  Quadrados', QTextListFormat.ListSquare), ('1. 2. 3.', QTextListFormat.ListDecimal),
          ('a. b. c.', QTextListFormat.ListLowerAlpha), ('A. B. C.', QTextListFormat.ListUpperAlpha),
          ('i. ii. iii.', QTextListFormat.ListLowerRoman), ('I. II. III.', QTextListFormat.ListUpperRoman)]
ESPACOS = [('1,0', 100), ('1,15', 115), ('1,5', 150), ('2,0', 200)]


class Janela(QMainWindow):
    def __init__(self, doc=None):
        super().__init__()
        self.setAttribute(Qt.WA_DeleteOnClose)
        JANELAS.append(self)
        self.escuro = None
        self.fontes = None
        central = QWidget()
        self.setCentralWidget(central)
        v = QVBoxLayout(central)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.barra = self._barra_formatacao()
        v.addWidget(self.barra)
        self.regua = Regua(self)
        self.regua.setVisible(cfg('regua', True))
        v.addWidget(self.regua)
        self.busca = BarraBusca(self)
        self.busca.hide()
        v.addWidget(self.busca)
        self.abas = QTabWidget()
        self.abas.setDocumentMode(True)
        self.abas.setTabsClosable(True)
        self.abas.setMovable(True)
        self.abas.setTabBarAutoHide(True)
        self.abas.tabCloseRequested.connect(self.fechar_aba)
        self.abas.currentChanged.connect(self._aba_trocada)
        v.addWidget(self.abas, 1)
        self.rodape = QLabel('')
        self.rodape.setObjectName('rodape')
        self.rodape.setVisible(cfg('contagem', False))
        v.addWidget(self.rodape)
        self._menus()
        self.adicionar(doc or Documento(rico=cfg('novo_rico', True)))
        self.resize(*cfg('tamanho', [720, 760]))
        self._aparencia()
        self.vigia = QFileSystemWatcher(self)
        self._vigiar()
        self.vigia.fileChanged.connect(lambda *_: (self._vigiar(), QTimer.singleShot(150, self._aparencia)))
        self.vigia.directoryChanged.connect(lambda *_: (self._vigiar(), QTimer.singleShot(150, self._aparencia)))
        self.setAcceptDrops(True)

    def _vigiar(self):
        for p in (APARENCIA, os.path.dirname(APARENCIA)):
            if os.path.exists(p) and p not in self.vigia.files() + self.vigia.directories():
                self.vigia.addPath(p)

    # ---------- documentos
    def doc(self):
        return self.abas.currentWidget()

    def docs(self):
        return [self.abas.widget(i) for i in range(self.abas.count())]

    def adicionar(self, d):
        d.estado.connect(self._titulo)
        d.cursorPositionChanged.connect(self._sincronizar)
        d.currentCharFormatChanged.connect(lambda *_: self._sincronizar())
        d.textChanged.connect(self._contar)
        d.selectionChanged.connect(self._contar)
        d.ajustar_pagina(cfg('pagina', False) if d.rico else False)
        if cfg('ortografia', True):
            ortografia(lambda o, d=d: d.verificar(o) if cfg('ortografia', True) else None)
        i = self.abas.addTab(d, d.nome())
        self.abas.setCurrentIndex(i)
        d.setFocus()
        self._aba_trocada()
        return d

    def _aba_trocada(self, *_):
        d = self.doc()
        if not d:
            return
        self.barra.setVisible(d.rico)
        self.regua.setVisible(d.rico and cfg('regua', True))
        self._titulo()
        self._sincronizar()
        self._contar()
        self.busca.atualizar() if self.busca.isVisible() else None

    def _titulo(self):
        d = self.doc()
        if not d:
            return
        t = d.nome() + (' — Editado' if d.modificado() else '')
        self.setWindowTitle(t)
        for i, x in enumerate(self.docs()):
            self.abas.setTabText(i, x.nome())
        if hasattr(self, 'a_converter'):
            self.a_converter.setText('Converter em Texto Simples' if d.rico else 'Converter em Texto Formatado')
            self.a_pagina.setText('Ajustar à Janela' if d.pagina else 'Ajustar à Página')
            self.a_pagina.setEnabled(d.rico)
            self.a_regua.setEnabled(d.rico)
            self.a_regua.setText('Ocultar Régua' if self.regua.isVisibleTo(self) else 'Mostrar Régua')

    def _contar(self):
        if not self.rodape.isVisible():
            return
        d = self.doc()
        c = d.textCursor()
        if c.hasSelection():
            t = c.selectedText().replace('\u2029', '\n')
            pref = 'Seleção: '
        else:
            t, pref = d.toPlainText(), ''
        palavras = len(O.PALAVRA.findall(t)) + len([x for x in t.split() if x.isdigit()])
        n = len(t)
        self.rodape.setText(f'{pref}{palavras} palavra' + ('s' if palavras != 1 else '') +
                            f'  ·  {n} caractere' + ('s' if n != 1 else ''))

    # ---------- abrir e salvar
    def abrir_arquivo(self, caminho):
        """Abre o arquivo nesta janela (no lugar do documento vazio) ou numa aba nova; devolve o Documento."""
        caminho = os.path.abspath(caminho)
        for j in JANELAS:
            for i, x in enumerate(j.docs()):
                if x.caminho == caminho:
                    j.abas.setCurrentIndex(i)
                    j.raise_()
                    j.activateWindow()
                    return x
        fmt = F.formato(caminho)
        d = Documento(rico=F.e_rico(fmt))
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            info = F.abrir(caminho, d.document())
        except F.SemLibreOffice as e:
            QApplication.restoreOverrideCursor()
            self.aviso(f'Não foi possível abrir “{os.path.basename(caminho)}”.', str(e))
            return None
        except (OSError, F.ErroFormato) as e:
            QApplication.restoreOverrideCursor()
            self.aviso(f'Não foi possível abrir “{os.path.basename(caminho)}”.', str(e))
            return None
        QApplication.restoreOverrideCursor()
        d.caminho, d.formato, d.codificacao, d.fim, d.temp = caminho, info['formato'], info['codificacao'], \
            info['fim'], info['temp']
        d.document().setModified(False)
        d.moveCursor(QTextCursor.Start)
        if not os.access(caminho, os.W_OK):
            d.somente_leitura = True
        atual = self.doc()
        if atual and atual.vazio() and self.abas.count() == 1:
            self.abas.removeTab(0)
            atual.fechar()
            atual.deleteLater()
        self.adicionar(d)
        lembrar_recente(caminho)
        return d

    def aviso(self, titulo, texto):
        if os.environ.get('MACBOOK_EDITOR_SEM_PERGUNTA'):
            self.ultimo_aviso = (titulo, texto)
            return
        m = QMessageBox(QMessageBox.Warning, nome_app(), titulo, QMessageBox.Ok, self)
        m.setInformativeText(texto)
        m.exec_()

    def escolher_abrir(self):
        pasta = cfg('pasta', os.path.expanduser('~/Documentos') if os.path.isdir(os.path.expanduser('~/Documentos'))
                    else os.path.expanduser('~'))
        cs, _ = QFileDialog.getOpenFileNames(
            self, 'Abrir', pasta,
            'Documentos (*.txt *.rtf *.odt *.docx *.doc *.html *.htm *.md *.text *.log *.csv);;Todos os arquivos (*)')
        for c in cs:
            definir_cfg('pasta', os.path.dirname(c))
            j = self if self.doc() and self.doc().vazio() else nova_janela(vazia=True)
            if j.abrir_arquivo(c) is None and j is not self and not j.docs():
                j.close()
        return bool(cs)

    def salvar(self, d=None):
        d = d or self.doc()
        if not d.caminho:
            return self.salvar_como(d)
        return self._gravar(d, d.caminho, d.formato)

    def _gravar(self, d, caminho, fmt):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            d.codificacao = F.salvar(d.document(), caminho, fmt, d.codificacao, d.fim)
        except F.SemLibreOffice as e:
            QApplication.restoreOverrideCursor()
            self.aviso(f'Não foi possível salvar “{os.path.basename(caminho)}”.', str(e))
            return False
        except (OSError, F.ErroFormato) as e:
            QApplication.restoreOverrideCursor()
            self.aviso(f'Não foi possível salvar “{os.path.basename(caminho)}”.', str(e))
            return False
        QApplication.restoreOverrideCursor()
        d.caminho, d.formato, d.sugestao = caminho, fmt, None
        d.document().setModified(False)
        lembrar_recente(caminho)
        self._titulo()
        return True

    def salvar_como(self, d=None, caminho=None, fmt=None):
        d = d or self.doc()
        if caminho is None:
            opcoes = F.SALVAR_RICO if d.rico else F.SALVAR_SIMPLES
            filtros = [f'{n} (*.{e})' for _, n, e in opcoes]
            atual = next((i for i, (f, _, _) in enumerate(opcoes) if f == d.formato), 0)
            if d.rico and not F.soffice() and opcoes[atual][0] in F.PRECISA_LO_SALVAR:
                atual = 2                        # sem LibreOffice: ODT
            base = os.path.splitext(d.nome())[0]
            pasta = getattr(d, 'pasta_sugerida', None) or (os.path.dirname(d.caminho) if d.caminho else
                                                           cfg('pasta', os.path.expanduser('~')))
            sugestao = os.path.join(pasta, base + '.' + opcoes[atual][2])
            caminho, filtro = QFileDialog.getSaveFileName(self, 'Salvar', sugestao, ';;'.join(filtros), filtros[atual])
            if not caminho:
                return False
            fmt = opcoes[filtros.index(filtro)][0] if filtro in filtros else opcoes[atual][0]
            ext = os.path.splitext(caminho)[1][1:].lower()
            if d.rico and F.formato(caminho) != 'txt' and ext:
                fmt = F.formato(caminho)         # a extensão digitada manda
            elif not ext:
                caminho += '.' + dict((f, e) for f, _, e in opcoes)[fmt]
            definir_cfg('pasta', os.path.dirname(caminho))
        fmt = fmt or (F.formato(caminho) if d.rico else 'txt')
        if not d.rico:
            fmt = 'txt'
        return self._gravar(d, caminho, fmt)

    def duplicar(self):
        d = self.doc()
        n = Documento(rico=d.rico)
        n.document().setDefaultFont(d.document().defaultFont())
        if d.rico:
            n.setHtml(d.toHtml())
        else:
            n.setPlainText(d.toPlainText())
        n.sugestao = os.path.splitext(d.nome())[0] + ' cópia'
        n.formato = d.formato
        nova_janela(n)

    def reverter(self):
        d = self.doc()
        if not d.caminho or not d.modificado():
            return
        c = d.caminho
        self.abas.removeTab(self.abas.indexOf(d))
        d.fechar()
        d.deleteLater()
        self.abrir_arquivo(c)

    def exportar_pdf(self, caminho=None):
        d = self.doc()
        if caminho is None:
            base = os.path.splitext(d.nome())[0]
            pasta = os.path.dirname(d.caminho) if d.caminho else cfg('pasta', os.path.expanduser('~'))
            caminho, _ = QFileDialog.getSaveFileName(self, 'Exportar como PDF', os.path.join(pasta, base + '.pdf'),
                                                     'PDF (*.pdf)')
            if not caminho:
                return False
        if not caminho.lower().endswith('.pdf'):
            caminho += '.pdf'
        pr = QPrinter(QPrinter.HighResolution)
        pr.setOutputFormat(QPrinter.PdfFormat)
        pr.setOutputFileName(caminho)
        pr.setDocName(d.nome())
        self._imprimir_em(d, pr)
        return os.path.isfile(caminho)

    @staticmethod
    def _imprimir_em(d, pr):
        """Imprime sempre com cores de papel (texto escuro em fundo branco), mesmo no modo escuro."""
        copia = d.document().clone()
        if not d.rico:
            copia.setDefaultFont(d.document().defaultFont())
        copia.print_(pr)

    def imprimir(self):
        d = self.doc()
        pr = QPrinter(QPrinter.HighResolution)
        pr.setDocName(d.nome())
        dlg = QPrintDialog(pr, self)
        dlg.setWindowTitle('Imprimir')
        if dlg.exec_() == QDialog.Accepted:
            self._imprimir_em(d, pr)

    def perguntar_salvar(self, d):
        """True se pode fechar."""
        if not d.modificado() or os.environ.get('MACBOOK_EDITOR_SEM_PERGUNTA'):
            return True
        self.abas.setCurrentWidget(d)
        m = QMessageBox(QMessageBox.Warning, nome_app(),
                        f'Deseja salvar as alterações feitas no documento “{d.nome()}”?', parent=self)
        m.setInformativeText('Suas alterações serão perdidas se você não salvá-las.')
        b_salvar = m.addButton('Salvar', QMessageBox.AcceptRole)
        m.addButton('Cancelar', QMessageBox.RejectRole)
        b_nao = m.addButton('Não Salvar', QMessageBox.DestructiveRole)
        m.setDefaultButton(b_salvar)
        m.exec_()
        if m.clickedButton() is b_nao:
            return True
        if m.clickedButton() is b_salvar:
            return self.salvar(d)
        return False

    def fechar_aba(self, i=None):
        d = self.abas.widget(self.abas.currentIndex() if i is None else i)
        if d is None:
            return False
        if not self.perguntar_salvar(d):
            return False
        self.abas.removeTab(self.abas.indexOf(d))
        d.fechar()
        d.deleteLater()
        if self.abas.count() == 0:
            self._fechando = True
            self.close()
        return True

    def closeEvent(self, e):
        if not getattr(self, '_fechando', False):
            for d in list(self.docs()):
                if not self.perguntar_salvar(d):
                    e.ignore()
                    return
        for d in self.docs():
            d.fechar()
        if not self.isMaximized():
            definir_cfg('tamanho', [self.width(), self.height()])
        if self in JANELAS:
            JANELAS.remove(self)
        if self.fontes:
            self.fontes.close()
        super().closeEvent(e)

    # ---------- abas e janelas
    def mesclar_janelas(self):
        for j in [x for x in JANELAS if x is not self]:
            for d in list(j.docs()):
                j.abas.removeTab(j.abas.indexOf(d))
                d.estado.disconnect()
                for s in (d.cursorPositionChanged, d.textChanged, d.selectionChanged, d.currentCharFormatChanged):
                    try:
                        s.disconnect()
                    except TypeError:
                        pass
                self.adicionar(d)
            j._fechando = True
            j.close()

    def mover_para_janela(self):
        if self.abas.count() < 2:
            return None
        d = self.doc()
        self.abas.removeTab(self.abas.indexOf(d))
        for s in (d.estado, d.cursorPositionChanged, d.textChanged, d.selectionChanged, d.currentCharFormatChanged):
            try:
                s.disconnect()
            except TypeError:
                pass
        return nova_janela(d)

    # ---------- barra de formatação
    def _barra_formatacao(self):
        w = QFrame()
        w.setObjectName('formatacao')
        h = QHBoxLayout(w)
        h.setContentsMargins(8, 5, 8, 5)
        h.setSpacing(5)
        self.b_estilos = QToolButton()
        self.b_estilos.setToolTip('Estilos de parágrafo')
        self.b_estilos.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(self)
        for nome, nivel, tam, negrito, italico in ESTILOS:
            a = m.addAction(nome)
            f = a.font()
            f.setPointSize(max(9, min(tam, 18)))
            f.setBold(negrito)
            f.setItalic(italico)
            if nome == 'Monoespaçado':
                f = QFontDatabase.systemFont(QFontDatabase.FixedFont)
            a.setFont(f)
            a.triggered.connect(lambda _=False, n=nome: self.aplicar_estilo(n))
        self.b_estilos.setMenu(m)
        self.fonte = QFontComboBox()
        self.fonte.setToolTip('Família da fonte')
        self.fonte.setMaximumWidth(170)
        self.fonte.currentFontChanged.connect(self._fonte_escolhida)
        self.tipo = QComboBox()
        self.tipo.setToolTip('Tipo de letra')
        self.tipo.setMinimumWidth(90)
        self.tipo.activated.connect(self._tipo_escolhido)
        self.tamanho = QComboBox()
        self.tamanho.setEditable(True)
        self.tamanho.addItems([str(t) for t in TAMANHOS])
        self.tamanho.setFixedWidth(62)
        self.tamanho.setToolTip('Tamanho da fonte')
        self.tamanho.activated.connect(lambda *_: self._tamanho_escolhido())
        self.tamanho.lineEdit().returnPressed.connect(self._tamanho_escolhido)
        self.cor = BotaoCor('Cor do texto', '#000000')
        self.cor.escolhida.connect(self._cor_texto)
        self.cor_fundo = BotaoCor('Cor de fundo do texto', '#ffffff', fundo=True)
        self.cor_fundo.cor = QColor(Qt.transparent)
        self.cor_fundo.escolhida.connect(self._cor_fundo)
        self.b_negrito, self.b_italico, self.b_sublinhado = (self._botao_estilo(t, d) for t, d in
                                                             (('B', 'Negrito (⌘B)'), ('I', 'Itálico (⌘I)'),
                                                              ('U', 'Sublinhado (⌘U)')))
        self.b_negrito.clicked.connect(lambda v: self.negrito(v))
        self.b_italico.clicked.connect(lambda v: self.italico(v))
        self.b_sublinhado.clicked.connect(lambda v: self.sublinhado(v))
        self.b_alinhar = {}
        alin = QHBoxLayout()
        alin.setSpacing(0)
        for k, dica in (('esquerda', 'Alinhar à Esquerda (⌘{)'), ('centro', 'Centralizar (⌘|)'),
                        ('justificar', 'Justificar'), ('direita', 'Alinhar à Direita (⌘})')):
            b = QToolButton()
            b.setCheckable(True)
            b.setToolTip(dica)
            b.setObjectName('alinhar')
            b.clicked.connect(lambda _=False, k=k: self.alinhar(k))
            self.b_alinhar[k] = b
            alin.addWidget(b)
        self.b_espaco = QToolButton()
        self.b_espaco.setToolTip('Espaçamento entre linhas')
        self.b_espaco.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(self)
        for rot, v in ESPACOS:
            m.addAction(rot, lambda v=v: self.espacamento(v))
        self.b_espaco.setMenu(m)
        self.b_lista = QToolButton()
        self.b_lista.setToolTip('Listas com marcadores e numeradas')
        self.b_lista.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(self)
        for rot, est in LISTAS:
            m.addAction(rot, lambda est=est: self.lista(est))
        self.b_lista.setMenu(m)
        for x in (self.b_estilos, self.fonte, self.tipo, self.tamanho, self.cor, self.cor_fundo):
            h.addWidget(x)
        h.addSpacing(6)
        for x in (self.b_negrito, self.b_italico, self.b_sublinhado):
            h.addWidget(x)
        h.addSpacing(6)
        h.addLayout(alin)
        h.addSpacing(6)
        h.addWidget(self.b_espaco)
        h.addWidget(self.b_lista)
        h.addStretch(1)
        return w

    def _botao_estilo(self, letra, dica):
        b = QToolButton()
        b.setText(letra)
        b.setCheckable(True)
        b.setToolTip(dica)
        b.setFixedSize(26, 24)
        f = b.font()
        f.setPointSize(11)
        f.setBold(letra == 'B')
        f.setItalic(letra == 'I')
        f.setUnderline(letra == 'U')
        if letra != 'B':
            f.setFamily('Serif') if letra == 'I' else None
        b.setFont(f)
        b.setObjectName('estilo')
        return b

    def _icones(self):
        cor = '#e6e6ea' if self.escuro else '#3a3a3c'
        for k, b in self.b_alinhar.items():
            b.setIcon(icone(k, cor))
        self.b_espaco.setIcon(icone('espacamento', cor))
        self.b_lista.setIcon(icone('lista', cor))
        self.b_estilos.setIcon(icone('estilos', cor))

    # ---------- aplicar formatação
    def _fmt(self, f):
        d = self.doc()
        if d and d.rico:
            d.mergeCurrentCharFormat(f)
            d.setFocus()

    def _fonte_escolhida(self, fonte):
        if getattr(self, '_sincronizando', False):
            return
        f = QTextCharFormat()
        f.setFontFamily(fonte.family())
        self._fmt(f)
        self._tipos(fonte.family(), QFont.Normal, False)

    def _tipos(self, familia, peso=None, italico=False):
        """Os tipos da família no menu; escolhe o que combina com o peso e o itálico atuais."""
        db = QFontDatabase()
        estilos = db.styles(familia) or ['Regular']
        self.tipo.blockSignals(True)
        self.tipo.clear()
        self.tipo.addItems(estilos)
        if peso is not None:
            melhor = min(range(len(estilos)), key=lambda i: (db.italic(familia, estilos[i]) != italico,
                                                             abs(db.weight(familia, estilos[i]) - peso)))
            self.tipo.setCurrentIndex(melhor)
        self.tipo.blockSignals(False)

    def _tipo_escolhido(self, *_):
        db = QFontDatabase()
        fam = self.fonte.currentFont().family()
        st = self.tipo.currentText()
        f = QTextCharFormat()
        f.setFontWeight(db.weight(fam, st))
        f.setFontItalic(db.italic(fam, st))
        self._fmt(f)

    def _tamanho_escolhido(self):
        try:
            t = float(self.tamanho.currentText().replace(',', '.'))
        except ValueError:
            return
        if 1 <= t <= 1000:
            f = QTextCharFormat()
            f.setFontPointSize(t)
            self._fmt(f)

    def _cor_texto(self, c):
        f = QTextCharFormat()
        f.setForeground(c)
        self._fmt(f)

    def _cor_fundo(self, c):
        f = QTextCharFormat()
        f.setBackground(QBrush(Qt.NoBrush) if c.alpha() == 0 else QBrush(c))
        self._fmt(f)

    def negrito(self, v=None):
        d = self.doc()
        if v is None:
            v = d.fontWeight() < QFont.Bold
        f = QTextCharFormat()
        f.setFontWeight(QFont.Bold if v else QFont.Normal)
        self._fmt(f)

    def italico(self, v=None):
        if v is None:
            v = not self.doc().fontItalic()
        f = QTextCharFormat()
        f.setFontItalic(v)
        self._fmt(f)

    def sublinhado(self, v=None):
        if v is None:
            v = not self.doc().fontUnderline()
        f = QTextCharFormat()
        f.setFontUnderline(v)
        self._fmt(f)

    def tachado(self):
        f = QTextCharFormat()
        f.setFontStrikeOut(not self.doc().currentCharFormat().fontStrikeOut())
        self._fmt(f)

    def tamanho_relativo(self, passo):
        d = self.doc()
        if not d or not d.rico:
            return
        atual = d.fontPointSize() or 12
        lista = TAMANHOS
        if passo > 0:
            novo = next((t for t in lista if t > atual), atual + 12)
        else:
            novo = next((t for t in reversed(lista) if t < atual), max(1, atual - 1))
        f = QTextCharFormat()
        f.setFontPointSize(novo)
        self._fmt(f)

    def alinhar(self, k):
        d = self.doc()
        if not d or not d.rico:
            return
        d.setAlignment({'esquerda': Qt.AlignLeft | Qt.AlignAbsolute, 'centro': Qt.AlignHCenter,
                        'direita': Qt.AlignRight | Qt.AlignAbsolute, 'justificar': Qt.AlignJustify}[k])
        self._sincronizar()

    def espacamento(self, v):
        d = self.doc()
        c = d.textCursor()
        b = QTextBlockFormat()
        b.setLineHeight(v, QTextBlockFormat.ProportionalHeight)
        c.mergeBlockFormat(b)

    def lista(self, estilo):
        d = self.doc()
        c = d.textCursor()
        c.beginEditBlock()
        if estilo is None:
            lst = c.currentList()
            if lst:
                ini, fim = c.selectionStart(), c.selectionEnd()
                b = d.document().findBlock(ini)
                while b.isValid() and b.position() <= fim:
                    if b.textList():
                        b.textList().remove(b)
                        bc = QTextCursor(b)
                        bf = bc.blockFormat()
                        bf.setIndent(0)
                        bc.setBlockFormat(bf)
                    b = b.next()
        else:
            lf = QTextListFormat()
            lf.setStyle(estilo)
            lf.setIndent((c.blockFormat().indent() or 0) + 1)
            if c.currentList():
                c.currentList().setFormat(lf)
            else:
                c.createList(lf)
        c.endEditBlock()

    def aplicar_estilo(self, nome):
        d = self.doc()
        if not d or not d.rico:
            return
        _, nivel, tam, negrito, italico = next(e for e in ESTILOS if e[0] == nome)
        c = d.textCursor()
        c.beginEditBlock()
        bf = QTextBlockFormat()
        bf.setHeadingLevel(nivel)
        c.mergeBlockFormat(bf)
        ini, fim = c.selectionStart(), c.selectionEnd()
        bl = d.document().findBlock(ini)
        while bl.isValid() and bl.position() <= fim:
            cc = QTextCursor(bl)
            cc.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
            f = QTextCharFormat()
            if nome == 'Monoespaçado':
                f.setFontFamily(QFontDatabase.systemFont(QFontDatabase.FixedFont).family())
            else:
                f.setFontFamily(d.fonte_padrao().family())
            f.setFontPointSize(tam)
            f.setFontWeight(QFont.Bold if negrito else QFont.Normal)
            f.setFontItalic(italico)
            cc.mergeCharFormat(f)
            bl = bl.next()
        c.endEditBlock()
        f = QTextCharFormat()
        f.setFontPointSize(tam)
        f.setFontWeight(QFont.Bold if negrito else QFont.Normal)
        f.setFontItalic(italico)
        d.mergeCurrentCharFormat(f)
        self._sincronizar()

    def _sincronizar(self):
        """A barra mostra a formatação de onde está o cursor."""
        d = self.doc()
        if not d or not d.rico:
            return
        self._sincronizando = True
        fmt = d.currentCharFormat()
        f = fmt.font()
        fam = fmt.fontFamily() or d.document().defaultFont().family()
        self.fonte.blockSignals(True)
        self.fonte.setCurrentFont(QFont(fam))
        self.fonte.blockSignals(False)
        self._tipos(fam, fmt.fontWeight() or QFont.Normal, fmt.fontItalic())
        tam = fmt.fontPointSize() or d.document().defaultFont().pointSizeF()
        self.tamanho.setEditText(('%g' % tam).replace('.', ','))
        self.b_negrito.setChecked(fmt.fontWeight() >= QFont.Bold)
        self.b_italico.setChecked(fmt.fontItalic())
        self.b_sublinhado.setChecked(fmt.fontUnderline())
        fg = fmt.foreground()
        self.cor.definir(fg.color() if fg.style() != Qt.NoBrush else (QColor('#f2f2f4') if self.escuro else QColor('#000')))
        bg = fmt.background()
        self.cor_fundo.definir(bg.color() if bg.style() != Qt.NoBrush else QColor(Qt.transparent))
        a = d.alignment()
        k = ('centro' if a & Qt.AlignHCenter else 'direita' if a & Qt.AlignRight else
             'justificar' if a & Qt.AlignJustify else 'esquerda')
        for n, b in self.b_alinhar.items():
            b.setChecked(n == k)
        self.regua.update()
        if self.fontes and self.fontes.isVisible():
            self.fontes.sincronizar(fmt)
        self._sincronizando = False

    def mostrar_fontes(self):
        d = self.doc()
        if not d.rico:
            return
        if self.fontes is None:
            self.fontes = Fontes(self)
        self.fontes.sincronizar(d.currentCharFormat())
        self.fontes.show()
        self.fontes.raise_()

    def converter(self):
        d = self.doc()
        if d.rico:
            if not os.environ.get('MACBOOK_EDITOR_SEM_PERGUNTA'):
                m = QMessageBox(QMessageBox.Warning, nome_app(), 'Converter este documento em texto simples?', parent=self)
                m.setInformativeText('Converter em texto simples remove toda a formatação (fontes, cores, estilos, '
                                     'imagens) do documento. Você pode desfazer depois.')
                ok = m.addButton('OK', QMessageBox.AcceptRole)
                m.addButton('Cancelar', QMessageBox.RejectRole)
                m.exec_()
                if m.clickedButton() is not ok:
                    return False
            d.para_simples()
            d.ajustar_pagina(False)
        else:
            d.para_formatado()
            d.ajustar_pagina(cfg('pagina', False))
        self._aba_trocada()
        return True

    def alternar_pagina(self):
        d = self.doc()
        if not d.rico:
            return
        d.ajustar_pagina(not d.pagina)
        definir_cfg('pagina', d.pagina)
        self._titulo()

    def alternar_regua(self):
        v = not self.regua.isVisibleTo(self)
        definir_cfg('regua', v)
        self.regua.setVisible(v and self.doc().rico)
        self._titulo()

    def alternar_contagem(self):
        v = not self.rodape.isVisibleTo(self)
        definir_cfg('contagem', v)
        self.rodape.setVisible(v)
        self.a_contagem.setText('Ocultar Contagem de Palavras' if v else 'Mostrar Contagem de Palavras')
        self._contar()

    def alternar_ortografia(self):
        v = not cfg('ortografia', True)
        definir_cfg('ortografia', v)
        for j in JANELAS:
            for d in j.docs():
                if v:
                    ortografia(lambda o, d=d: d.verificar(o))
                else:
                    d.verificar(None)
        self.a_ortografia.setChecked(v)

    def verificar_agora(self):
        """Vai para a próxima palavra errada a partir do cursor e a seleciona."""
        d = self.doc()
        o = ORTOGRAFIA['obj']
        if not o:
            QApplication.beep()
            return False
        c = d.textCursor()
        bl = d.document().findBlock(c.selectionEnd())
        inicio = c.selectionEnd() - bl.position()
        voltas = 0
        while voltas < 2:
            while bl.isValid():
                for ini, tam, _ in o.erros(bl.text()):
                    if ini >= inicio:
                        n = QTextCursor(d.document())
                        n.setPosition(bl.position() + ini)
                        n.setPosition(bl.position() + ini + tam, QTextCursor.KeepAnchor)
                        d.setTextCursor(n)
                        d.ensureCursorVisible()
                        return True
                bl, inicio = bl.next(), 0
            bl, voltas = d.document().firstBlock(), voltas + 1
        QApplication.beep()
        return False

    def transformar(self, fn):
        d = self.doc()
        c = d.textCursor()
        if not c.hasSelection():
            c.select(QTextCursor.WordUnderCursor)
        t = c.selectedText()
        if not t:
            return
        ini = c.selectionStart()
        c.insertText(fn(t))
        c.setPosition(ini)
        c.setPosition(ini + len(t), QTextCursor.KeepAnchor)
        d.setTextCursor(c)

    def usar_selecao(self):
        t = self.doc().textCursor().selectedText()
        if t:
            self.busca.campo.setText(t)

    # ---------- menus
    def _menus(self):
        def acao(menu, nome, atalhos, f, marcavel=False):
            a = QAction(nome, self)
            if atalhos:
                a.setShortcuts([QKeySequence(x) for x in (atalhos if isinstance(atalhos, (list, tuple)) else [atalhos])])
                a.setShortcutContext(Qt.WindowShortcut)
            if marcavel:
                a.setCheckable(True)
            a.triggered.connect(lambda *_: f())
            menu.addAction(a)
            self.addAction(a)
            return a
        D = self.doc
        b = self.menuBar()
        m = b.addMenu('Arquivo')
        acao(m, 'Novo', 'Ctrl+N', lambda: nova_janela())
        acao(m, 'Nova Aba', 'Ctrl+Alt+N', lambda: self.adicionar(Documento(rico=cfg('novo_rico', True))))
        acao(m, 'Abrir…', 'Ctrl+O', self.escolher_abrir)
        self.m_recentes = m.addMenu('Abrir Recente')
        self.m_recentes.aboutToShow.connect(self._encher_recentes)
        m.addSeparator()
        acao(m, 'Fechar', 'Ctrl+W', self.fechar_aba)
        acao(m, 'Salvar…', 'Ctrl+S', self.salvar)
        acao(m, 'Duplicar', 'Ctrl+Shift+S', self.duplicar)
        acao(m, 'Salvar Como…', 'Ctrl+Alt+Shift+S', self.salvar_como)
        acao(m, 'Reverter para o Salvo', None, self.reverter)
        m.addSeparator()
        acao(m, marca.texto('Mostrar {no:finder}') if marca else 'Mostrar no Finder', 'Ctrl+Shift+R', self.mostrar_no_finder)
        m.addSeparator()
        acao(m, 'Exportar como PDF…', None, self.exportar_pdf)
        acao(m, 'Imprimir…', 'Ctrl+P', self.imprimir)
        m.addSeparator()
        acao(m, f'Sair do {nome_app()}', 'Ctrl+Q', sair)

        m = b.addMenu('Editar')
        acao(m, 'Desfazer', 'Ctrl+Z', lambda: D().undo())
        acao(m, 'Refazer', 'Ctrl+Shift+Z', lambda: D().redo())
        m.addSeparator()
        acao(m, 'Recortar', ['Ctrl+X', 'Shift+Delete'], lambda: D().cut())
        acao(m, 'Copiar', ['Ctrl+C', 'Ctrl+Insert'], lambda: D().copy())
        acao(m, 'Colar', ['Ctrl+V', 'Shift+Insert'], lambda: D().paste())
        acao(m, 'Colar e Adequar Estilo', 'Ctrl+Alt+Shift+V',
             lambda: D().textCursor().insertText(QApplication.clipboard().text()))
        acao(m, 'Apagar', None, lambda: D().textCursor().removeSelectedText())
        acao(m, 'Selecionar Tudo', 'Ctrl+A', lambda: D().selectAll())
        m.addSeparator()
        e = m.addMenu('Encontrar')
        acao(e, 'Encontrar…', 'Ctrl+F', lambda: self.busca.mostrar(False))
        acao(e, 'Encontrar e Substituir…', 'Ctrl+Alt+F', lambda: self.busca.mostrar(True))
        acao(e, 'Encontrar Seguinte', 'Ctrl+G', lambda: self.busca.seguinte(True))
        acao(e, 'Encontrar Anterior', 'Ctrl+Shift+G', lambda: self.busca.seguinte(False))
        acao(e, 'Usar Seleção para Encontrar', 'Ctrl+E', self.usar_selecao)
        acao(e, 'Ir para Seleção', 'Ctrl+J', lambda: D().ensureCursorVisible())
        o = m.addMenu('Ortografia e Gramática')
        self.a_verificar = acao(o, 'Verificar Documento Agora', 'Ctrl+;', self.verificar_agora)
        self.a_ortografia = acao(o, 'Verificar Ortografia ao Digitar', None, self.alternar_ortografia, marcavel=True)
        self.a_ortografia.setChecked(cfg('ortografia', True))
        if not O.dicionario() or not O._lib():
            for a in (self.a_verificar, self.a_ortografia):
                a.setEnabled(False)
            o.setToolTipsVisible(True)
            self.a_ortografia.setToolTip('Instale o pacote hunspell-pt-br para verificar a ortografia.')
        t = m.addMenu('Transformações')
        acao(t, 'Maiúsculas', None, lambda: self.transformar(str.upper))
        acao(t, 'Minúsculas', None, lambda: self.transformar(str.lower))
        acao(t, 'Iniciais Maiúsculas', None,
             lambda: self.transformar(macmenu.iniciais if macmenu else str.title))
        f = m.addMenu('Fala')
        acao(f, 'Começar a Falar', None, self.falar)
        acao(f, 'Parar de Falar', None, lambda: macmenu.parar_fala() if macmenu else None)

        m = b.addMenu('Formatar')
        fo = m.addMenu('Fonte')
        acao(fo, 'Mostrar Fontes', 'Ctrl+T', self.mostrar_fontes)
        acao(fo, 'Negrito', 'Ctrl+B', lambda: self.negrito())
        acao(fo, 'Itálico', 'Ctrl+I', lambda: self.italico())
        acao(fo, 'Sublinhado', 'Ctrl+U', lambda: self.sublinhado())
        acao(fo, 'Tachado', None, self.tachado)
        fo.addSeparator()
        acao(fo, 'Maior', ['Ctrl++', 'Ctrl+='], lambda: self.tamanho_relativo(1))
        acao(fo, 'Menor', 'Ctrl+-', lambda: self.tamanho_relativo(-1))
        fo.addSeparator()
        acao(fo, 'Mostrar Cores', 'Ctrl+Shift+C', self.cor._dialogo)
        tx = m.addMenu('Texto')
        acao(tx, 'Alinhar à Esquerda', 'Ctrl+{', lambda: self.alinhar('esquerda'))
        acao(tx, 'Centralizar', 'Ctrl+|', lambda: self.alinhar('centro'))
        acao(tx, 'Justificar', None, lambda: self.alinhar('justificar'))
        acao(tx, 'Alinhar à Direita', 'Ctrl+}', lambda: self.alinhar('direita'))
        tx.addSeparator()
        esp = tx.addMenu('Espaçamento')
        for rot, v in ESPACOS:
            acao(esp, rot, None, lambda v=v: self.espacamento(v))
        li = m.addMenu('Listas')
        for rot, est in LISTAS:
            acao(li, rot, None, lambda est=est: self.lista(est))
        es = m.addMenu('Estilos')
        for nome, *_ in ESTILOS:
            acao(es, nome, None, lambda n=nome: self.aplicar_estilo(n))
        m.addSeparator()
        self.a_converter = acao(m, 'Converter em Texto Simples', 'Ctrl+Shift+T', self.converter)
        self.a_pagina = acao(m, 'Ajustar à Página', 'Ctrl+Shift+W', self.alternar_pagina)

        m = b.addMenu('Visualizar')
        self.a_regua = acao(m, 'Mostrar Régua', 'Ctrl+R', self.alternar_regua)
        self.a_contagem = acao(m, 'Ocultar Contagem de Palavras' if cfg('contagem') else 'Mostrar Contagem de Palavras',
                               None, self.alternar_contagem)

        m = b.addMenu('Janela')
        acao(m, 'Minimizar', 'Ctrl+M', self.showMinimized)
        acao(m, 'Zoom', None, lambda: self.showNormal() if self.isMaximized() else self.showMaximized())
        m.addSeparator()
        acao(m, 'Mostrar Aba Anterior', 'Ctrl+Shift+Tab',
             lambda: self.abas.setCurrentIndex((self.abas.currentIndex() - 1) % max(1, self.abas.count())))
        acao(m, 'Mostrar Aba Seguinte', 'Ctrl+Tab',
             lambda: self.abas.setCurrentIndex((self.abas.currentIndex() + 1) % max(1, self.abas.count())))
        acao(m, 'Mover Aba para Nova Janela', None, self.mover_para_janela)
        acao(m, 'Mesclar Todas as Janelas', None, self.mesclar_janelas)
        m.addSeparator()
        self.m_janela = m
        self.m_janela.aboutToShow.connect(self._encher_janelas)

    def _encher_recentes(self):
        m = self.m_recentes
        m.clear()
        r = recentes()
        for c in r:
            m.addAction(os.path.basename(c), lambda c=c: self._abrir_recente(c))
        if r:
            m.addSeparator()
        m.addAction('Limpar Menu', lambda: definir_cfg('recentes', [])).setEnabled(bool(r))

    def _abrir_recente(self, c):
        j = self if self.doc() and self.doc().vazio() else nova_janela(vazia=True)
        j.abrir_arquivo(c)

    def _encher_janelas(self):
        m = self.m_janela
        for a in list(m.actions()):
            if a.property('janela'):
                m.removeAction(a)
        for j in JANELAS:
            a = QAction(j.windowTitle(), m)
            a.setProperty('janela', True)
            a.setCheckable(True)
            a.setChecked(j is self)
            a.triggered.connect(lambda _=False, j=j: (j.showNormal() if j.isMinimized() else None, j.raise_(),
                                                     j.activateWindow()))
            m.addAction(a)

    def mostrar_no_finder(self):
        d = self.doc()
        if not d.caminho:
            return
        from PyQt5.QtDBus import QDBusInterface
        i = QDBusInterface('org.freedesktop.FileManager1', '/org/freedesktop/FileManager1',
                           'org.freedesktop.FileManager1')
        if i.isValid():
            i.call('ShowItems', [QUrl.fromLocalFile(d.caminho).toString()], '')

    def falar(self):
        c = self.doc().textCursor()
        t = c.selectedText() or self.doc().toPlainText()
        if macmenu and t.strip():
            macmenu.falar(t.replace('\u2029', '\n'))

    # ---------- aparência
    def _aparencia(self):
        escuro = tema_escuro()
        if escuro == self.escuro:
            return
        self.escuro = escuro
        QApplication.instance().setPalette(paleta(escuro))
        barra = '#323234' if escuro else '#f6f6f8'
        borda = '#1a1a1a' if escuro else '#d1d1d6'
        texto = '#f2f2f4' if escuro else '#1c1c1e'
        botao = '#4a4a4e' if escuro else '#ffffff'
        marcado = '#636368' if escuro else '#d6d6db'
        fora = '#3a3a3c' if escuro else '#d9d9de'
        self.setStyleSheet(f"""
            QFrame#formatacao, QFrame#busca {{ background: {barra}; border-bottom: 1px solid {borda}; }}
            QFrame#formatacao QComboBox, QFrame#busca QLineEdit {{ background: {botao}; color: {texto};
                border: 1px solid {borda}; border-radius: 5px; padding: 1px 6px; min-height: 20px; }}
            QFrame#formatacao QToolButton, QFrame#busca QToolButton {{ background: {botao}; color: {texto};
                border: 1px solid {borda}; border-radius: 5px; min-height: 20px; min-width: 22px; padding: 1px 3px; }}
            QFrame#formatacao QToolButton:checked {{ background: {marcado}; }}
            QFrame#formatacao QToolButton::menu-indicator {{ image: none; width: 0; }}
            QToolButton#alinhar {{ border-radius: 0; margin: 0; }}
            QFrame#busca QPushButton {{ background: {botao}; color: {texto}; border: 1px solid {borda};
                border-radius: 5px; padding: 2px 10px; }}
            QLabel#contagem {{ color: #8e8e93; padding: 0 4px; }}
            QFrame#busca QCheckBox {{ color: {texto}; }}
            QLabel#rodape {{ background: {barra}; color: #8e8e93; padding: 3px 12px; border-top: 1px solid {borda};
                font-size: 11px; }}
            QTabBar::tab {{ background: {fora}; color: {texto}; padding: 5px 18px; border: none;
                border-right: 1px solid {borda}; }}
            QTabBar::tab:selected {{ background: {barra}; }}
        """)
        self._icones()
        for d in self.docs():
            d.viewport().update()
        if self.doc():
            self._sincronizar()
        self.regua.update()

    def changeEvent(self, e):
        if e.type() == QEvent.ApplicationPaletteChange and not getattr(self, '_pintando', False):
            self._pintando = True
            antes, self.escuro = self.escuro, None
            if tema_escuro() != antes:
                self._aparencia()
            else:
                self.escuro = antes
            self._pintando = False
        super().changeEvent(e)

    # ---------- arrastar arquivos
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            if u.isLocalFile():
                self.abrir_arquivo(u.toLocalFile())


def nova_janela(doc=None, vazia=False):
    j = Janela(doc)
    if JANELAS[:-1]:
        anterior = JANELAS[-2]
        j.move(anterior.pos() + QPointF(24, 24).toPoint())
    j.show()
    return j


def sair():
    for j in list(JANELAS):
        j.close()
        if j in JANELAS:          # cancelou
            return


def abrir_caminhos(caminhos):
    """Cada arquivo numa janela (como no Mac); sem arquivo, um documento novo."""
    if not caminhos:
        nova_janela()
        return
    for c in caminhos:
        livre = next((j for j in JANELAS if j.doc() and j.doc().vazio() and j.abas.count() == 1), None)
        j = livre or nova_janela()
        if j.abrir_arquivo(c) is None and not livre and j.doc() and j.doc().vazio():
            j.close()
        else:
            j.raise_()
            j.activateWindow()


def main():
    if '--version' in sys.argv:
        print(f'macbook-editor {__version__}')
        return
    for k, v in (('XDG_CURRENT_DESKTOP', 'KDE'), ('KDE_FULL_SESSION', 'true'), ('KDE_SESSION_VERSION', '5')):
        os.environ.setdefault(k, v)
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    app = QApplication(sys.argv)
    args = [QUrl(a).toLocalFile() if a.startswith('file:') else a for a in sys.argv[1:] if not a.startswith('-')]
    args = [os.path.abspath(a) for a in args]
    # Uma instância só: se já há um Editor aberto, ele abre os arquivos
    s = QLocalSocket()
    s.connectToServer(SERVIDOR)
    if s.waitForConnected(300):
        s.write(json.dumps(args).encode() + b'\n')
        s.waitForBytesWritten(1000)
        s.disconnectFromServer()
        return
    QLocalServer.removeServer(SERVIDOR)
    srv = QLocalServer()
    srv.listen(SERVIDOR)

    def chegou():
        c = srv.nextPendingConnection()

        def ler():
            if not c.canReadLine():
                return
            try:
                lista = json.loads(bytes(c.readLine()).decode())
            except ValueError:
                lista = []
            abrir_caminhos(lista)
        c.readyRead.connect(ler)
        if c.bytesAvailable():
            ler()
    srv.newConnection.connect(chegou)
    if macmenu:
        macmenu.instalar(app)
    CFG.update(ler_cfg())
    app.setApplicationName(nome_app())
    app.setDesktopFileName('macbook-editor')
    app.setWindowIcon(QIcon.fromTheme('accessories-text-editor'))
    abrir_caminhos(args)
    if not JANELAS:
        return
    app._servidor = srv
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
