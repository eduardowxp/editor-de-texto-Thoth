import ctypes as c
import re
from imagens import Anexos, LINK
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QImage, QTextBlockUserData
from PySide6.QtWidgets import QMessageBox
from functools import lru_cache
from pathlib import Path

from PySide6.QtGui import (QColor, QFont, QSyntaxHighlighter, QTextCharFormat,
                         QTextCursor, QTextFormat, QTextBlockFormat)
from PySide6.QtWidgets import QPlainTextEdit, QTextBrowser


class Dicionario:
    def __init__(self):
        pasta = Path(__file__).parent / 'dicionario'
        self.lib = lib = c.CDLL('libhunspell-1.7.so.0')
        p, s = c.c_void_p, c.c_char_p
        lista = c.POINTER(c.POINTER(s))
        lib.Hunspell_create.restype = p
        lib.Hunspell_create.argtypes = [s, s]
        lib.Hunspell_spell.argtypes = [p, s]
        lib.Hunspell_suggest.argtypes = [p, lista, s]
        lib.Hunspell_free_list.argtypes = [p, lista, c.c_int]
        lib.Hunspell_destroy.argtypes = [p]
        self.handle = lib.Hunspell_create(*(bytes(pasta / ('pt_BR.' + ext))
                                           for ext in ('aff', 'dic')))
        if not self.handle:
            raise OSError('Dicionário indisponível')

    def __del__(self):
        if getattr(self, 'handle', None):
            self.lib.Hunspell_destroy(self.handle)

    @lru_cache(8192)
    def aceita(self, palavra):
        return bool(self.lib.Hunspell_spell(self.handle, palavra.encode()))

    def sugerir(self, palavra):
        itens = c.POINTER(c.c_char_p)()
        n = self.lib.Hunspell_suggest(self.handle, c.byref(itens), palavra.encode())
        try:
            return [itens[i].decode() for i in range(min(n, 6))]
        finally:
            if n > 0:
                self.lib.Hunspell_free_list(self.handle, c.byref(itens), n)


DESTAQUE = re.compile(r'==([^=\n]+?)==')


def marca_texto(fmt):
    fmt.setBackground(QColor('#F1D581'))
    fmt.setForeground(QColor('#161616'))
    return fmt


