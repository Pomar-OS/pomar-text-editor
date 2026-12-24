"""Verificação ortográfica pelo Hunspell (a mesma biblioteca do LibreOffice e do Firefox), por ctypes.

Sem pacote Python extra: usa a libhunspell e os dicionários já instalados (hunspell-pt-br em /usr/share/hunspell).
Palavras aprendidas ficam em ~/.config/macbook-editor/palavras.txt (uma por linha).
Sem a biblioteca ou sem dicionário, `Ortografia.carregar()` devolve None e o Editor desativa a verificação.
"""
import ctypes
import ctypes.util
import os
import re

PASTAS = ['/usr/share/hunspell', '/usr/share/myspell', '/usr/share/myspell/dicts']
PALAVRA = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*")


def _lib():
    nomes = [os.environ.get('MACBOOK_EDITOR_HUNSPELL_LIB') or '', 'libhunspell-1.7.so.0', 'libhunspell.so']
    for n in nomes:
        if not n:
            continue
        try:
            return ctypes.CDLL(n)
        except OSError:
            continue
    n = ctypes.util.find_library('hunspell-1.7') or ctypes.util.find_library('hunspell')
    try:
        return ctypes.CDLL(n) if n else None
    except OSError:
        return None


def dicionario(idioma=None):
    """(aff, dic) do idioma (pt_BR, ou o do LANG), ou None."""
    pastas = [p for p in os.environ.get('MACBOOK_EDITOR_DICIONARIOS', '').split(':') if p] or PASTAS
    lang = (idioma or os.environ.get('LANG') or 'pt_BR').split('.')[0]
    for nome in (lang, 'pt_BR', lang.split('_')[0]):
        for p in pastas:
            aff, dic = os.path.join(p, nome + '.aff'), os.path.join(p, nome + '.dic')
            if os.path.isfile(aff) and os.path.isfile(dic):
                return aff, dic
    return None


class Ortografia:
    def __init__(self, lib, aff, dic):
        self.lib = lib
        lib.Hunspell_create.restype = ctypes.c_void_p
        lib.Hunspell_create.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        lib.Hunspell_spell.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        lib.Hunspell_suggest.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.POINTER(ctypes.c_char_p)),
                                         ctypes.c_char_p]
        lib.Hunspell_free_list.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.POINTER(ctypes.c_char_p)),
                                           ctypes.c_int]
        lib.Hunspell_add.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        lib.Hunspell_get_dic_encoding.restype = ctypes.c_char_p
        lib.Hunspell_get_dic_encoding.argtypes = [ctypes.c_void_p]
        self.h = lib.Hunspell_create(aff.encode(), dic.encode())
        self.cod = (lib.Hunspell_get_dic_encoding(self.h) or b'UTF-8').decode() or 'UTF-8'
        self.idioma = os.path.basename(aff)[:-4]
        self.cache, self.ignoradas = {}, set()
        self.arq = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'),
                                'macbook-editor', 'palavras.txt')
        try:
            with open(self.arq, encoding='utf-8') as f:
                for p in f.read().split():
                    self._add(p)
        except OSError:
            pass

    @classmethod
    def carregar(cls, idioma=None):
        lib = _lib()
        d = dicionario(idioma)
        if not lib or not d:
            return None
        try:
            return cls(lib, *d)
        except (AttributeError, OSError):
            return None

    def _b(self, palavra):
        return palavra.replace('’', "'").encode(self.cod, errors='replace')

    def _add(self, p):
        self.lib.Hunspell_add(self.h, self._b(p))
        self.cache[p] = True

    def correta(self, palavra):
        if palavra in self.cache:
            return self.cache[palavra]
        if palavra in self.ignoradas or len(palavra) < 2 or palavra.isupper():
            ok = True        # siglas (ONU, CPF) e letras sozinhas passam, como no Mac
        else:
            ok = bool(self.lib.Hunspell_spell(self.h, self._b(palavra)))
        if len(self.cache) > 200000:
            self.cache.clear()
        self.cache[palavra] = ok
        return ok

    def sugestoes(self, palavra, n=6):
        lista = ctypes.POINTER(ctypes.c_char_p)()
        k = self.lib.Hunspell_suggest(self.h, ctypes.byref(lista), self._b(palavra))
        r = [lista[i].decode(self.cod, errors='replace') for i in range(k)]
        if k:
            self.lib.Hunspell_free_list(self.h, ctypes.byref(lista), k)
        return r[:n]

    def aprender(self, palavra):
        self._add(palavra)
        try:
            os.makedirs(os.path.dirname(self.arq), exist_ok=True)
            with open(self.arq, 'a', encoding='utf-8') as f:
                f.write(palavra + '\n')
        except OSError:
            pass

    def ignorar(self, palavra):
        self.ignoradas.add(palavra)
        self.cache[palavra] = True

    def erros(self, texto):
        """[(início, tamanho, palavra)] das palavras erradas do texto."""
        return [(m.start(), m.end() - m.start(), m.group(0)) for m in PALAVRA.finditer(texto)
                if not self.correta(m.group(0))]
