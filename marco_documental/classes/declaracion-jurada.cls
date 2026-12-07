%% =====================================================================
%%  classes/declaracion-jurada.cls  --  Tipo documental: DECLARACION JURADA
%% ---------------------------------------------------------------------
%%  Clase delgada (2026-11-18, Edison: «la solicitud con su declaracion
%%  jurada»): carga el nucleo y fija los defaults del tipo. Titulo
%%  centrado, cuerpo (identificacion, «declaro bajo juramento», lo
%%  declarado y la advertencia del art. 438 del Codigo Penal), lugar y
%%  fecha y firma sin antefirma. Sin numero impreso, como la solicitud.
%%
%%  Uso:  \documentclass{declaracion-jurada}
%% =====================================================================
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{declaracion-jurada}[2026/11/18 v1.0 MDD tipo documental: declaracion jurada]

\DeclareOption*{\PassOptionsToClass{\CurrentOption}{despacho}}
\ProcessOptions\relax
\LoadClass{despacho}

% --- Defaults del tipo (sobrescribibles) ------------------------------
\setmeta{tipodoc}{Declaración jurada}
\setmeta{anio}{\the\year}
\usarmembrete{congreso}
\usarestructura{solicitud}          % \lugaryfecha, compartido
\usarestructura{declaracion-jurada}
\sinfolio

\endinput
