#!/usr/bin/env python3
"""Testes do Editor de Texto, sem tela (offscreen), numa pasta temporária com HOME falso.
As conversões pelo LibreOffice (.docx, .rtf, ler .odt) só rodam se houver soffice; senão, são puladas.
Uso: python3 teste_editor.py [caminho/do/editor]     SO=trecho filtra os casos."""
import os
import shutil
import sys
import tempfile
import time
import traceback
import zipfile
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['MACBOOK_EDITOR_SEM_PERGUNTA'] = '1'
os.environ['MACBOOK_APARENCIA'] = 'claro'
os.environ['LANG'] = 'pt_BR.UTF-8'
BASE = Path(tempfile.mkdtemp(prefix='teste-editor-'))
os.environ['HOME'] = str(BASE)
os.environ['XDG_CONFIG_HOME'] = str(BASE / 'config')
os.environ['XDG_CACHE_HOME'] = str(BASE / 'cache')
AQUI = Path(__file__).resolve().parent
ED = Path(sys.argv[1] if len(sys.argv) > 1 else AQUI / 'editor.py')
for p in (str(AQUI), '/usr/local/share/pomar/editor'):
    if os.path.isfile(os.path.join(p, 'formatos.py')):
        sys.path.insert(0, p)
        break
DOCS = BASE / 'docs'
DOCS.mkdir()
casos = []
pulados = []


def caso(f):
    casos.append(f)
    return f


def igual(a, b, msg=''):
    assert a == b, f'{msg} esperado {b!r}, veio {a!r}'


class Pular(Exception):
    pass


