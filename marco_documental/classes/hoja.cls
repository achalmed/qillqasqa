%% =====================================================================
%%  classes/hoja.cls  --  HOJA del despacho (texto libre)
%% ---------------------------------------------------------------------
%%  Clase delgada (2026-11-19, Edison: «modo Word, sin formularios, para
%%  que el usuario tome sus apuntes, sus notas, genere oralizaciones…; no
%%  tiene nada de tramite documentario ni firma»): el papel del despacho
%%  -- membrete, pie institucional, marca de agua y folio -- y el texto tal
%%  como se escribio. Sin numero, sin destinatario, sin asunto, sin firma
%%  ni sello. La usa el modulo «Hojas» de Qillqa (qillqasqa/servicios/hojas.py).
%%
%%  Uso:  \documentclass{hoja}
%% =====================================================================
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{hoja}[2026/11/19 v1.0 MDD hoja del despacho: texto libre]

\DeclareOption*{\PassOptionsToClass{\CurrentOption}{despacho}}
\ProcessOptions\relax
\LoadClass{despacho}

% --- Defaults (sobrescribibles) ---------------------------------------
\setmeta{tipodoc}{Hoja}
\setmeta{anio}{\the\year}
\usarestructura{hoja}

%% --- El PAPEL, elegido en cada hoja (2026-12-07) -----------------------
%%  Qillqa escribe \setmeta{papel}{...} en metadata.tex y la clase lo aplica
%%  al empezar el documento (el documento solo rellena datos):
%%    camara   (por omision) el papel del proyecto de ley: escudo + «Camara
%%             de Diputados», banda con el nombre, los dos lemas y el pie
%%             del Congreso con su franja. Edison, 2026-12-07: «debe ser
%%             este encabezado», comparando la hoja con el PL-2026-002.
%%    congreso el membrete del Congreso con los datos del despacho al pie
%%             (correo, celular): el papel que la hoja tuvo hasta ese dia.
%%    blanco   sin membrete, sin pie y sin marca de agua; solo el folio.
%%    memoria  el de la ayuda memoria: cabecera corrida y pie del despacho.
%%  Un valor desconocido cae en camara.
\setmeta{papel}{camara}
\newcommand{\hoja@papel@camara}{\usarmembrete{camara}\usarpiecongreso}
\newcommand{\hoja@papel@congreso}{\usarmembrete{congreso}}
\newcommand{\hoja@papel@blanco}{\sinmembrete\solofoliopie\sinmarcaagua}

%% --- memoria: el papel de la AYUDA MEMORIA (2026-12-07) ----------------
%%  Edison, con la ayuda memoria de los PL 520, 608, 929 y 933 como modelo:
%%  sin membrete ni marca de agua; arriba, el nombre de la hoja y el folio
%%  sobre una linea fina (cabecera corrida); abajo, una linea fina y
%%  «Despacho del diputado ...» (\meta{piedespacho}, que Qillqa arma del
%%  perfil). Margenes de lectura (2.2 cm) y el cuerpo en EB Garamond si
%%  esta instalada (si no, la serif del marco). Los titulos, por nivel:
%%  ver \hojaencabezado mas abajo.
\definecolor{hojagris}{HTML}{6E6E73}
\definecolor{hojafilete}{HTML}{E5E5EA}
\fancypagestyle{hojamemoria}{%
  \fancyhf{}%
  \renewcommand{\headrulewidth}{0pt}%
  \renewcommand{\footrulewidth}{0pt}%
  \fancyhead[C]{\begin{minipage}[b]{\textwidth}%
    {\fuentedatos\fontsize{8.5}{10}\selectfont\color{hojagris}%
      \ifmetadef{sumilla}{\meta{sumilla}}{}\hfill\thepage}\par\vspace{6pt}%
    {\color{hojafilete}\rule{\textwidth}{0.5pt}}\end{minipage}}%
  \fancyfoot[C]{\begin{minipage}[t]{\textwidth}%
    {\color{hojafilete}\rule{\textwidth}{0.5pt}}\par\vspace{3pt}%
    {\fuentedatos\fontsize{7.5}{9}\selectfont\color{hojagris}%
      \ifmetadef{piedespacho}{\meta{piedespacho}}{}}\end{minipage}}%
}
\newcommand{\hoja@papel@memoria}{%
  \sinmarcaagua
  \newgeometry{a4paper, includehead, top=1.25cm, headheight=0.75cm, headsep=0.9cm,
    left=2.2cm, right=2.2cm, bottom=2.3cm, footskip=1.25cm}%
  \pagestyle{hojamemoria}%
  \IfFontExistsTF{EB Garamond}{\setmainfont{EB Garamond}[Ligatures=TeX]\normalfont}{}%
  \let\hojaencabezado\hoja@encabezado@memoria}
