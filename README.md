# Editor de Texto Thoth

Editor local de texto e Markdown para Linux. Usa Python 3, PySide6, Sílica 4.0 e Hunspell 1.7. O dicionário pt-BR VERO acompanha o projeto em `dicionario/`, com os avisos e licenças do pacote Debian hunspell-pt-br 1:25.2.3-1.

![Thoth com Sílica 4.0](design/interface/thoth-silica4.png)

[Ver o tema escuro](design/interface/thoth-silica4-escuro.png)

O Thoth abre em tema claro opaco com destaque Ardósia. A escrita e a prévia compartilham uma folha elevada. Ative o vidro para escrever diretamente sobre o fundo acetinado ou pressione F11 para ocultar o cabeçalho e o rodapé. Em **⋯ → Aparência**, escolha tema, cor de destaque, vidro, fonte e tamanho.

Para atualizar o nome no menu, execute novamente `./instalar.sh`. O Thoth mantém o identificador do atalho e as chaves de configuração do antigo Notas para preservar associações e preferências.

## Mural de notas

Clique nos quatro quadrados ao lado do modo foco ou use **Ctrl+M**. Clique em um bloco para abrir a nota. A seta de voltar e **Esc** retomam a edição atual. O alfinete move a nota para **Fixadas**. Para fixar um rascunho sem nome, escolha onde salvá-lo.

![Mural com notas fixadas](design/interface/mural.png)

- O mural reúne a nota em edição e os arquivos abertos ou salvos desde esta versão. Use **Adicionar notas…** para selecionar vários arquivos de texto ou Markdown antigos de uma vez.
- A busca considera o nome e o trecho inicial. Os trechos são lidos em segundo plano, até 4 KiB por arquivo. A nota em edição usa o texto atual. As demais aparecem por data de modificação dentro de cada seção.
- O botão direito em uma nota fora de edição oferece **Remover do mural**. O arquivo permanece no disco. Abra-o novamente para recolocá-lo no mural.
- O catálogo local em `$XDG_DATA_HOME/fosforo-notas/mural.sqlite3` (por padrão `~/.local/share/fosforo-notas/`) registra caminhos e fixações. Os trechos ficam em memória. Mover um arquivo pode deixar o bloco indisponível. Remova a referência antiga e adicione o novo caminho.

## Executar e instalar

No Debian 13, se precisar instalar dependências, use

```sh
sudo apt install python3-venv libhunspell-1.7-0 git
```

Se o ambiente do Sílica já está configurado em `../estetica1/silica-4.0/.venv`, o Thoth o encontra automaticamente. Para usar um ambiente próprio, execute na pasta do Thoth, ajustando o caminho para o pacote compartilhado.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e ../estetica1/silica-4.0
python3 notas.py --verificar-dependencias
```

Execute `python3 notas.py` ou `python3 notas.py arquivo.md`. Para adicionar ao menu de aplicativos e a **Abrir com → Editor de Texto Thoth** no Dolphin para texto e Markdown, execute `./instalar.sh` sem sudo. O atalho aponta para a pasta atual. Se mover a pasta, execute novamente. Para remover o atalho, exclua `fosforo-notas.desktop` em `~/.local/share/applications/` ou no diretório de aplicativos de XDG_DATA_HOME.

## Escrever

- Ctrl+N cria uma nota, Ctrl+O abre, Ctrl+S salva e Ctrl+Shift+S salva como.
- Ctrl+B, Ctrl+I e Ctrl+K inserem marcas de negrito, itálico e código. Ctrl+R alterna entre fonte e prévia. A prévia não carrega imagens externas nem abre links.
- Ctrl+F busca, Enter avança, Esc volta à escrita. Use Ctrl+A, Ctrl+C, Ctrl+X, Ctrl+V, Ctrl+Z e Ctrl+Y ou o menu de contexto.
- Clique com o botão direito sobre uma palavra sublinhada para sugestões. O menu **⋯ → Preferências** permite desativar o corretor.
- Tema, destaque e opacidade usam QSettings em Silica/thoth. As preferências de fonte, tamanho e edição continuam em Fosforo/Notas.

Use arquivos de texto UTF-8. A gravação usa QSaveFile para substituição atômica. O editor não sincroniza notas e não oferece criptografia. A área de transferência segue as configurações do desktop.

## Testes sem interface gráfica

```sh
python3 test_notas.py
QT_SCALE_FACTOR=1.5 python3 test_notas.py
```

## Markdown dinâmico e imagens

Na **Prévia** (Ctrl+R), use **⋯ → Centralizar texto e imagens na prévia**. Desmarque para voltar ao alinhamento à esquerda. O Thoth lembra a escolha para todas as notas e ajusta as imagens à largura disponível sem alterar o Markdown.

O cabeçalho reúne Modo foco, Prévia e Salvar. Abra **⋯** para criar ou abrir notas, inserir imagens e ajustar a aparência. Em janelas estreitas, procure as ações em **⋯**.

Escreva `# Título` ou feche um trecho como `**negrito**`, `*itálico*`, `~~riscado~~`, `==marca-texto==` ou `[nome](endereço)`. A formatação aparece na própria linha, inclusive para código entre crases. Volte com o cursor para dentro do trecho para editar os símbolos. Para editar os sinais de título, vá ao início da linha. O arquivo conserva o Markdown original. Para ver a sintaxe em todas as linhas, desmarque **⋯ → Preferências → Markdown dinâmico**. Enter continua listas e citações. Um segundo Enter numa linha vazia encerra a sequência.

