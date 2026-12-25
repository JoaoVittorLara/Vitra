"""Pacote de enriquecimento de leads em camadas (Camada 1 offline CSV e Camada 2 Web + PageSpeed)."""

from src.enriquecimento.cache_tecnico import PASTA_PADRAO as PASTA_CACHE_TECNICO
from src.enriquecimento.cache_tecnico import limpar_cache_tecnico
from src.enriquecimento.camada1_csv import enriquecer_camada1, score_triagem_rapida
from src.enriquecimento.html_leve import analisar_html, enriquecer_site_html, url_publica_segura
from src.enriquecimento.pagespeed import CATEGORIAS_VALIDAS, DISPOSITIVOS_VALIDOS, consultar_pagespeed
from src.enriquecimento.pipeline import enriquecer_camada2, lead_saturado

__all__ = [
    "CATEGORIAS_VALIDAS",
    "DISPOSITIVOS_VALIDOS",
    "PASTA_CACHE_TECNICO",
    "analisar_html",
    "consultar_pagespeed",
    "enriquecer_camada1",
    "enriquecer_camada2",
    "enriquecer_site_html",
    "lead_saturado",
    "limpar_cache_tecnico",
    "score_triagem_rapida",
    "url_publica_segura",
]
