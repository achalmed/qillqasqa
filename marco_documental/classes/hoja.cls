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
\usarmembrete{congreso}
\usarestructura{hoja}
\confolio

\endinput