\AtBeginDocument{%
  \ifcsname hoja@papel@\csname despacho@meta@papel\endcsname\endcsname
    \csname hoja@papel@\csname despacho@meta@papel\endcsname\endcsname
  \else
    \hoja@papel@camara
  \fi}
\confolio

%% --- Modo Word: el texto tal como se escribio -------------------------
%% La sangria de primera linea de 1.27 cm es el default del OFICIO
%% (core/config/espaciado.tex) y la hoja la heredaba, aunque su editor no
%% la muestre: el parrafo salia sangrado en el PDF y al margen en pantalla.
%% El editor de «Hojas» ya tiene su propio control de sangria, explicito y
%% por parrafo (atributos `sangria` y `sangriaTipo`, serializador.py), asi
%% que aqui no debe haber ninguna automatica. El aire entre parrafos sube
%% de 4pt a 6pt porque ya no los separa la sangria.
%% (2026-12-07, Edison sobre la hoja del texto sustitutorio: el parrafo de
%% SUSTENTACION salia desplazado y el Word de origen no lo desplaza.)
\setsangriaparrafo{0pt}
\setespacioparrafos{6pt}

%% --- Los TITULOS de la hoja por nivel (2026-12-07) ----------------------
%%  El serializador escribe \hojaencabezado{nivel}{texto}. El 2 es el que
%%  crea la barra del editor y sale como siempre: en negrita. El 1, el 3, el
%%  4 y el 5 los traen los formatos (la ayuda memoria): titulo, subtitulo,
%%  antetitulo y la linea de la fecha, centrados. En el papel «memoria»
%%  tienen el aspecto del modelo (\hoja@encabezado@memoria).
%% Una seccion nunca queda sola al pie de la pagina: pide el sitio de unas
%% lineas de lo que sigue (la ayuda memoria dejaba su titulo huerfano). No
%% es \needspace: su \penalty-100 es un buen corte para TeX, y con un cuadro
%% o una figura que no caben despues, la pagina se cortaba ahi aunque
%% sobrara media hoja. \penalty\z@ solo pone al dia \pagetotal.
\newcommand{\hoja@sitio}[1]{\par\penalty\z@\begingroup
  \setlength{\dimen@}{#1}\dimen@ii\pagegoal\advance\dimen@ii-\pagetotal
  \ifdim\dimen@>\dimen@ii\ifdim\dimen@ii>\z@\vfil\fi\penalty-\@M\fi
  \endgroup}
\newcommand{\hoja@encabezado}[2]{%
  \ifcase#1\relax\textbf{#2}%
  \or{\centering\fontsize{16}{19}\selectfont\bfseries #2\par}%
  \or\textbf{#2}%
  \or{\centering\itshape #2\par}%
  \or{\centering\fuentedatos\small\MakeUppercase{#2}\par}%
  \or{\centering\fuentedatos\footnotesize #2\par}%
  \else\textbf{#2}\fi}
\newcommand{\hoja@encabezado@memoria}[2]{%
  \ifcase#1\relax\textbf{#2}%
  \or % 1: el titulo, con un filete en tinta encima
    {\centering\vspace{6pt}{\color{tinta}\rule{2.3cm}{0.8pt}}\par\vspace{7pt}%
     {\fontsize{22}{26}\selectfont\bfseries #2\par}}%
  \or % 2: la seccion, en la letra de los datos
    \hoja@sitio{8\baselineskip}\vspace{8pt}{\fuentedatos\fontsize{12}{15}\selectfont\bfseries\color{tinta}#2\par}\nopagebreak\vspace{1pt}%
  \or % 3: el subtitulo, gris
    {\centering\fuentedatos\fontsize{11.5}{14}\selectfont\color{hojagris}#2\par}%
  \or % 4: el antetitulo, en versales espaciadas
    {\centering\fuentedatos\fontsize{8.5}{11}\selectfont\color{hojagris}\addfontfeature{LetterSpace=3}\MakeUppercase{#2}\par}%
  \or % 5: la fecha, bajo un filete corto
    {\centering\vspace{4pt}{\color{hojagris}\rule{1.7cm}{0.4pt}}\par\vspace{6pt}%
     {\fuentedatos\fontsize{9}{11}\selectfont\color{hojagris}#2\par}\vspace{10pt}}%
  \else\textbf{#2}\fi}
\newcommand{\hojaencabezado}{\hoja@encabezado}

\endinput