class Markdown(QSyntaxHighlighter):
    def __init__(self, editor):
        self.editor = editor
        self.dinamico = True
        self.ativo = editor.textCursor().block()
        self.posicao = None
        super().__init__(editor.document())
        editor.cursorPositionChanged.connect(self.mover)

    def ativar(self, ativo):
        self.dinamico = ativo
        self.rehighlight()

    def mover(self):
        atual = self.editor.textCursor().block()
        if atual == self.ativo:
            if self.dinamico and self.posicao != self.editor.textCursor().positionInBlock():
                self.rehighlightBlock(atual)
            return
        anterior, self.ativo = self.ativo, atual
        if self.dinamico:
            if anterior.isValid():
                self.rehighlightBlock(anterior)
            self.rehighlightBlock(atual)

    def highlightBlock(self, texto):
        self.setCurrentBlockUserData(None)
        if len(texto) > 12000:
            return
        # Os índices do Qt contam unidades UTF-16, inclusive depois de emojis.
        pos = [0]
        for letra in texto:
            pos.append(pos[-1] + 1 + (ord(letra) > 65535))

        def aplicar(a, b, estilo):
            self.setFormat(pos[a], pos[b] - pos[a], estilo)

        cerca = texto.lstrip().startswith('```')
        dentro = self.previousBlockState() == 1
        self.setCurrentBlockState(int(dentro != cerca))
        codigo = QTextCharFormat()
        codigo.setFontFamilies(['monospace'])
        codigo.setForeground(QColor('#77552D' if getattr(self.editor.window(), "light", False) else '#D9CBB4'))
        if cerca or dentro:
            aplicar(0, len(texto), codigo)
            return
        cursor = self.editor.textCursor()
        local = cursor.positionInBlock() if self.currentBlock() == cursor.block() else None
        if local is not None:
            self.posicao = local

        def esconder(a, b):
            return self.dinamico and (local is None or not pos[a] <= local < pos[b])

        oculto = QTextCharFormat()
        oculto.setForeground(QColor(Qt.GlobalColor.transparent))
        oculto.setProperty(QTextFormat.Property.FontPixelSize, 1)
        imagem = LINK.fullmatch(texto)
        if imagem and self.dinamico and local is None:
            foto = self.editor.anexos.miniatura(imagem[1])
            if not foto.isNull():
                aplicar(0,len(texto),oculto)
                # Reserva espaço na linha sem substituir o Markdown no documento.
                altura = QTextCharFormat(oculto)
                altura.setProperty(QTextFormat.Property.FontPixelSize,max(22,foto.height()))
                aplicar(0,1,altura)
                self.setCurrentBlockUserData(Foto(imagem[1]))
                return
        titulo = re.match(r'^(#{1,6})\s', texto)
        if titulo:
            fmt = QTextCharFormat()
            fmt.setFontWeight(QFont.Weight.DemiBold)
            fmt.setProperty(QTextFormat.Property.FontPixelSize,
                            self.editor.font().pixelSize() + 2 * max(1, 6-len(titulo[1])))
            aplicar(0, len(texto), fmt)
        marca = re.match(r'^\s*(?:#{1,6}|>|[-*+]|\d+\.)\s', texto)
        if marca:
            aplicar(0, marca.end(), oculto if titulo and esconder(0, marca.end()) and len(texto) > marca.end() else QColor('#526470' if getattr(self.editor.window(), "light", False) else '#B3B3B6'))
            if texto.startswith('> '):
                citacao = QTextCharFormat()
                citacao.setForeground(QColor('#526470' if getattr(self.editor.window(), "light", False) else '#B3B3B6'))
                citacao.setFontItalic(True)
                aplicar(0,len(texto),citacao)
        # O cursor do Qt fica logo após o último delimitador ao fechar um trecho.
        # Só a apresentação muda. O texto e as posições de desfazer são preservados.
        padrao = (r'(?<!\\)(?:`[^`]+`|(?<!!)\[[^\]]+\]\([^)]+\)|'
                  r'\*\*[^*]+\*\*|(?<!\*)\*[^*]+\*(?!\*)|~~[^~]+~~|'
                  r'(?<!\w)(?:__[^_]+__|_[^_]+_)(?!\w))')
        protegido = bytearray(len(texto))
        for m in re.finditer(padrao, texto):
            a, b = m.span()
            trecho = m[0]
            n = 2 if trecho.startswith(('**', '__', '~~')) else 1
            fim = b - n
            fmt = self.format(pos[a])
            if trecho.startswith('`'):
                fmt = codigo
                protegido[a:b] = bytes([1]) * (b-a)
            elif trecho.startswith('['):
                fim = a + trecho.index('](')
                fmt.setForeground(QColor('#245D83' if getattr(self.editor.window(), "light", False) else '#99D5FF'))
                fmt.setFontUnderline(True)
                protegido[fim:b] = bytes([1]) * (b-fim)
            elif trecho.startswith('~~'):
                fmt.setFontStrikeOut(True)
            elif n == 2:
                fmt.setFontWeight(QFont.Weight.Bold)
            else:
                fmt.setFontItalic(True)
            aplicar(a, b, fmt)
            if esconder(a, b):
                aplicar(a, a+n, oculto)
                aplicar(fim, b, oculto)

        for m in re.finditer(r'https?://[^\s)*~\x60]+|[^\W\d_]{2,}', texto):
            if protegido[m.start()]:
                continue
            if m[0].startswith(('http:', 'https:')):
                aplicar(*m.span(), codigo)
            elif (self.editor.corrigir and len(m[0]) <= 64
                  and not self.editor.dic.aceita(m[0])):
                fmt = self.format(pos[m.start()])
                fmt.setUnderlineStyle(QTextCharFormat.UnderlineStyle.SpellCheckUnderline)
                fmt.setUnderlineColor(QColor('#AD3741' if getattr(self.editor.window(), "light", False) else '#FF928C'))
                aplicar(*m.span(), fmt)

        for m in DESTAQUE.finditer(texto):
            if protegido[m.start()]:
                continue
            for i in range(*m.span(1)):
                aplicar(i,i+1,marca_texto(self.format(pos[i])))
            if esconder(*m.span()):
                aplicar(m.start(),m.start()+2,oculto)
                aplicar(m.end()-2,m.end(),oculto)


