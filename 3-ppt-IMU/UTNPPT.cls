%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% UTNPPT.cls versión 1.0
% Clase Beamer para presentaciones - UTN FRA / Ingeniería Electrónica
% Replicada a partir de main-ppt.tex (formato 16:9, tema Madrid/whale)
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{UTNPPT}[2026/11/29 Clase de presentaciones UTN FRA v1.0]

% Permite pasar opciones adicionales a beamer (ej. handout, draft)
\DeclareOption*{\PassOptionsToClass{\CurrentOption}{beamer}}
\ProcessOptions\relax

\LoadClass[aspectratio=169,11pt]{beamer}

% ---------- Paquetes base ----------
\RequirePackage[utf8]{inputenc}
\RequirePackage[T1]{fontenc}
\RequirePackage[spanish,es-nodecimaldot,es-noquoting]{babel}
\RequirePackage{lmodern}
\RequirePackage{graphicx}
\RequirePackage{booktabs}
\RequirePackage{tikz}
\usetikzlibrary{babel,arrows.meta,positioning,shapes.geometric,calc,fit,backgrounds}
\RequirePackage{listings}
\RequirePackage{xcolor}
\RequirePackage{amsmath,amssymb}
\RequirePackage{appendixnumberbeamer}
\RequirePackage{fontawesome5}

% Rutas por defecto para imágenes
\graphicspath{{images/}{./}}

% ---------- Tema y estructura ----------
\usetheme{Madrid}
\usecolortheme{whale}
\useinnertheme{circles}
\setbeamertemplate{navigation symbols}{}
\setbeamertemplate{blocks}[rounded][shadow=false]

% ---------- Paleta personalizada (idéntica a main-ppt.tex) ----------
\definecolor{azulFPGA}{RGB}{20, 60, 120}
\definecolor{verdeLSE}{RGB}{0, 130, 90}
\definecolor{naranjaTx}{RGB}{220, 110, 20}
\definecolor{grisClaro}{RGB}{240, 240, 245}

\setbeamercolor{structure}{fg=azulFPGA}
\setbeamercolor{frametitle}{bg=azulFPGA,fg=white}
\setbeamercolor{title}{fg=white,bg=azulFPGA}
\setbeamercolor{subtitle}{fg=white}
\setbeamercolor{block title}{bg=azulFPGA,fg=white}
\setbeamercolor{block body}{bg=grisClaro,fg=black}
\setbeamercolor{alerted text}{fg=naranjaTx}

\addtobeamertemplate{frametitle}{}{\vspace*{-0.3cm}}

% ---------- Listings (Verilog2) ----------
\lstdefinelanguage{Verilog2}{
  keywords={module,endmodule,input,output,inout,wire,reg,always,assign,
            begin,end,if,else,case,endcase,for,generate,endgenerate,
            posedge,negedge,initial,parameter,localparam,signed,
            integer,genvar,function,endfunction,task,endtask},
  keywordstyle=\color{azulFPGA}\bfseries,
  commentstyle=\color{verdeLSE}\itshape,
  stringstyle=\color{naranjaTx},
  morecomment=[l]{//},
  morecomment=[s]{/*}{*/},
  numbers=left, numberstyle=\tiny\color{gray},
  basicstyle=\ttfamily\footnotesize,
  breaklines=true,
  showstringspaces=false,
  frame=single, rulecolor=\color{gray!40},
  backgroundcolor=\color{grisClaro},
  tabsize=2,
}
\lstset{language=Verilog2}

% ---------- Comandos auxiliares de la clase ----------

% Logo institucional con altura opcional (por defecto 0.8cm)
\newcommand{\setlogo}[2][0.8cm]{%
  \logo{\includegraphics[height=#1]{#2}}%
}

% Portada limpia sin pie de página
\newcommand{\titleframe}{%
  \begin{frame}[plain]
    \titlepage
  \end{frame}
}

% Diapositiva separadora de bloque/sección
% Uso: \sectionframe[Texto opcional debajo]{Título del Bloque}{Subtítulo}
\newcommand{\sectionframe}[3][]{%
  \begin{frame}[plain]
    \vfill
    \centering
    \begin{beamercolorbox}[sep=12pt,center,rounded=true,shadow=false]{title}
      {\usebeamerfont{title}\LARGE #2}\\[0.4cm]
      {\usebeamerfont{subtitle}\large #3}
    \end{beamercolorbox}
    \if\relax\detokenize{#1}\relax\else
      \vspace{0.4cm}
      {\small\color{gray} #1}
    \fi
    \vfill
  \end{frame}
}

% Diapositiva de cierre
% Uso: \closingframe{Título}{Subtítulo}{Bloque inferior de autores/contacto}
\newcommand{\closingframe}[3]{%
  \begin{frame}[plain]
    \vfill
    \centering
    \vspace{0.6cm}
    \begin{beamercolorbox}[sep=12pt,center,rounded=true,shadow=false]{title}
      {\usebeamerfont{title}\LARGE #1}\\[0.2cm]
      {\usebeamerfont{subtitle}\large #2}
    \end{beamercolorbox}
    \vspace{0.4cm}
    #3
    \vfill
  \end{frame}
}