Cole uma captura com Ctrl+V, arraste um arquivo ou use **⋯ → Inserir imagem…** (Ctrl+Shift+I). A grade permite escolher várias imagens. As miniaturas são geradas localmente, em memória.

Ao salvar, o Thoth incorpora os anexos no próprio Markdown como URLs de dados em Base64. Basta mover ou compartilhar o arquivo da nota. O editor mostra uma referência curta no lugar dos dados ao posicionar o cursor sobre a imagem. Outros editores podem exibir os dados codificados ou bloquear esse formato. A codificação aumenta o tamanho dos dados em cerca de um terço.

Imagens novas são reduzidas proporcionalmente até 1920 px no lado maior. O Thoth prefere PNG e usa JPEG com qualidade 86 para imagens opacas quando isso economiza pelo menos 20% e o PNG ultrapassa 80 kB. GIFs são importados como imagem estática. Guarde originais se precisar de resolução integral.

**Notas antigas** continuam lendo a pasta `imagens/`. Abra e salve com Ctrl+S para incorporar os anexos. Os arquivos antigos são preservados, pois outras notas ou versões podem depender deles.

## Modo foco

A escrita, a prévia e o modo foco usam o mesmo fundo. O vidro permite aproximadamente 5% de transparência com desfoque e 2% sem ele. Desligue Vidro para manter a janela opaca. Os antigos ajustes separados de brilho e transparência não são usados.

Pressione **F11** ou use **⋯ → Modo foco**. Arraste pela faixa invisível de 24 px acima do texto para mover a janela. F11 ou Esc restaura os controles. Com a busca aberta, o primeiro Esc fecha a busca.

## Marca-texto

Selecione uma palavra ou um trecho de uma linha e use **Ctrl+Shift+H**, o clique direito ou **⋯ → Formatação → Marca-texto**. Sem seleção, o atalho usa a palavra sob o cursor. Repita sobre o mesmo trecho para retirar. O arquivo registra `==texto==`, extensão que pode aparecer literalmente em outros leitores Markdown.

## Salvamento e privacidade

- Por padrão, após editar, o Thoth tenta gravar em cerca de 3 segundos. Se outra aplicação alterou o arquivo, ele preserva o original e cria um rascunho local. Use **Salvar como** para manter as duas versões.
- Notas sem nome e edições com **⋯ → Preferências → Salvar automaticamente** desligado também recebem rascunhos locais. Salvar ou descartar normalmente remove o rascunho da sessão. Após uma interrupção, abra a cópia oferecida na inicialização ou use **⋯ → Histórico e recuperação → Recuperar rascunhos**. Escolha um destino para salvar a cópia. Pode haver perda das últimas edições antes da gravação.
- **Histórico desta nota** abre como cópia uma das 20 versões de texto anteriores à gravação. Versões anteriores à incorporação dependem da pasta original de imagens. **Limpar histórico desta nota** apaga as versões do caminho atual. Apagar ou mover o arquivo pelo gerenciador não apaga essas cópias.
- Rascunhos ZIP com anexos e histórico de texto ficam em `$XDG_DATA_HOME/fosforo-notas` (normalmente `~/.local/share/fosforo-notas`). São arquivos locais sem criptografia, com permissões 600. A pasta onde você salva a nota, backups, área de transferência e sincronização do sistema têm políticas próprias. Não use o histórico como único backup.
- **Verificar imagens** confere a leitura do PNG ou JPEG e compara os 128 bits iniciais do SHA-256 com o nome do anexo. Essa verificação também ocorre ao abrir a nota. Ela detecta alterações acidentais e não autentica a origem da imagem.
- Os diálogos de arquivo usam Qt diretamente. A antiga pasta .qt6 com PyQt6 não é necessária.