class Foto(QTextBlockUserData):
    def __init__(self,nome):
        super().__init__()
        self.nome = nome


class Editor(QPlainTextEdit):
    marcar = Signal()

    def __init__(self):
        super().__init__()
        self.anexos = Anexos()

    def paintEvent(self,event):
        super().paintEvent(event)
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        bloco = self.firstVisibleBlock()
        while bloco.isValid():
            rect = self.blockBoundingGeometry(bloco).translated(self.contentOffset())
            if rect.top() > event.rect().bottom():
                break
            foto = bloco.userData()
            if isinstance(foto,Foto) and rect.bottom() >= event.rect().top():
                img = self.anexos.miniatura(foto.nome)
                alvo = img.rect()
                if alvo.width()>self.viewport().width()-8:
                    alvo.setSize(alvo.size().scaled(max(1,self.viewport().width()-8),img.height(),Qt.AspectRatioMode.KeepAspectRatio))
                alvo.moveTopLeft(rect.topLeft().toPoint())
                alvo.translate(4,max(0,int((rect.height()-alvo.height())/2)))
                p.drawImage(alvo,img)
            bloco = bloco.next()

    def inserir(self, imagens):
        try:
            links = [self.anexos.adicionar(i) for i in imagens]
        except ValueError as erro:
            QMessageBox.warning(self,'Inserir imagem',str(erro))
            return
        c = self.textCursor()
        prefixo = '' if c.atBlockStart() else '\n'
        c.insertText(prefixo+'\n'.join(links)+'\n')
        self.setTextCursor(c)
        self.setFocus()

    def dropEvent(self, event):
        dados = event.mimeData()
        if dados.hasImage() or any(url.isLocalFile() for url in dados.urls()):
            event.setDropAction(Qt.DropAction.CopyAction)
            self.setTextCursor(self.cursorForPosition(event.position().toPoint()))
            self.insertFromMimeData(dados)
            event.accept()
            return
        super().dropEvent(event)

    def canInsertFromMimeData(self, dados):
        return dados.hasImage() or dados.hasUrls() or dados.hasText()

    def insertFromMimeData(self, dados):
        arquivos = [u.toLocalFile() for u in dados.urls() if u.isLocalFile()
                    and Path(u.toLocalFile()).suffix.lower() in {'.png','.jpg','.jpeg','.gif','.webp','.bmp'}]
        if arquivos:
            self.inserir(arquivos)
        elif dados.hasImage():
            self.inserir([dados.imageData()])
        else:
            super().insertFromMimeData(dados)

    def keyPressEvent(self,event):
        if event.key() in (Qt.Key.Key_Return,Qt.Key.Key_Enter) and not event.modifiers():
            c = self.textCursor()
            m = re.fullmatch(r'(\s*)([-+*]|\d+\.|>) (.*)',c.block().text())
            if m and c.atBlockEnd() and not c.hasSelection() and c.block().userState()!=1:
                if not m[3]:
                    c.movePosition(QTextCursor.MoveOperation.StartOfBlock,QTextCursor.MoveMode.KeepAnchor)
                    c.removeSelectedText()
                else:
                    marcador = m[2]
                    if marcador.endswith('.') and len(marcador)<10:
                        marcador = str(int(marcador[:-1])+1)+'.'
                    c.insertText('\n'+m[1]+marcador+' ')
                self.setTextCursor(c)
                return
        super().keyPressEvent(event)


    def contextMenuEvent(self, event):
        menu = self.createStandardContextMenu()
        if self.textCursor().hasSelection():
            acao = menu.addAction('Marca-texto    Ctrl+Shift+H')
            acao.triggered.connect(lambda:self.marcar.emit())
            menu.insertAction(menu.actions()[0],acao)
        if self.corrigir and not self.textCursor().hasSelection():
            cursor = self.cursorForPosition(event.pos())
            cursor.select(QTextCursor.SelectionType.WordUnderCursor)
            palavra = cursor.selectedText()
            if palavra.isalpha() and len(palavra) <= 64 and not self.dic.aceita(palavra):
                inicio = menu.actions()[0]
                menu.insertSeparator(inicio)
                for opcao in reversed(self.dic.sugerir(palavra)):
                    acao = menu.addAction(opcao)
                    menu.insertAction(menu.actions()[0], acao)
                    acao.triggered.connect(lambda _, s=opcao: cursor.insertText(s))
        menu.exec(event.globalPos())
        menu.deleteLater()