def main():
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QFont, QTextCursor, QTextListFormat
    from PyQt5.QtWidgets import QApplication
    app = QApplication(sys.argv)
    spec = spec_from_file_location('editor_app', ED, loader=SourceFileLoader('editor_app', str(ED)))
    E = module_from_spec(spec)
    spec.loader.exec_module(E)
    import formatos as F
    import ortografia as O

    def esperar(cond, t=3.0):
        fim = time.time() + t
        while time.time() < fim:
            app.processEvents()
            if cond():
                return True
            time.sleep(0.02)
        return cond()

    def janela(rico=True):
        E.CFG.clear()
        E.CFG.update({'novo_rico': rico, 'ortografia': False})
        j = E.Janela()
        j.show()
        return j

    def fechar(j):
        j._fechando = True
        j.close()
        app.processEvents()

    def tem_lo():
        if not F.soffice():
            raise Pular('sem LibreOffice (soffice)')

    # ------------------------------------------------------------ texto simples
    @caso
    def txt_utf8_abre_e_salva_igual():
        p = DOCS / 'nota.txt'
        p.write_text('Olá, coração!\nSegunda linha — com travessão.\n', encoding='utf-8')
        j = janela()
        d = j.abrir_arquivo(str(p))
        assert d and not d.rico, 'txt abre como texto simples'
        igual(d.codificacao, 'utf-8')
        igual(j.windowTitle(), 'nota.txt')
        d.moveCursor(QTextCursor.End)
        d.insertPlainText('Mais uma.')
        assert j.windowTitle().endswith('— Editado'), j.windowTitle()
        assert j.salvar()
        igual(p.read_text(encoding='utf-8'), 'Olá, coração!\nSegunda linha — com travessão.\nMais uma.')
        igual(j.windowTitle(), 'nota.txt')
        assert str(p) in E.recentes(), 'entra em Abrir Recente'
        fechar(j)

    @caso
    def txt_windows_1252_e_crlf_mantidos():
        p = DOCS / 'antigo.txt'
        p.write_bytes('ação\r\nfim\r\n'.encode('cp1252'))
        j = janela()
        d = j.abrir_arquivo(str(p))
        igual(d.toPlainText(), 'ação\nfim\n')
        igual((d.codificacao, d.fim), ('cp1252', '\r\n'))
        d.document().setModified(True)
        assert j.salvar()
        igual(p.read_bytes(), 'ação\r\nfim\r\n'.encode('cp1252'))
        fechar(j)

    @caso
    def txt_colar_formatado_vira_simples():
        from PyQt5.QtCore import QMimeData
        j = janela(rico=False)
        d = j.doc()
        m = QMimeData()
        m.setHtml('<b>forte</b>')
        m.setText('forte')
        d.insertFromMimeData(m)
        igual(d.toPlainText(), 'forte')
        assert '<b>' not in d.toHtml() and 'font-weight:600' not in d.toHtml() and 'font-weight:700' not in d.toHtml()
        fechar(j)

    # ------------------------------------------------------------ html e odt (Qt)
    @caso
    def html_abre_e_salva():
        p = DOCS / 'pagina.html'
        p.write_text('<html><body><h1>Título</h1><p>Um <b>negrito</b> e <i>itálico</i>.</p></body></html>',
                     encoding='utf-8')
        j = janela()
        d = j.abrir_arquivo(str(p))
        assert d.rico
        assert 'negrito' in d.toPlainText()
        c = d.document().find('negrito')
        assert c.charFormat().fontWeight() >= QFont.Bold, 'negrito preservado'
        d.moveCursor(QTextCursor.End)
        d.insertPlainText(' Fim.')
        assert j.salvar()
        t = p.read_text(encoding='utf-8')
        assert 'Fim.' in t and 'negrito' in t and 'font-weight' in t
        # o <h1> de um HTML vai para o .docx com tamanho em pontos (o Word não guarda o tamanho relativo)
        if F.soffice():
            assert j.salvar_como(d, str(DOCS / 'pagina.docx'), 'docx'), getattr(j, 'ultimo_aviso', '')
            d3, _ = F.documento_de(str(DOCS / 'pagina.docx'))
            assert d3.find('Título').charFormat().fontPointSize() >= 20
        fechar(j)

    @caso
    def odt_salva_pelo_qt():
        j = janela()
        d = j.doc()
        d.insertPlainText('Documento ODF com ')
        j.negrito(True)
        d.insertPlainText('negrito')
        p = DOCS / 'novo.odt'
        assert j.salvar_como(d, str(p), 'odt')
        with zipfile.ZipFile(p) as z:
            x = z.read('content.xml').decode()
            igual(z.testzip(), None)
        assert 'Documento ODF com' in x and 'negrito' in x
        igual((d.caminho, d.formato), (str(p), 'odt'))
        fechar(j)

    # ------------------------------------------------------------ LibreOffice
    @caso
    def sem_libreoffice_mensagem_clara():
        antes = os.environ.get('MACBOOK_EDITOR_SOFFICE')
        os.environ['MACBOOK_EDITOR_SOFFICE'] = ''
        try:
            j = janela()
            p = DOCS / 'x.docx'
            p.write_bytes(b'PK\x03\x04 falso')
            assert j.abrir_arquivo(str(p)) is None
            assert 'LibreOffice' in j.ultimo_aviso[1], j.ultimo_aviso
            j.doc().insertPlainText('a')
            assert not j.salvar_como(j.doc(), str(DOCS / 'y.rtf'), 'rtf')
            assert 'LibreOffice' in j.ultimo_aviso[1]
            assert not (DOCS / 'y.rtf').exists()
            fechar(j)
        finally:
            if antes is None:
                os.environ.pop('MACBOOK_EDITOR_SOFFICE', None)
            else:
                os.environ['MACBOOK_EDITOR_SOFFICE'] = antes

    def ida_e_volta(ext):
        tem_lo()
        j = janela()
        d = j.doc()
        j.aplicar_estilo('Título')
        d.insertPlainText('Título grande\n')
        j.aplicar_estilo('Corpo')
        d.insertPlainText('Texto de teste em ' + ext.upper() + ' com ')
        j.negrito(True)
        d.insertPlainText('parte forte')
        j.negrito(False)
        d.insertPlainText(' e acentuação.')
        p = DOCS / f'ida-volta.{ext}'
        assert j.salvar_como(d, str(p), ext), getattr(j, 'ultimo_aviso', '')
        assert p.stat().st_size > 100
        fechar(j)
        j = janela()
        d2 = j.abrir_arquivo(str(p))
        assert d2 is not None, getattr(j, 'ultimo_aviso', '')
        t = d2.toPlainText()
        assert f'Texto de teste em {ext.upper()} com parte forte e acentuação.' in t, t
        c = d2.document().find('parte forte')
        assert c.charFormat().fontWeight() >= QFont.DemiBold, f'negrito perdido no {ext}'
        t = d2.document().find('Título grande').charFormat().fontPointSize()
        assert t >= 20, f'o título voltou com {t} pt no {ext}'
        igual(d2.formato, ext)
        assert d2.temp and os.path.isdir(d2.temp)
        temp = d2.temp
        fechar(j)
        assert not os.path.exists(temp), 'pasta temporária apagada ao fechar'

    @caso
    def docx_ida_e_volta_pelo_libreoffice():
        ida_e_volta('docx')

    @caso
    def rtf_ida_e_volta_pelo_libreoffice():
        ida_e_volta('rtf')

    @caso
    def odt_abre_pelo_libreoffice():
        tem_lo()
        p = DOCS / 'novo.odt'
        if not p.exists():
            raise Pular('depende do odt salvo antes')
        j = janela()
        d = j.abrir_arquivo(str(p))
        assert d and 'Documento ODF com negrito' in d.toPlainText(), getattr(j, 'ultimo_aviso', '')
        fechar(j)

    # ------------------------------------------------------------ simples ⇄ formatado
    @caso
    def converter_em_texto_simples_e_de_volta():
        j = janela()
        d = j.doc()
        j.negrito(True)
        d.insertPlainText('forte ')
        j.negrito(False)
        d.insertPlainText('normal')
        p = DOCS / 'conv.html'
        assert j.salvar_como(d, str(p), 'html')
        igual(j.a_converter.text(), 'Converter em Texto Simples')
        assert j.converter()
        assert not d.rico and d.formato == 'txt'
        igual(d.toPlainText(), 'forte normal')
        c = d.document().find('forte')
        assert c.charFormat().fontWeight() < QFont.Bold, 'formatação removida'
        igual((d.caminho, d.sugestao), (None, 'conv.txt'), 'o próximo Salvar pergunta, já com .txt')
        assert not j.barra.isVisible(), 'sem barra de formatação no texto simples'
        igual(j.a_converter.text(), 'Converter em Texto Formatado')
        assert j.converter()
        assert d.rico and d.formato in ('rtf', 'odt') and j.barra.isVisible()
        igual(d.toPlainText(), 'forte normal')
        assert d.sugestao.endswith('.' + d.formato)
        fechar(j)

    # ------------------------------------------------------------ busca
    @caso
    def encontrar_e_substituir():
        j = janela(rico=False)
        d = j.doc()
        d.setPlainText('Maçã verde, maçã vermelha e MAÇÃ amarela; maçãs.')
        j.busca.mostrar(True)
        j.busca.campo.setText('maçã')
        igual(len(j.busca.ocorrencias()), 4, 'sem diferenciar maiúsculas:')
        igual(j.busca.contagem.text(), '4 resultados')
        igual(len(d.extraSelections()), 4, 'todas marcadas')
        j.busca.a_inteira.setChecked(True)
        igual(len(j.busca.ocorrencias()), 3, 'palavra inteira:')
        j.busca.a_maiusc.setChecked(False)
        igual(len(j.busca.ocorrencias()), 1, 'diferenciando maiúsculas:')
        j.busca.a_maiusc.setChecked(True)
        j.busca.a_inteira.setChecked(False)
        d.moveCursor(QTextCursor.Start)
        assert j.busca.seguinte(True)
        igual(d.textCursor().selectionStart(), 0)
        assert j.busca.seguinte(True)
        igual(d.textCursor().selectionStart(), 12)
        assert j.busca.seguinte(False)
        igual(d.textCursor().selectionStart(), 0)
        assert j.busca.seguinte(False), 'dá a volta'
        igual(d.textCursor().selectionStart(), 42)
        j.busca.campo_subst.setText('pera')
        d.moveCursor(QTextCursor.Start)
        j.busca.seguinte(True)
        j.busca.substituir()
        assert d.toPlainText().startswith('pera verde'), d.toPlainText()
        igual(j.busca.substituir_tudo(), 3)
        igual(d.toPlainText(), 'pera verde, pera vermelha e pera amarela; peras.')
        d.undo()
        igual(d.toPlainText(), 'pera verde, maçã vermelha e MAÇÃ amarela; maçãs.', 'Tudo se desfaz de uma vez:')
        j.busca.fechar()
        assert not j.busca.isVisible() and not d.extraSelections()
        fechar(j)

    # ------------------------------------------------------------ formatação
    @caso
    def formatacao_basica():
        j = janela()
        d = j.doc()
        d.insertPlainText('Linha um')
        d.selectAll()
        j.negrito()
        j.italico()
        j.sublinhado()
        f = d.textCursor().charFormat()
        assert f.fontWeight() >= QFont.Bold and f.fontItalic() and f.fontUnderline()
        j.alinhar('centro')
        assert d.alignment() & Qt.AlignHCenter
        j.espacamento(150)
        igual(d.textCursor().blockFormat().lineHeight(), 150.0)
        j.aplicar_estilo('Título')
        igual(d.textCursor().blockFormat().headingLevel(), 1)
        igual(d.document().find('Linha').charFormat().fontPointSize(), 24.0)
        d.moveCursor(QTextCursor.End)
        d.insertPlainText('\nitem')
        j.lista(QTextListFormat.ListDecimal)
        assert d.textCursor().currentList() and d.textCursor().currentList().format().style() == QTextListFormat.ListDecimal
        j.lista(None)
        assert d.textCursor().currentList() is None
        d.selectAll()
        j.tamanho_relativo(1)
        assert d.textCursor().charFormat().fontPointSize() > 24
        j._cor_texto(E.QColor('#ff3b30'))
        igual(d.textCursor().charFormat().foreground().color().name(), '#ff3b30')
        j._sincronizar()
        assert j.b_negrito.isChecked() and j.b_alinhar['centro'].isChecked()
        j.mostrar_fontes()
        assert j.fontes.isVisible()
        fechar(j)

    @caso
    def pagina_regua_e_contagem():
        j = janela()
        d = j.doc()
        d.insertPlainText('Três palavras aqui e mais 2')
        assert not j.rodape.isVisible()
        j.alternar_contagem()
        assert j.rodape.isVisible()
        igual(j.rodape.text(), '6 palavras  ·  27 caracteres')
        c = d.textCursor()
        c.setPosition(0)
        c.setPosition(5, QTextCursor.KeepAnchor)
        d.setTextCursor(c)
        igual(j.rodape.text(), 'Seleção: 1 palavra  ·  5 caracteres')
        j.alternar_contagem()
        j.alternar_pagina()
        assert d.pagina and d.lineWrapMode() == E.QTextEdit.FixedPixelWidth
        igual(j.a_pagina.text(), 'Ajustar à Janela')
        j.alternar_pagina()
        assert not d.pagina
        r = j.regua.isVisibleTo(j)
        j.alternar_regua()
        igual(j.regua.isVisibleTo(j), not r)
        j.alternar_regua()
        fechar(j)

    @caso
    def regua_muda_recuo():
        j = janela()
        j.resize(700, 500)
        j.regua.show()
        app.processEvents()
        d = j.doc()
        d.insertPlainText('Parágrafo com recuo')
        x0 = int(j.regua._origem())
        from PyQt5.QtGui import QMouseEvent
        from PyQt5.QtCore import QEvent
        for tipo, x in ((QEvent.MouseButtonPress, x0), (QEvent.MouseMove, x0 + 76), (QEvent.MouseButtonRelease, x0 + 76)):
            app.sendEvent(j.regua, QMouseEvent(tipo, E.QPointF(x, 20), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
        assert d.textCursor().blockFormat().leftMargin() > 50, d.textCursor().blockFormat().leftMargin()
        fechar(j)

    # ------------------------------------------------------------ ortografia
    @caso
    def ortografia_pt_br():
        o = O.Ortografia.carregar('pt_BR')
        if not o:
            raise Pular('sem libhunspell ou sem dicionário pt_BR')
        assert o.correta('coração') and o.correta('maçã') and not o.correta('caza')
        assert 'casa' in o.sugestoes('caza')
        igual([e[2] for e in o.erros('Uma caza bonita, ONU e CPF.')], ['caza'])
        o.aprender('pomaresco')
        assert o.correta('pomaresco')
        assert 'pomaresco' in (BASE / 'config' / 'macbook-editor' / 'palavras.txt').read_text()
        # no documento: o sublinhado e "Verificar Documento Agora"
        E.ORTOGRAFIA['obj'] = o
        j = janela()
        d = j.doc()
        d.verificar(o)
        d.insertPlainText('Uma frase com caza no meio.')
        d.moveCursor(QTextCursor.Start)
        assert j.verificar_agora()
        igual(d.textCursor().selectedText(), 'caza')
        bl = d.document().firstBlock()
        assert any(r.format.underlineStyle() == E.QTextCharFormat.SpellCheckUnderline for r in bl.layout().formats())
        fechar(j)

    # ------------------------------------------------------------ janelas, abas, PDF
    @caso
    def abas_janelas_e_pdf():
        j = janela()
        j.doc().insertPlainText('Primeiro')
        j2 = E.nova_janela(E.Documento(rico=True))
        j2.doc().insertPlainText('Segundo')
        j.mesclar_janelas()
        app.processEvents()
        igual(j.abas.count(), 2)
        assert j2 not in E.JANELAS
        assert j.abas.tabBar().isVisible(), 'com 2 abas a barra aparece'
        j3 = j.mover_para_janela()
        igual(j.abas.count(), 1)
        igual(j3.doc().toPlainText(), 'Segundo')
        fechar(j3)
        pdf = DOCS / 'saida.pdf'
        assert j.exportar_pdf(str(pdf))
        assert pdf.read_bytes()[:5] == b'%PDF-'
        fechar(j)

    @caso
    def abrir_o_mesmo_arquivo_reusa_a_janela():
        p = DOCS / 'unico.txt'
        p.write_text('x', encoding='utf-8')
        j = janela()
        a = j.abrir_arquivo(str(p))
        b = j.abrir_arquivo(str(p))
        assert a is b
        igual(j.abas.count(), 1, 'o documento vazio dá lugar ao aberto')
        fechar(j)

    @caso
    def aparencia_escura():
        os.environ['MACBOOK_APARENCIA'] = 'escuro'
        j = janela()
        assert j.escuro
        assert QApplication.palette().color(E.QPalette.Base).lightness() < 60
        j.grab()
        fechar(j)
        os.environ['MACBOOK_APARENCIA'] = 'claro'

    so = os.environ.get('SO', '')
    sel = [c for c in casos if so in c.__name__]
    ok = 0
    for c in sel:
        nome = c.__name__.replace('_', ' ')
        try:
            c()
            ok += 1
            print(f'OK    editor: {nome}')
        except Pular as e:
            ok += 1
            print(f'OK    editor: {nome} (pulado: {e})')
        except Exception as e:
            print(f'FALHA editor: {nome}\n        → {e}')
            if os.environ.get('DEPURAR'):
                traceback.print_exc()
        for j in list(E.JANELAS):
            j._fechando = True
            j.close()
        app.processEvents()
    print(f'== Editor de Texto: {ok}/{len(sel)} OK')
    shutil.rmtree(BASE, ignore_errors=True)
    return 0 if ok == len(sel) else 1


if __name__ == '__main__':
    sys.exit(main())
