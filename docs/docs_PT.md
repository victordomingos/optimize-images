[English](https://github.com/victordomingos/optimize-images/blob/master/docs/docs_EN.md) |
**[Portugu&ecirc;s](https://github.com/victordomingos/optimize-images/blob/master/docs/docs_PT.md)**

# Optimize Images [![Github commits (since latest release)](https://img.shields.io/github/commits-since/victordomingos/optimize-images/latest.svg)](https://github.com/victordomingos/optimize-images)

Um utilitário de linha de comandos escrito em Python para ajudar a reduzir o tamanho de ficheiros de imagens.

Esta aplicação é escrita tanto quanto possível em Python puro, sem requisitos técnicos especiais para além do Pillow e
do watchdog, assegurando deste modo a compatibilidade com um vasto leque de sistemas. Caso não tenha a necessidade de
uma gestão de dependências tão rigorosa, encontrará provavelmente várias outras ferramentas de otimização de imagem mais
robustas e mais avançadas, baseadas em alguns binários executáveis externos bem conhecidos.

Podem ser adicionadas algumas funcionalidades que requeiram a presença de pacotes de terceiros não escritos em Python
puro, sendo que esses pacotes serão tratados como opcionais, tais como as funcionalidades que deles dependam.

![optimize-images - captura de imagem](https://user-images.githubusercontent.com/18650184/42172232-5788c43a-7e13-11e8-8094-5811e7fd55c1.png)

## Conteúdo

* **[Instalação e dependências](#instalação-e-dependências)**
    * [Escolher a versão do Python](#escolher-a-versão-do-python)

* **[Como utilizar](#como-utilizar)**
    * [Advertência](#advertência)
    * [Exemplos de utilização básica](#exemplos-de-utilização-básica)
    * [Obter ajuda sobre como usar esta aplicação](#obter-ajuda-sobre-como-usar-esta-aplicação)
    * [Opções independentes do formato](#opções-independentes-do-formato)
        - [Redimensionamento de imagens](#redimensionamento-de-imagens)
        - [Modo rápido](#modo-rápido)
        - [Escala de cinzentos](#escala-de-cinzentos)
        - [Guardar sem comparar tamanhos](#guardar-sem-comparar-tamanhos)
        - [Monitorizar pasta pela criação de novos ficheiros](#monitorizar-pasta-pela-criação-de-novos-ficheiros)
        - [Número máximo de tarefas em simultâneo](#número-máximo-de-tarefas-em-simultâneo)
        - [Perfis de cor](#perfis-de-cor)
        - [Configuração de saída](#configuração-de-saída)
        - [Controlo de qualidade SSIM](#controlo-de-qualidade-ssim)
    * [Opções específicas para cada formato](#opções-específicas-para-cada-formato)
        - [JPEG](#jpeg)
            - [Qualidade](#qualidade)
            - [Manter dados EXIF](#manter-dados-exif)
        - [PNG](#png)
            - [Reduzir o número de cores](#reduzir-o-número-de-cores)
            - [Número máximo de cores](#número-máximo-de-cores)
            - [Conversão automática de imagens PNG grandes](#conversão-automática-de-imagens-png-grandes)
            - [Mudar a cor de fundo predefinida](#mudar-a-cor-de-fundo-predefinida)
        - [WebP](#webp)
            - [Qualidade WebP](#qualidade-webp)
            - [WebP sem perdas](#webp-sem-perdas)
            - [Método WebP (esforço de compressão)](#método-webp-esforço-de-compressão)
            - [Codificação WebP exata (pixels transparentes)](#codificação-webp-exata-pixels-transparentes)
    * [Outras funcionalidades](#outras-funcionalidades)
    * [Múltiplas origens, diretório de saída e nomenclatura](#múltiplas-origens-diretório-de-saída-e-nomenclatura)
        - [Múltiplos caminhos e --from-list](#múltiplos-caminhos-e---from-list)
        - [Diretório de saída: -od/--output-dir e --flat](#diretório-de-saída--od--output-dir-e---flat)
        - [Nomenclatura de saída: -sn, -kn, --prefix, --suffix](#nomenclatura-de-saída--sn--kn---prefix---suffix)
        - [Agrupar os resultados: --zip](#agrupar-os-resultados---zip)
        - [Filtrar por data: --since](#filtrar-por-data---since)
        - [Conversões lossless-strict: -ls/--lossless-strict](#conversões-lossless-strict--ls--lossless-strict)
        - [Código de saída](#código-de-saída)

* **[Utilização programática (como biblioteca)](#utilização-programática-como-biblioteca)**
    * [Otimizar uma única imagem](#otimizar-uma-única-imagem)
    * [Otimizar uma pasta (em fluxo)](#otimizar-uma-pasta-em-fluxo)
    * [Otimizar uma pasta (agregado)](#otimizar-uma-pasta-agregado)
    * [Monitorizar uma pasta](#monitorizar-uma-pasta)
    * [Opções e resultados](#opções-e-resultados)
    * [Notas](#notas)

* **[Projetos relacionados](#projetos-relacionados)**
    * [Optimize Images Docker](#optimize-images-docker)
    * [Optimize Images X](#optimize-images-x)

* **[Executar os testes](#executar-os-testes)**

- **[Encontrou um bug ou tem uma sugestão?](#encontrou-um-bug-ou-tem-uma-sugestão)**

## Instalação e dependências:

Para executar esta aplicação é necessária uma instalação do Python 3.11 ou superior. Procuramos manter no mínimo as
dependências externas, de modo a manter a compatibilidade com diferentes plataformas. Neste momento, requer:

- Pillow>=13.0.0
- watchdog>=6.0.0

A forma mais simples de instalar num único passo esta aplicação, incluindo quaisquer requisitos, é através deste
comando:

```
pip3 install pillow watchdog optimize-images
```

### Escolher a versão do Python

A maior parte do trabalho é feita pelos codecs de imagem do Pillow, por isso a versão do Python pouco altera o tempo
gasto com cada imagem. O que muda é o aproveitamento de vários núcleos num lote:

- **Python *free-threaded* (3.14t, 3.15t)** processa as imagens verdadeiramente em paralelo. Testado num MacBook Pro
  M5 Pro, em comparação com a versão normal do mesmo Python: 27 fotografias (54 MB) demoraram 0,43 s em vez de 2,1 s
  (cerca de 5x mais rápido), 157 imagens pequenas para a web 0,29 s em vez de 0,69 s (cerca de 2,4x) e 36 ficheiros
  grandes de vários formatos 4,4 s em vez de 5,1 s (cerca de 1,2x). Uma imagem isolada, ou uma execução com
  `-jobs 1`, demora o mesmo tempo. O pico de memória foi 20-35 % mais alto. O ganho é maior com ficheiros JPEG,
  porque o codificador JPEG do Pillow só deixa o Python normal codificar uma imagem de cada vez.
- **O Python 3.13t** também funciona, mas o Pillow 13 não publica *wheels* para essa versão: o pip compila então
  o Pillow a partir do código-fonte (é preciso um compilador). Para *free-threaded*, prefira o Python 3.14t ou 3.15t,
  que têm *wheels* publicados.
- Se usar `--ssim-min`, confirme que o scikit-image disponibiliza *wheels* para a sua versão do Python.
- No modo de monitorização de pastas (`-wd`) em macOS, o watchdog volta a ativar o GIL nas versões *free-threaded*
  (o Python mostra um aviso sobre isso).
- **O JIT experimental** (`PYTHON_JIT=1` no Python 3.14 e 3.15) não trouxe diferença mensurável nos nossos testes,
  por isso não é necessário ativá-lo.

Para confirmar que versão está a usar, execute `optimize-images -v`: as versões *free-threaded* aparecem como
"(free-threaded)".

## Instalar a versão mais recente em desenvolvimento (possivelmente instável):

Depois de clonar este repositório, a versão atual de desenvolvimento pode ser facilmente instalada com o comando
`pip install -e`, seguido do caminho para a pasta principal do projeto (a mesma pasta que contém o ficheiro `setup.py`).
Em alternativa, poderá criar um ambiente virtual e utilizar de seguida o seguinte comando, substituindo `python3.11`
pela versão pretendida do Python 3:

```
python3.11 -m pip install git+https://github.com/victordomingos/optimize-images
```

## Como utilizar

A forma mais simples de utilização consiste na introdução de um comando simples na linha de comandos, passando o caminho
para uma imagem ou uma pasta contendo imagens como argumento.

Os argumentos opcionais `-nr` ou `--no-recursion` dizem à aplicação para não percorrer de forma recursiva todas as
subpastas (ou seja, processar imagens apenas na raiz da pasta indicada).

Por defeito, esta ferramenta aplica compressão com perdas a ficheiros JPEG utilizando um valor de qualidade variável
(entre 75 e 80), determinado de forma dinâmica para cada imagem segundo a quandidade de alteração causada nos seus
pixels, removendo seguidamente quaisquer metadados EXIF existentes. Tenta ainda otimizar as definições de cada
encodificador para a máxima redução de espaço e aplica a compressão ZLIB máxima em ficheiros PNG.

É necessário indicar explicitamente o caminho para o ficheiro de imagem original ou para a pasta que contém as imagens a
processar. Por defeito, a aplicação irá percorrer recursivamente todas as subpastas e processar quaiquer imagens
encontradas utilizando as configurações predefinidas ou as indicadas pelo utilizador, substituindo cada ficheiro
original pela sua versão processada se o seu tamanho de ficheiro for menor que o original.

Se para um determinado ficheiro não tiver sido obtida qualquer poupança de espaço, será antes mantida a versão original.

Para além das configurações predefinidas, poderá reduzir o tamanho das imagens, fazendo-as ajustarem-se à largura e/ou à
altura máxima(s) pretendida(s). Este redimensionamento de imagens é realizado como o primeiro passo no processo de
otimização de imagem.

Também poderá optar por manter os dados EXIF originais (se existirem) nos ficheiros otimizados. De notar, contudo, que
esta opção apenas se encontra disponível para ficheiros JPEG e WebP.

Nos ficheiros PNG, conseguirá alcançar uma redução mais acentuada no tamanho dos ficheiros se optar por reduzir o número
de cores utilizando uma paleta adaptativa. Tenha em consideração que ao usar esta opção a qualidade de imagem poderá ser
afetada de forma bastante notória.

Desde a versão 1.3.5, a aplicação Optimize Images oferece suporte experimental para imagens no formato MPO, as quais são
tratadas como ficheiros JPEG de imagem única (caso um ficheiro MPO contenha várias imagens, apenas a primeira será
processada).

Desde a versão 2.1.0, as imagens WebP também são otimizadas: os ficheiros WebP existentes são recodificados no próprio
local para reduzir o seu tamanho e as imagens PNG podem, opcionalmente, ser convertidas para WebP em vez de JPEG. Os
ficheiros WebP e PNG animados são deixados intactos, para evitar perder a animação.

### ADVERTÊNCIA

**Por favor, tenha em consideração que a operação deste programa é feita DE MODO DESTRUTIVO, substituindo os ficheiros
originais pelos ficheiros processados. Deverá por isso começar sempre por duplicar o ficheiro ou a pasta original antes
de usar este utilitário, de forma a poder recuperar algum ficheiro eventualmente danificado ou quaisquer imagens
resultantes que não tenham a qualidade desejada.**

### Exemplos de utilização básica

Tentar otimizar um único ficheiro:

```
optimize-images filename.jpg
```

Tentar otimizar todos os ficheiros de imagem na pasta de trabalho atual e em todas as suas subpastas:

```
optimize-images ./
```

Tentar otimizar todos os ficheiros de imagem na pasta atual, sem recursão:

```
optimize-images -nr ./
```

```
optimize-images --no-recursion ./
```

### Obter ajuda sobre como usar esta aplicação

Para consultar a lista de opções disponíveis e o seu modo de funcionamento, basta utilizar um dos seguintes comando:

```
optimize-images -h
```

```
optimize-images --help
```

### Opções independentes do formato:

#### Modo rápido:

Algumas operações poderão eventualmente ser efetuadas mais rapidamente utilizando esta opção. De um modo geral, isso
significa que os ficheiros resultantes serão um pouco maiores, para permitir em vez disso poupar alguns segundos durante
o processamento das imagens. Concretamente, nos ficheiros JPEG omite a pesquisa automática de qualidade e utiliza
um valor fixo (-q, 80 por defeito), e nos ficheiros PNG omite a reconstrução da paleta nas imagens de paleta
(indexadas). Não tem efeito em ficheiros WebP nem em conversões para outro formato.

Tentar otimizar todos os ficheiros de imagem na pasta de trabalho atual, de forma recursiva, utilizando o modo rápido:

```
optimize-images -fm ./
```

```
optimize-images --fast-mode ./
```

#### Redimensionamento de imagens:

Estas opções serão aplicadas individualmente a cada imagem a ser processada. O tamanho de qualquer imagem que tenha uma
dimensão superior ao valor correspondente especificado será reduzido, sendo esse o primeiro passo de otimização. O
redimensionamento não terá efeito se, após todo o processo de otimização, o tamanho do ficheiro resultante não for
inferior ao original. Estas opções encontram-se desativadas por defeito.

Os seguintes argumentos opcionais podem ser utilizados para limitar o tamanho final das imagens:

* Largura máxima: `-mw`
* Altura máxima: `-mh`

O tamanho da imagem será reduzido para o tamanho máximo que caiba dentro da Largura e/ou altura especificada(s). Se o
utilizador introduzir valores para ambas as dimensões, serão calculadas as proporções da imagem para cada caso e será
aplicada a que resulte num tamanho menor.

Tentar otimizar todos os ficheiros de imagem na pasta de trabalho atual, de forma recursiva, reduzindo o tamanho de cada
imagem para uma larga máxima de 1600 pixels:

```
optimize-images -mw 1600 ./
```

Tentar otimizar todos os ficheiros de imagem apenas na raiz da pasta de trabalho atual, de forma não recursiva,
reduzindo o tamanho de cada imagem para uma altura máxima de 800 pixels:

```
optimize-images -nr -mh 800 ./
```

#### Escala de cinzentos:

Converta todas as imagens processadas para escala de cinzentos com `-g` (ou `--grayscale`); aplica-se a todos os
formatos. Tal como nas outras transformações, o resultado só substitui o original quando é mais pequeno, exceto se a
comparação de tamanhos for desativada com `-nc`.

```
optimize-images -g ./
```

#### Guardar sem comparar tamanhos:

Por omissão, uma imagem processada só substitui o original quando o resultado é mais pequeno. Com `-nc` (ou
`--no-comparison`), a nova imagem é guardada mesmo que seja maior — útil, por exemplo, se preferir ter todas as imagens
com as mesmas definições de cor, tamanho ou qualidade. Aplica-se a todos os formatos e também às conversões (`-ca`,
`-cb`), que passam a manter o ficheiro convertido seja qual for o seu tamanho. O limiar SSIM (`--ssim-min`) continua a
aplicar-se.

```
optimize-images -nc -q 80 ./
```

#### Monitorizar pasta pela criação de novos ficheiros:

Utilize esta opção quando tiver uma pasta onde pretenda monitorizar o aparecimento de novos ficheiros de imagem e
processá-los logo que possível. A aplicação Optimize Images irá vigiar a pasta especificada de forma contínua e
otimizará de forma automática qualquer novo ficheiro de imagem: criado na pasta, movido de outra pasta ou colocado no
lugar com uma mudança de nome (como fazem os browsers e muitos editores, que gravam primeiro um ficheiro temporário).
Cada ficheiro é processado quando acabar de ser escrito, ou seja, quando não tiver mudado durante meio segundo. Os
ficheiros escritos pela própria otimização (o ficheiro otimizado, ou a cópia convertida com `-ca`/`-cb`) e os ficheiros
já processados que apenas mudam de nome não são processados de novo, mas um ficheiro novo com o nome de um anterior é.
Se não for possível tratar um ficheiro, o erro é mostrado e a monitorização continua com o seguinte. Se um programa
fizer uma pausa de mais de meio segundo enquanto escreve um ficheiro, este pode ser lido antes de estar completo; nesse
caso, é indicado como ignorado e não volta a ser tentado. Ao arrancar, a monitorização cria e apaga um pequeno ficheiro
temporário na pasta, para medir o relógio do sistema de ficheiros (que pode ser diferente do do computador numa pasta
partilhada em rede).

Geralmente, os ficheiros que já existam quando inicia Optimized Images com esta opção não serão processados, mas é
possível forçar esse processamento. Para tal, basta usar dois comandos consecutivos: primeiro, uma passagem normal sem o
argumento `-wd`, para processar os ficheiros existentes; depos, uma segunda chamada, desta vez já com o argumento `-wd`,
para continuar a vigiar a pasta e processar quaisquer novos ficheiros à medida que forem criados.

```
optimize-images -wd ./
```

```
optimize-images --watch-directory ./
```

Esta funcionalidade utiliza o pacote `watchdog` (uma dependência principal), fornecido por terceiros, bem como as suas
respetivas dependências, e está disponível apenas nos sistemas operativos suportados por ele. Não está disponível, por
exemplo, em iOS.

Neste momento, ao utilizar esta funcionalidade, não se encontra disponível a execução com multiprocessamento.

#### Número máximo de tarefas em simultâneo

É possível especificar o número máximo de tarefas de processamento a executar em simultâneo. 0 (o valor predefinido)
significa automático: no Linux com Python normal utiliza processos (número de CPUs + 1); no macOS e no Windows utiliza
threads (até 64 no macOS e 32 no Windows); em Python sem GIL (free-threaded) utiliza uma thread por CPU. Quando são
calculadas pontuações SSIM, o valor automático é no máximo 8. Se a máquina ficar sem memória, os ficheiros afetados
são ignorados e reportados, com a sugestão de usar um valor `-jobs` menor.

```
optimize-images -jobs 16 ./
```

#### Perfis de cor

Os ficheiros JPEG, WebP e PNG mantêm o perfil de cor ICC integrado (por exemplo, o Display P3 de muitos telemóveis e
câmaras), para que as cores tenham o mesmo aspeto após a otimização. Antes da versão 2.2.0, os ficheiros JPEG e WebP
perdiam os seus perfis, o que alterava a aparência das cores saturadas. Os perfis equivalentes a sRGB são removidos,
porque os visualizadores assumem sRGB de qualquer modo (ficheiro mais pequeno, o mesmo aspeto). Quando a imagem passa a
escala de cinzentos (-g), um perfil RGB já não se aplica e não é mantido. Isto é automático e independente de
-ke/--keep-exif (o EXIF são metadados; o perfil define as cores). A pontuação SSIM compara os valores dos pixels, pelo
que não é afetada pelos perfis.

#### Configuração de saída

Para especificar o texto a apresentar, podem ser utilizadas estas opções opcionais:

##### Modo Silencioso

Com a opção `--quiet`, não verá qualquer saída de texto, excepto as mensagens de erro e excepções que possam ocorrer
durante o processo de otimização.

```
optimize-images --quiet ./
```

##### Mostrar apenas o resumo

Ao usar esta opção, não haverá nenhuma saída durante de texto durante a otimização. Apenas será apresentado o resumo
quando terminar.

```
optimize-images --only-summary ./
```

##### Mostrar apenas o progresso

Isto apenas mostrará o progresso geral e não o resultado da optimização de cada ficheiro.

```
$ optimize-images --only-progress ./
... 
[14.0s 57.1%] ✅ 18 🔴 68, saved 44.1 MB
...
```

#### Controlo de qualidade SSIM

O índice de semelhança estrutural (SSIM) mede quão próximo do aspeto da imagem imediatamente antes da codificação final
com perdas está o resultado codificado, numa escala entre 0 e 1, em que 1 significa indistinguível. A referência é uma
cópia da imagem feita *depois* de todas as transformações, pelo que a pontuação reflete apenas a perda da codificação
final ou da conversão de formato: opções como a redução de tamanho (`-mw`/`-mh`), a redução de cores (`-rc`) e a
conversão para escala de cinzentos (`-g`) não a diminuem. Aplica-se a JPEG, WebP e à conversão de formato, e requer o
pacote opcional scikit-image (instale-o com `pip install scikit-image` ou `pip install optimize-images[ssim]`). Note
que, para ficheiros PNG que não são convertidos para outro formato, a codificação é sem perdas, pelo que a pontuação é
sempre 1.0000 e o limite nunca os pode rejeitar. Para imagens com transparência, a pontuação é calculada sobre a cor de
fundo (`-bg`/`-hbg`, branco por omissão).

Use `-ssm` ou `--ssim-min LIMITE` para manter o ficheiro original sempre que o resultado pontuar abaixo do limite (um
decimal entre 0 e 1, por exemplo 0.95). O limite é verificado *depois* da codificação: não altera nunca a qualidade
usada pelo codificador (seleção de qualidade dinâmica, um `-q` fixo ou as definições de conversão) — apenas decide se o
resultado codificado é mantido. Um resultado é mantido somente quando é ao mesmo tempo pelo menos 1% mais pequeno do que
o original (menos de 99% do seu tamanho) e com pontuação igual ou superior ao limite; com `-nc` (comparação de tamanho
desativada), aplica-se apenas o limite. Se a pontuação não puder ser calculada para um ficheiro, o original é mantido
por precaução; por isso, definir `--ssim-min 0` não desativa o controlo: os ficheiros sem pontuação continuam a ser
rejeitados. Para o desativar, omita a opção. Sem o scikit-image, esta opção interrompe a execução com uma mensagem de
erro clara.

Os intervalos recomendados diferem conforme o regime. Medido em 224 fotografias com o codificador por omissão atual
(qualidade dinâmica, ajustada para a web, tabelas JPEG padrão), as pontuações in situ variaram entre 0.929 e 1.0
(mediana 0.981): 0.90 não
rejeita nada, e os valores úteis são **0.93-0.97** — a rejeição começa acima de 0.92 e cresce depressa (0.95 rejeita
cerca de 2,2% dos ficheiros, em torno de 2,5% do total das poupanças de espaço; 0.96 cerca de 5,5%; 0.97 cerca de
17,6%). As pontuações de conversão são mais baixas: 0.95 rejeita 16,6% dos ficheiros com `-ca` e 32,3% com
`-ca -cf webp`, pelo que os valores úteis aí são **0.85-0.93**. A opção fica desativada por omissão; ative-a com
`--ssim-min` quando quiser essa garantia.

Com o valor por defeito `-jt auto`, estes valores continuam a aplicar-se. O SSIM dá à tabela do mozjpeg uma pontuação
ligeiramente mais baixa do que à tabela padrão (mediana cerca de 0.003 menor) para um resultado com um aspeto
praticamente igual, por isso um JPEG codificado com a tabela do mozjpeg que fique abaixo do limite é codificado de novo
com as tabelas padrão antes de se manter o original. Nas imagens de teste do projeto, os ficheiros JPEG otimizados no
lugar com `auto` ficaram mais pequenos no total do que com `-jt standard` em todos os limites de 0.93 a 0.97, e nenhum
ficheiro
ficou maior.

A pontuação é calculada com a função `structural_similarity` do scikit-image, que usa por omissão uma janela uniforme de
7x7, em vez da janela gaussiana do artigo original do SSIM, pelo que as pontuações podem ser ligeiramente mais altas
(cerca de 0.004) do que as de ferramentas que usam a versão gaussiana. Os limites recomendados acima foram calibrados
com esta implementação.

Calcular a pontuação é dispendioso: pode dominar o tempo de execução em pastas com imagens muito grandes, pelo que uma
execução com SSIM ativado levará muito mais tempo do que sem ele. Para resultados idênticos (saídas sem perdas), é
atribuída imediatamente uma pontuação de 1.0 sem executar a comparação, pelo que as saídas sem perdas quase não
acrescentam tempo a --ssim-min / --show-ssim. Quando as pontuações SSIM são calculadas (--ssim-min ou --show-ssim), são
processadas no máximo 8 imagens ao mesmo tempo, a menos que se indique -jobs, porque a comparação fica mais lenta
quando muitas são executadas em simultâneo.

```
optimize-images --ssim-min 0.95 ./
```

Use `--show-ssim` (ou `--no-show-ssim` para a forçar desativada) para mostrar a pontuação SSIM calculada de cada
ficheiro no relatório. A pontuação é mostrada automaticamente sempre que `--ssim-min` for usado; sem o scikit-image,
`--show-ssim` mostra um aviso uma vez e nenhuma pontuação é exibida. A `--no-show-ssim` oculta apenas as pontuações
dos ficheiros otimizados: um ficheiro rejeitado porque a sua pontuação ficou abaixo do limite continua a ser reportado
com a pontuação e o limite. Os ficheiros otimizados aparecem com a pontuação na linha de pormenores; os reportados como
ignorados mostram-na numa segunda linha apenas quando o limite os rejeitou — assinalado com o limite — para se manterem
distinguíveis dos ficheiros ignorados apenas por não serem mais pequenos (os ficheiros sem pontuação, como os WebP e
PNG animados, são reportados como ignorados).

```
optimize-images --show-ssim ./
```

### Opções específicas para cada formato:

As seguintes definições específicas para cada formato são opcionais e podem ser utilizadas simultaneamente- por exemplo
ao processar uma pasta que poderá conter imagens em mais do que um formato. As definições específicas introduzidas pelo
utilizador serão então selecionadas e aplicadas automaticamente para cada imagem.

#### JPEG:

##### Qualidade

Defina a qualidade para ficheiros JPEG (um número inteiro, entre 1 e 100), usando o argumento `-q`, seguido do valor de
qualidade a aplicar. Um valor mais baixo reduzirá tanto a qualidade de imagem como o tamanho do
ficheiro. Ao otimizar ficheiros JPEG no próprio formato, um `-q` indicado é sempre utilizado; sem ele, a qualidade é
selecionada automaticamente, exceto com `-fm` (modo rápido) e nas conversões para JPEG ou AVIF, que utilizam 80.

Tentar otimizar todos os ficheiros de imagem na pasta de trabalho atual e em todas as subpastas, aplicando uma qualidade
de 65% aos ficheiros JPEG:

```
optimize-images -q 65 ./
```

##### Manter dados EXIF

Utilize a opção `-ke` ou `--keep-exif` para manter os dados EXIF existentes em imagens JPEG e WebP (por defeito, se não
acrescentar este argumento, os dados EXIF são apagados).

Tentar otimizar todos os ficheiros de imagem na pasta de trabalho atual e em todas as suas subpastas, aplicando uma
qualidade de 65% a ficheiros JPEG e mantendo os dados EXIF originais:

```
optimize-images -q 65 -ke ./
```

##### Tabelas de quantização JPEG

Utilize a opção `-jt` ou `--jpeg-tables` para escolher as tabelas de quantização usadas para codificar ficheiros JPEG:

- `auto` (por defeito): `standard` para ficheiros JPEG que já foram gravados com as tabelas padrão com uma qualidade
  próxima da que vai ser usada (por exemplo, ficheiros já otimizados antes pelo optimize-images), e `mozjpeg3` para
  todos os outros (fotografias de câmaras e telemóveis, ficheiros de outros programas, conversões para JPEG).
- `standard`: as tabelas da norma JPEG, usadas pelo Pillow e pelo optimize-images antes da versão 2.2.0. Com este
  valor, o resultado é igual ao de antes, byte a byte.
- `mozjpeg3`: a tabela predefinida do codificador mozjpeg (índice 3 no seu `jcparam.c`), usada tanto para o brilho
  como para a cor e escalada a partir do mesmo valor de qualidade. Com o mesmo valor de qualidade, dá ficheiros mais
  pequenos.

Só muda a tabela, não o codificador: o resultado continua a ser um JPEG baseline que qualquer descodificador lê.
Aplica-se à otimização de ficheiros JPEG no lugar (qualidade automática, `-q` ou `-fm`) e às conversões para JPEG
(`-ca`, `-cb`, `-cf jpeg`); os ficheiros JPEG em CMYK não são afetados.

Porquê `auto`: voltar a codificar um JPEG com as mesmas tabelas e uma qualidade próxima quase não perde nada, enquanto
mudar de tabela o comprime uma segunda vez. Nos ficheiros JPEG já gravados com as tabelas padrão à qualidade
automática, `mozjpeg3` perdeu cerca de 7 pontos de SSIMULACRA 2 (uma medida de qualidade percetual de 0 a 100; 90
significa sem perda visível), o suficiente para se notar com ampliação; `auto` trata-os como antes. Com `--ssim-min`,
`auto` também volta a codificar
um ficheiro com as tabelas padrão quando a tabela do mozjpeg fica abaixo do limite. Medido nas imagens
de teste do projeto (80 ficheiros JPEG, 126 ficheiros PNG): com `auto`, os ficheiros JPEG ficam cerca de 12% mais
pequenos no total do que com `standard`, com uma perda mediana de 0,2 pontos de SSIMULACRA 2 (4,5 no máximo); as
conversões de PNG para JPEG ficam cerca de 3% mais pequenas, com a mesma qualidade. Com `-g` (tons de cinzento) o
ganho é maior (cerca de 16% com `mozjpeg3`), mas a perda também (SSIM mediano 0,005 mais baixo). Combine-a com
`--ssim-min` para garantir uma qualidade mínima, ou use `-jt standard` para manter o resultado anterior.

Obter exatamente o resultado das versões anteriores:

```
optimize-images -jt standard ./
```

Usar a tabela do mozjpeg em todos os ficheiros, incluindo os ficheiros JPEG já gravados com as tabelas padrão:

```
optimize-images -jt mozjpeg3 ./
```

#### PNG:

##### Redução sem perdas do tipo de cor

A optimização de PNG é sem perdas e também reduz o tipo de cor quando existe um menor com pixéis idênticos: uma
imagem RGBA totalmente opaca descarta o canal alfa (fica RGB), uma imagem em tons de cinza passa a cinzento de 8 bits
(L), e uma imagem com no máximo 256 cores distintas passa a imagem de paleta (P) com paleta exata. Todas as reduções
mantêm os pixéis idênticos — só o contentor encolhe — e nunca tornam o ficheiro maior: uma redução P/L é mantida
apenas quando supera a recodificação no mesmo modo, e a regra habitual de tamanho (pelo menos ~1% menor) aplica-se.
Imagens com informação de transparência são deixadas intocadas, e o passo cinzento → L é saltado quando o perfil ICC
de origem seria descartado para L (desviaria o tom). Acontece automaticamente em todas as execuções de PNG; não há
nada a configurar.

##### Reduzir o número de cores

Para reduzir o número de cores (PNG) usando uma paleta de cores adaptativa Com difusão, utilize o argumento opcional
`-rc`. Esta opção pode ter um grande impacto no tamanho dos ficheiros, mas por favor tenha em consideração que também
irá afetar de uma forma muito notória a qualidade de imagem, especialmente em imagens que tenham gradientes de cores
e/ou transparência. Os pixels totalmente transparentes continuam transparentes: é reservada uma entrada da paleta para
eles, que conta para o `-mc`. Os pixels meio-transparentes mantêm uma transparência aproximada.

Tentar otimizar um único ficheiro de imagem na pasta atual, aplicando uma paleta de cores adaptativa, com o número de
cores predefinido (256):

```
optimize-images -rc ./imagefile.png
```

##### Número máximo de cores

Utilize o argumento opcional `-mc` para especificar o Número máximo de cores para imagens PNG, ao utilizar a opção de
redução de cores (um número inteiro entre 1 e 256). O valor predefinido é 256. Quando utilizado em imagens com pixels
transparentes, uma entrada da paleta é reservada para pixels totalmente transparentes e conta para -mc.

Tentar otimizar um único ficheiro de imagem na pasta atual, reduzindo a paleta de cores para um valor específico:

```
optimize-images -rc -mc 128 ./imagefile.png
```

Tentar otimizar todos os ficheiros de imagem na pasta atual e em todas as suas subpastas, aplicando uma qualidade de 65%
aos ficheiros JPEG e reduzindo a paleta de cores dos ficheiros PNG para apenas 64 cores:

```
optimize-images -q 65 -rc -mc 64 ./
```

Convém notar que um número máximo de cores (`-mc`) muito baixo reduz de forma notória a qualidade das cores. Se
preferir não ter transparência nenhuma, combine esta opção com a remoção explícita de transparência (`-rt`) e com a
substituição da cor de fundo (`-bg` ou `-hbg`).

Por exemplo, para otimizar um ficheiro PNG, reduzindo a paleta para o máximo de 8 cores, removendo a transparência e
aplicando um fundo branco:

```
optimize-images -rc -mc 8 -rt -hbg ffffff ./imagefile.png
```

##### Conversão automática de imagens PNG grandes

Converter automaticamente quaisquer imagens PNG grandes que tenham um grande número de cores (presumivelmente uma
fotografia ou uma imagem semelhante a uma fotografia) para um formato mais eficiente. Utiliza um algoritmo para
determinar se a conversão vale a pena e decide automaticamente sobre isso. Use
`-cb` (ou `--convert-big`) para esta seleção automática (específica de PNG fotográficos grandes), ou `-ca` (ou
`--convert-all`) para converter todas as imagens encontradas, independentemente do formato de origem. Por defeito, os
ficheiros originais permanecem intactos e são mantidos juntamente com as imagens convertidas, nas pastas originais.

O formato de destino da conversão é JPEG por defeito. Use `-cf` (ou
`--convert-to FORMATO`) para escolher outro formato de saída. Os destinos disponíveis dependem dos codecs compilados na
build do Pillow em uso (tipicamente `jpeg`, `png`, `webp`, `avif` e `jpeg2000`); corra com `-h` para ver as opções no
seu sistema. Ao contrário do JPEG, formatos como WebP, AVIF e PNG mantêm qualquer transparência.

A conversão respeita a comparação de tamanhos tal como a otimização normal: o ficheiro convertido só é mantido quando
fica de facto pelo menos 1% mais pequeno do que o original (menos de 99% do seu tamanho), a menos que desative a
comparação com `-nc`. É isto que torna seguro pedir qualquer destino - se não poupar espaço, é simplesmente ignorado.

**IMPORTANTE: SE JÁ EXISTIR UM FICHEIRO COM O MESMO NOME E A EXTENSÃO DE DESTINO, SERÁ SUBSTITUÍDO PELO FICHEIRO
RESULTANTE DESTA CONVERSÃO.**

```
optimize-images -cb ./
```

Converter todas as imagens para WebP em vez de JPEG:

```
optimize-images -ca --convert-to webp ./
```

Para forçar o apagamento dos ficheiros PNG originais ao converter, adicione o argumento `-fd` ou `--force-delete`:

```
optimize-images -cb -fd ./
```

O `-fd` não pode ser combinado com `-od`/`--output-dir` nem com `--zip`: esses modos existem justamente para
manter os originais intocados — a combinação é recusada antes do processamento (a API recusa `force_del=True`
com `output_dir`/`zip_path` da mesma forma). O `-fd` só remove o ficheiro de origem quando o resultado fica com
outro nome (conversão); a simples optimização no local mantém o ficheiro (substituído).

Alguns modos de origem não podem ser codificados sem perdas no destino (amostras de 16/32 bits são gravadas como 8
bits por todos os destinos; CMYK só é suportado pelo JPEG). Use `-ls` (ou `--lossless-strict`) para saltar a
conversão desses ficheiros — são deixados exatamente como estão e contados no resumo final:

```
optimize-images -ca -cf webp -ls ./
```

##### Mudar a cor de fundo predefinida

Por defeito, é aplicado um fundo branco ao remover a transparência, ao converter para JPEG e ao calcular o SSIM de uma
imagem com transparência. É possível escolher uma cor de fundo diferente usando o argumento `-bg` seguido de 3 números
inteiros, separados por espaços, entre
0 e 255, para Vermelho, Verde e Azul (RGB). Por exemplo: `255 0 0` (para aplicar um vermelho vivo).

Para converter uma imagem PNG grande com alguma transparência (como, por exemplo, capturas de ecrã do macOS) aplicando
um fundo preto:

```
optimize-images -cb -bg 0 0 0 ./image.png
```

Se preferir utilizar valores hexadecinais, como os que são usados normalmente no código HTML, poderá utilizar em
alternativa o argumento `-hbg`
seguido do código da cor sem o cardinal (#). Por exemplo:
`00FF00` para uma cor verde pura e viva.

Para converter uma imagem PNG grande com alguma transparência aplicando um fundo verde puro:

```
optimize-images -cb -hbg 00FF00 ./image.png
```

#### WebP:

Os ficheiros de imagem WebP existentes são otimizados alterando os ficheiros originais, recodificando-os com as
definições abaixo. O WebP mantém a transparência (canal alfa), exceto se também pedir para a remover com `-rt`. Os
ficheiros WebP e PNG animados são detetados e deixados intactos, para evitar perder a animação.

Também pode converter imagens PNG para WebP em vez de JPEG - consulte
[Conversão automática de imagens PNG grandes](#conversão-automática-de-imagens-png-grandes).

##### Qualidade WebP

Defina a qualidade para ficheiros WebP (um número inteiro entre 1 e 100) usando o argumento `-wq`.
O valor predefinido é 80. Um valor mais baixo reduz tanto a qualidade de imagem como o tamanho do ficheiro. No modo sem
perdas (ver abaixo), este valor controla antes o esforço de compressão.

Tentar otimizar todos os ficheiros WebP na pasta atual com uma qualidade de 75:

```
optimize-images -wq 75 ./
```

##### WebP sem perdas

Utilize o argumento `-wl` ou `--webp-lossless` para codificar imagens WebP em modo sem perdas. Isto preserva exatamente
todos os pixels, mas para imagens fotográficas resulta normalmente em ficheiros muito maiores do que o modo com perdas.

```
optimize-images -wl ./
```

##### Método WebP (esforço de compressão)

Utilize o argumento `-wm` para definir o método de compressão WebP, um número inteiro entre 0 e 6, em que 6 é o mais
lento mas costuma dar a melhor compressão. O valor predefinido é 6.

```
optimize-images -wm 4 ./
```

##### Codificação WebP exata (pixels transparentes)

Utilize o argumento `-we` ou `--webp-exact` para preservar as cores RGB exatas dos pixels totalmente transparentes ao codificar WebP (a opção `exact` do Pillow). Por omissão, o encoder substitui essas cores por uma que comprime melhor; com esta opção são mantidas tal e qual, o que importa para cópias exatas ao pixel de imagens com transparência. Os ficheiros com muitos pixels transparentes podem ficar ligeiramente maiores.

```
optimize-images -we ./
```

### Outras funcionalidades

Consultar o número da versão instalada deste programa:

```
optimize-images -v
```

```
optimize-images --version
```

Consultar a lista das extensões usuais dos vários formatos de imagem atualmente suportados (note, por favor, que as
imagens que não tenham no nome de ficheiro a extensão correta correspondente ao seu formato serão ignoradas):

```
optimize-images -s
```

```
optimize-images --supported
```

Para inspecionar uma única imagem e imprimir os seus metadados — formato, modo, dimensões, transparência, tamanho da
paleta, indicadores progressivo/entrelaçado, número de fotogramas, DPI, perfil ICC e EXIF — use a opção `-i`/`--info`:

```
optimize-images -i foto.jpg
```

```
optimize-images --info foto.jpg
```

A opção `-i` tem de ser usada sozinha, apenas com o caminho da imagem: combinada com qualquer outra opção, termina
com uma mensagem e não inspeciona nada.

### Múltiplas origens, diretório de saída e nomenclatura

Desde a versão 2.3.0, uma única execução pode aceitar mais do que uma origem, escrever os resultados num diretório
separado com nomes controlados e agrupar tudo num arquivo ZIP.

#### Múltiplos caminhos e --from-list

Podem ser dados mais do que um caminho na linha de comandos; as origens são processadas pela ordem dada (ficheiros
ordenados dentro de cada origem):

```
optimize-images ./caixa-1 ./caixa-2 foto.png
```

Em alternativa, a lista de caminhos pode ser lida de um ficheiro de texto — um caminho por linha, linhas em branco
são ignoradas:

```
optimize-images --from-list caminhos.txt
```

Os caminhos listados no ficheiro que não existirem são assinalados e ignorados; o resto da lista é processado na
mesma execução, e as entradas em falta são contadas no resumo final ("Not found: N ficheiro(s)."). Uma execução que
tenha de ignorar essas entradas termina com o código 1 (ver [Código de saída](#c%C3%B3digo-de-sa%C3%ADda)). O
ficheiro de lista é lido como UTF-8 com suporte de BOM, pelo que uma lista gravada pelo PowerShell 5.1 ou pelo
Notepad funciona como está.

Uma linha pode levar um nome alternativo de resultado após um carácter TAB (`caminho<TAB>nome`): o nome substitui o
radical do ficheiro para todas as opções de nomenclatura (a extensão escrita no nome é ignorada — a extensão do
resultado segue as regras normais). `-sn` continua a vencer o nome do TAB (é o número que é o nome nesse caso).

#### Diretório de saída: -od/--output-dir e --flat

Por omissão, os ficheiros processados substituem os originais no local. Com `-od`/`--output-dir`, os resultados são
escritos noutro diretório, espelhando-lhe a estrutura de subdiretórios das origens — os originais ficam intocados:

```
optimize-images ./caixa -od ./feito
```

A regra "apenas quando menor" mantém-se: os originais que não puderem ser superados não são copiados para o diretório
de saída — a não ser que se use `--full-set`. Use `--flat` para escrever tudo diretamente no diretório de
saída, sem espelhar a estrutura de subdiretórios; os ficheiros com o mesmo nome vindos de origens diferentes são
então distinguidos automaticamente (`nome_2.png`, `nome_3.png`, ... pela ordem de descoberta). As opções de
nomenclatura abaixo exigem uma pasta de saída: `-od`, ou o arquivo `--zip` a servir de pasta.

Com `--full-set`, o diretório de saída contém o conjunto completo: todos os ficheiros que não foram
substituídos pela otimização (não menores que o original, animados ou ilegíveis) são copiados para ele
tal como estão, com o nome que as opções de nomenclatura lhes deram (o ficheiro copiado mantém a extensão
da origem, já que os seus bytes não mudam). As cópias são reportadas como qualquer ficheiro escrito, pelo
que `--zip` também as recolhe. `--full-set` também funciona com `--zip` sozinho (sem `-od`): o arquivo contém
o conjunto completo e os originais nunca são alterados.

#### Nomenclatura de saída: -sn, -kn, --prefix, --suffix

Com `-od`, os nomes dos ficheiros de resultado podem ser controlados:

* `-sn`/`--sequential-names` dá a cada ficheiro um número sequencial (`0001.png`, `0002.jpg`, ...), pela ordem em
  que os ficheiros são descobertos. A largura do número acompanha o número total de ficheiros encontrados.
* `-kn`/`--keep-numbers` dá a cada ficheiro o nome a partir dos grupos de dígitos que contém: p. ex.
  `Screenshot 2026-12-07 154332.png` passa a `20261207154332.png`. Um grupo de dígitos é uma sequência máxima de
  dígitos; pontos e dois-pontos entre dígitos são tratados como separadores de hora e colados no grupo (p. ex.
  `Captura de ecrã 2026-12-07, às 22.58.37.png` → `20261207225837.png`). Use `-kn=all` (o predefinido) para
  concatenar todos os grupos, ou `-kn=first`/`-kn=last` para manter apenas um; os ficheiros sem dígitos mantém o
  nome. Use a forma `-kn=VALOR`: com espaço, `-kn` engoliria o argumento seguinte.
* `--prefix`/`--suffix` prepend/append texto ao nome de todos os ficheiros de resultado (o radical, antes da
  extensão), em todos os modos de nomenclatura.

`-sn` e `-kn` são mutuamente exclusivas. A extensão de cada ficheiro de resultado segue o formato do resultado (um
ficheiro convertido para WebP recebe `.webp`, etc.), e a sua caixa segue o nome: um nome que reutiliza o nome de
origem mantém a caixa original da extensão; um nome criado de raiz (`-sn`, `-kn`, `--prefix`/`--suffix`) usa a
extensão em minúsculas.

#### Agrupar os resultados: --zip

Depois de a execução terminar, `--zip` escreve todos os ficheiros que foram gravados num único arquivo ZIP (armazenado,
sem compressão):

```
optimize-images ./caixa -od ./feito --zip agrupado.zip
```

Os originais nunca são alterados: com `-od` os resultados vão para o diretório de saída e o arquivo espelha a
sua organização; sem `-od` vão diretamente para o arquivo — os resultados codificados são recolhidos em memória e
escritos no arquivo à medida que cada ficheiro termina, pelo que não são criados intermediários por ficheiro e a
memória fica limitada ao número de trabalhadores (`-j`). Os nomes das entradas seguem as opções de nomenclatura e,
quando `-od`
é dado, espelham a sua organização (relativos ao diretório de saída). A extensão de cada entrada segue os bytes que
entrou de facto: um original mantido tal como está (por exemplo, por `-ls`) mantém a extensão de origem. `--flat`,
`-sn`, `-kn`, `--prefix` e
`--suffix` também funcionam com `--zip` sozinho, dando nome às entradas com as mesmas regras (incluindo a
desambiguação de colisões). O arquivo é escrito de forma atómica e é ignorado, com um aviso, quando nada foi
gravado. Um arquivo existente nunca é sobrescrito: se o ficheiro de destino já existir, a execução é recusada
antes de começar — escolha um nome de ficheiro diferente, remova o arquivo existente, ou use `--overwrite` para o
substituir.

#### Filtrar por data: --since

`--since` processa apenas os ficheiros cuja hora de última modificação seja posterior ao instante dado. O valor é
ISO 8601 — `AAAA-MM-DD` ou `AAAA-MM-DDTHH:MM[:SS]`, em hora local:

```
optimize-images ./capturas --since 2026-12-01
```

Útil para pastas de capturas de ecrã: só as capturas tiradas desde um certo momento são otimizadas. O filtro aplica-se
aos ficheiros descobertos e aos dados explicitamente na linha de comandos. Apenas em execuções de lote — o modo de
monitorização já processa apenas os ficheiros que chegam enquanto corre.

#### Conversões lossless-strict: -ls/--lossless-strict

Com `-ca`/`-cb`, a conversão volta a codificar cada origem no formato de destino. Alguns modos de origem não podem
ser codificados sem perdas na maioria dos destinos: amostras de 16/32 bits são gravadas como 8 bits por todos os
destinos do registo, e CMYK só é suportado pelo JPEG. `-ls`/`--lossless-strict` salta a conversão desses ficheiros —
são deixados exatamente como estão e contados no resumo final ("Kept lossless-strict: N ficheiro(s)."):

```
optimize-images ./caixa -ca -cf webp -ls
```

Note que isto não torna a otimização no local lossless: `-ls` só protege o passo de *conversão*.

#### Código de saída

Uma execução bem-sucedida termina com o código 0. Uma execução termina com o código 1 quando não conseguiu processar
tudo o que lhe foi pedido: entradas de `--from-list` cujo caminho não existe, ou ficheiros ignorados por falta de
memória / por serem demasiado grandes. Um erro de argumentos termina com o código 2. Escreva os seus scripts em
consequência: uma saída não zero não significa que nada tenha sido processado, apenas que alguns ficheiros ficaram
de trás.

### Utilização programática (como biblioteca)

Desde a versão 2.0.0, o pacote disponibiliza uma API estável, sem interface gráfica, no módulo `optimize_images.api`,
para integrar a lógica de otimização nas suas próprias aplicações. Dê-lhe preferência em relação aos módulos de mais
baixo nível, que são internos e podem mudar sem aviso.

#### Otimizar uma única imagem

```python
from optimize_images.api import optimize_single_image

result = optimize_single_image("photo.jpg", quality=70, max_w=1920)
print(result.was_optimized, result.orig_size, result.final_size)
```

As opções são apenas por palavra-chave: `quality`, `max_w`, `max_h`, `reduce_colors`, `max_colors`,
`remove_transparency`, `bg_color`, `grayscale`, `keep_exif`, `convert_all`, `conv_big`, `force_del`, `fast_mode`,
`ignore_size_comparison`, `convert_to`, `webp_quality`, `webp_lossless`, `webp_method`, `webp_exact`, `ssim_min`, `show_ssim`,
`jpeg_tables`. O
formato de destino da conversão é definido por `convert_to` (`'jpeg'` por defeito, ou `'webp'`); a codificação WebP é
ajustada com `webp_quality`, `webp_lossless`, `webp_method` e `webp_exact`. O `ssim_min` mantém o ficheiro original quando o resultado
pontua abaixo do mínimo de semelhança estrutural, e o `show_ssim` pede a pontuação calculada no resultado; ambos
dependem do pacote opcional scikit-image. Quando apenas `ssim_min` é dado (`show_ssim` é `False`), os resultados
rejeitados por não serem pelo menos 1% menores não são pontuados (`ssim` é `None`), e `show_ssim`
devolve sempre a pontuação.

#### Otimizar uma imagem em memória (bytes a entrar, bytes a sair)

Quando as imagens estão guardadas como dados binários em vez de ficheiros — por exemplo num sistema de gestão de
conteúdos, num object store ou numa base de dados — e não há um caminho de ficheiro disponível, use
`optimize_image_data`. Recebe os bytes da imagem e devolve os bytes otimizados juntamente com um objeto de resultado:

```python
from optimize_images.api import optimize_image_data

optimized, result = optimize_image_data(original_bytes, quality=70, max_w=1920)
if result.was_optimized:
    store(optimized)  # imagem mais pequena; caso contrário, `optimized` é a original
```

Mantém o formato original e aceita as mesmas opções de processamento que o
`optimize_single_image`, exceto as específicas de ficheiro/conversão: `quality`,
`max_w`, `max_h`, `reduce_colors`, `max_colors`, `remove_transparency`,
`bg_color`, `grayscale`, `keep_exif`, `fast_mode`, `ignore_size_comparison`,
`webp_quality`, `webp_lossless`, `webp_method`, `webp_exact`, `ssim_min`, `show_ssim`, `jpeg_tables`, e ainda um `name` opcional que é
devolvido no
resultado. Quando otimizar não compensa (e a comparação de tamanho não foi desativada), os bytes originais são
devolvidos inalterados. Se faltar memória (MemoryError), os bytes originais são também devolvidos e `result.error` é
`"out_of_memory"`. A conversão de formato não é suportada por este ponto de entrada.

#### Converter uma imagem em memória (bytes a entrar, bytes a sair)

O equivalente em memória da conversão de formato, para os mesmos casos de quem só tem dados binários. A
`convert_image_data` converte os bytes para outro formato e devolve os bytes convertidos mais o formato resultante:

```python
from optimize_images.api import convert_image_data

webp_bytes, result = convert_image_data(png_bytes, to="webp", webp_quality=80)
if result.was_optimized:
    store(webp_bytes, content_type="image/" + result.result_format.lower())
```

`to` é o formato de destino (`'jpeg'`, `'png'`, `'webp'`, e `'avif'` ou
`'jpeg2000'` quando o Pillow os suportar), validado contra os codecs realmente disponíveis. Verifique sempre
`resultado.result_format` para saber o formato dos bytes devolvidos: quando converter não reduz o tamanho (e a
comparação não foi desativada), são devolvidos os bytes e o formato **originais** inalterados; converter para o próprio
formato da origem otimiza-a no lugar; e fontes multi-fotograma (animações) são devolvidas inalteradas. Aceita as opções
comuns
`quality`, `max_w`, `max_h`, `remove_transparency`, `bg_color`, `grayscale`,
`keep_exif`, `ignore_size_comparison`, `webp_quality`, `webp_lossless`,
`webp_method`, `webp_exact`, `ssim_min`, `show_ssim`, `jpeg_tables`, e um `name` opcional. Se faltar memória (MemoryError), os bytes
originais são
também devolvidos e `result.error` é `"out_of_memory"`.

#### Otimizar uma pasta (em fluxo)

Devolve cada resultado à medida que é processado — ideal para indicar o progresso:

```python
from optimize_images.api import PublicBatchOptions, optimize_as_batch_stream

options = PublicBatchOptions(src_path="./images", quality=75, jobs=4)
for r in optimize_as_batch_stream(options):
    print(r.img, "poupou", r.orig_size - r.final_size, "bytes")
```

Parar antes do fim (`break`, uma exceção ou Ctrl-C) cancela os ficheiros que ainda não começaram;
os que já estão a ser processados são concluídos primeiro, para que nenhuma imagem fique escrita a meio.

#### Otimizar uma pasta (agregado)

Bloqueia e devolve os totais:

```python
from optimize_images.api import PublicBatchOptions, optimize_as_batch

summary = optimize_as_batch(PublicBatchOptions(src_path="./images"))
print(summary.optimized_files, "de", summary.found_files,
      "-", summary.total_bytes_saved, "bytes poupados")
```

#### Monitorizar uma pasta

```python
import threading
from optimize_images.api import PublicBatchOptions, watch_directory

stop = threading.Event()
options = PublicBatchOptions(src_path="./incoming", quality=80)
watch_directory(options, lambda r: print("otimizada:", r.img), stop)
# chamar stop.set() a partir de outra thread para terminar a monitorização
```

#### Inspecionar os metadados de uma imagem

`inspect_image(caminho)` devolve um objeto `ImageMetadata` com as propriedades intrínsecas da imagem e o respetivo EXIF
agrupado por secção de IFD (`image`,
`camera`, `gps`), com valores crus. `format_exif(metadata.exif)` é um ajudante opcional que converte esses valores crus
em texto pronto a mostrar, usando a semântica padronizada do EXIF (unidades como `f/1.8` e `50 mm`, enumerados como
`Orientation` e coordenadas de GPS combinadas).

```python
from optimize_images.api import inspect_image, format_exif

meta = inspect_image("photo.jpg")
print(meta.image_format, meta.width, meta.height, meta.has_alpha)

for section, tags in format_exif(meta.exif).items():
    print(section)
    for name, value in tags.items():
        print(f"  {name}: {value}")
```

#### Opções e resultados

`PublicBatchOptions` reúne todas as definições; apenas `src_path` é obrigatório (as predefinições incluem
`recursive=True`, `jobs=0`, que significa deteção automática, e `jpeg_tables='auto'`). A qualidade predefine para
`None`, o que significa
que a qualidade é escolhida automaticamente. Cada imagem otimizada é reportada através de um
`PublicTaskResult` com: `img`, `orig_format`/`result_format`, `orig_mode`/`result_mode`, `orig_colors`/`final_colors`,
`orig_size`/`final_size` (em bytes), `ssim` (a pontuação de semelhança estrutural, ou None quando não foi
calculada — quando apenas `ssim_min` foi dado e o ficheiro foi rejeitado pela verificação de tamanho, quando o
scikit-image está em falta e `show_ssim` foi pedido, ou quando a pontuação não foi solicitada), `error` (None,
`"out_of_memory"` quando faltou memória, ou `"image_too_large"` quando a imagem excede o limite de pixels do Pillow),
e os indicadores `was_optimized`, `was_downsized`, `had_exif`, `has_exif`, `lossless_strict` (True quando
`-ls`/`lossless_strict` deixou o ficheiro intocado), além de `written_path` (para onde o resultado foi escrito; None
quando nada foi escrito — no modo arquivo-em-memória os bytes de um resultado otimizado vivem no arquivo, não no
disco) e `zip_name` (o nome da entrada no arquivo; None quando a execução não tem arquivo ou quando o `-od` decide
a organização). A função `optimize_as_batch` devolve um
`PublicBatchResult` com a lista de ficheiros, além das contagens agregadas, do tamanho total, dos bytes poupados e do
tempo decorrido.

Quando `PublicBatchOptions.zip_path` está definido, `optimize_as_batch` escreve o arquivo ZIP (stored, sem
compressão) ele próprio. A execução é não destrutiva, tal como no `--zip` da CLI: sem `output_dir` os resultados
codificados vão diretamente para o arquivo — recolhidos em memória e escritos à medida que cada ficheiro termina,
sem intermediários por ficheiro e com a memória limitada ao número de trabalhadores — pelo que os originais nunca
são tocados e os nomes das entradas seguem as opções de nomenclatura; com ele, o arquivo espelha esse layout. O
`force_del=True` combinado com `output_dir` ou `zip_path` é recusado (`ValueError`), por espelho da proteção do
`-fd` na CLI; mantém a semântica de move para as execuções no local. O
caminho do arquivo aparece em `PublicBatchResult.zip_path` (None quando nada foi escrito, pelo que o arquivo é
ignorado, tal como no `--zip` da CLI). `optimize_as_batch_stream` continua a fazer streaming: processa os ficheiros
no local (usar `output_dir` para escolher onde vão parar), entrega os `zip_name` por resultado e deixa o
arquivamento a quem chama — exceto no modo arquivo-em-memória (`zip_path` definido, sem `output_dir`), em que é o
próprio fluxo a escrever o arquivo de forma incremental.

#### Notas

- O número de processos de trabalho é determinado automaticamente a partir da plataforma (CPU), exceto se definir
  `options.jobs` com um valor diferente de zero.
- `watch_directory` escreve uma legenda e um cabeçalho na saída padrão e utiliza o pacote `watchdog` (uma
  dependência principal); se este estiver em falta, é lançada a exceção `ImportError`. O `on_result` é chamado a
  partir da thread do watchdog, um ficheiro de cada vez. Uma exceção lançada ao tratar um ficheiro, incluindo uma
  lançada pelo `on_result`, é escrita no erro padrão com o respetivo traceback e a monitorização continua (tal como
  faz o `concurrent.futures` com um done-callback que falha). Se o próprio mecanismo de monitorização parar
  inesperadamente, `watch_directory` lança `optimize_images.exceptions.OIWatchStoppedError` (uma `RuntimeError`).
  Ao arrancar, cria e apaga um pequeno ficheiro temporário (`.~temp~clock-…`) na pasta, para medir o relógio do
  sistema de ficheiros.
- O SSIM só está disponível quando o pacote opcional scikit-image está instalado (ou com o extra `[ssim]`): o
  `ssim_min` lança `optimize_images.exceptions.OISSIMNotAvailableError` quando ele falta, enquanto o `show_ssim` produz
  simplesmente pontuações `None`; a CLI mostra um aviso uma vez quando `--show-ssim` foi pedido sem ele. Um `ssim_min`
  fora do intervalo 0.0-1.0 (incluindo NaN) lança `ValueError`.
- As funções `optimize_as_batch`, `optimize_as_batch_stream` e
  `optimize_single_image` lançam
  `optimize_images.exceptions.OIImagesNotFoundError` quando um caminho não corresponde a nenhuma imagem;
  `watch_directory` lança a mesma exceção quando o caminho não é uma pasta existente.

### Projetos relacionados

#### [Optimize Images Docker](https://github.com/varnav/optimize-images-docker)

Uma implementação de Optimize Images para docker, da autoria de terceiros. Inclui algumas otimizações interessantes,
como por exemplo o uso de uma versão recente da biblioteca [mozjpeg](https://github.com/mozilla/mozjpeg) ou uma versão
do Pillow compilada com a [libimagequant](https://github.com/ImageOptim/libimagequant), o que deve resultar numa
compressão ainda mais rápida e mais eficiente.

#### [Optimize Images X](https://github.com/victordomingos/optimize-images-x)

Aplicação com interface de utilizador em modo gráfico que disponibiliza todo o potencial de Optimize Images. Tal como a
versão original para linha de comandos, pode processar um ficheiro ou uma pasta de ficheiros de imagens, com opção de
incluir ou não de forma recursiva as suas subpastas. As tarefas de processamento são automaticamente distribuidas pelos
núcleos do processador. Inclui ainda a funcionalidade "watch folder", que permite monitorizar uma pasta quanto à criação
de novos ficheiros, processando-os de imediato.

## Executar os testes

Os testes usam o pytest. A partir de uma cópia do repositório, num ambiente virtual:

```
python -m pip install -r requirements-dev.txt
python -m pytest
```

Execute os comandos na raiz do repositório (o `pytest.ini` indica ao pytest a pasta `tests` e o código-fonte), pelo que
não é necessário instalar o pacote com `pip install -e .`. O `requirements-dev.txt` inclui o scikit-image; sem ele, os
testes de SSIM são ignorados. Se algum pacote ainda não tiver *wheel* para a sua versão do Python, instale os restantes
requisitos um a um, ou deixe o `scripts/test_matrix.py --install` fazê-lo. Variantes úteis:

```
python -m pytest -m "not slow"             # ignora as matrizes longas de regressão do SSIM
python -m pytest tests/test_webp.py        # um único ficheiro
python -m pytest --cov=optimize_images     # com relatório de cobertura
```

Para testar todas as versões de Python suportadas, com e sem *free-threading*, use o `scripts/test_matrix.py`. Este
executa os testes num ambiente virtual por versão, guardado na raiz do repositório e com o nome da versão (`venv311`,
`venv312`, `venv313`, `venv314t`, ... `venv315t`, em que `t` indica a versão *free-threaded*), e mostra uma tabela com
os resultados (o 3.13t fica de fora porque o Pillow 13 não publica *wheels* para essa versão):

```
python scripts/test_matrix.py --create              # cria os ambientes em falta e testa todos
python scripts/test_matrix.py                       # testa os ambientes existentes
python scripts/test_matrix.py --install             # atualiza antes os requisitos
python scripts/test_matrix.py --only 3.14t,3.13 --fast
python scripts/test_matrix.py -- -k watch           # os argumentos depois de -- vão para o pytest
```

O `--create` precisa dos interpretadores correspondentes no `PATH` (`python3.11`, ..., `python3.14t`, ...; se houver
vários, é usada a versão mais recente; no Windows, crie os ambientes à mão com o lançador `py`); o `--recreate` volta a
criar os ambientes selecionados, por exemplo depois de uma nova versão do Python. O `--install` e o `--create` instalam
os requisitos um a um e preferem pacotes já compilados (*wheels*), pelo que um pacote que ainda não tenha *wheel* para
uma nova versão do Python (por exemplo, o scikit-image no 3.15) apenas faz ignorar os respetivos testes, o que fica
indicado na tabela. O `--jobs` define quantos ambientes são testados ao mesmo tempo. A entrada `3.11-min` (`venv311min`)
instala as versões mais antigas suportadas de todas as dependências, a partir do `requirements-min.txt` (Pillow 13.0.0,
scikit-image 0.24.0, ...). Os testes tratam qualquer `DeprecationWarning` como erro, para que código que deixaria de
funcionar na próxima versão do Pillow ou do Python falhe logo. O script usa apenas a biblioteca padrão. As imagens de
teste em `tests/test-images/` nunca devem ser alteradas: os testes trabalham sobre cópias.

## Encontrou um *bug* ou tem uma sugestão?

Por favor avise-nos, abrindo um novo *issue* ou *pull request*.