class Leitura(QTextBrowser):
    def diagramar(self, centralizar):
        doc = self.document()
        doc.setDocumentMargin(18)
        self.fotos = []
        bloco = doc.begin()
        while bloco.isValid():
            cursor = QTextCursor(bloco)
            fmt = bloco.blockFormat()
            titulo = fmt.headingLevel()
            imagem = '\ufffc' in bloco.text()
            fmt.setTopMargin(20 if titulo and bloco.previous().isValid() else 0)
            fmt.setBottomMargin(16 if imagem else 10 if titulo else 4 if bloco.textList() else 12)
            fmt.setLineHeight(100 if imagem else 120,
                              QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
            if centralizar:
                fmt.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            cursor.setBlockFormat(fmt)
            if imagem:
                it = bloco.begin()
                while not it.atEnd():
                    trecho = it.fragment()
                    formato = trecho.charFormat()
                    if formato.isImageFormat():
                        foto = self.anexos.miniatura(formato.toImageFormat().name())
                        if not foto.isNull():
                            self.fotos.append((trecho.position(), foto.size()))
                    it += 1
            bloco = bloco.next()
        self.ajustar_fotos()

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self.ajustar_fotos()

    def ajustar_fotos(self):
        largura = max(1, self.viewport().width() - 2*self.document().documentMargin())
        for pos, tamanho in getattr(self, 'fotos', ()):
            cursor = QTextCursor(self.document())
            cursor.setPosition(pos)
            cursor.setPosition(pos+1, QTextCursor.MoveMode.KeepAnchor)
            fmt = cursor.charFormat().toImageFormat()
            alvo = min(largura, tamanho.width())
            if fmt.width() != alvo:
                fmt.setWidth(alvo)
                fmt.setHeight(alvo*tamanho.height()/tamanho.width())
                cursor.setCharFormat(fmt)

    def destacar(self):
        bloco = self.document().begin()
        while bloco.isValid():
            texto = bloco.text()
            for m in reversed(list(DESTAQUE.finditer(texto))):
                c = QTextCursor(bloco)
                inicio = bloco.position()+len(texto[:m.start()].encode('utf-16-le'))//2
                c.setPosition(inicio)
                c.setPosition(inicio+len(m[0].encode('utf-16-le'))//2,QTextCursor.MoveMode.KeepAnchor)
                c.insertText(m[1],marca_texto(c.charFormat()))
            bloco = bloco.next()


    def loadResource(self, tipo, url):
        return self.anexos.miniatura(url.toString()) if tipo == 2 else QImage()
