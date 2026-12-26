"""Pacote de enriquecimento de leads em camadas (Camada 1 offline, Camada 2 Web/PageSpeed e Camada 3 Profundo)."""

from src.enriquecimento.cache_tecnico import PASTA_PADRAO as PASTA_CACHE_TECNICO
from src.enriquecimento.cache_tecnico import limpar_cache_tecnico
from src.enriquecimento.camada1_csv import enriquecer_camada1, score_triagem_rapida, selecionar_top_triagem
from src.enriquecimento.camada3_profundo import (
    enriquecer_camada3,
    inspecionar_dns,
    verificar_saude_links,
    verificar_wordpress_posts,
)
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
    "enriquecer_camada3",
    "enriquecer_site_html",
    "inspecionar_dns",
    "lead_saturado",
    "limpar_cache_tecnico",
    "score_triagem_rapida",
    "selecionar_top_triagem",
    "url_publica_segura",
    "verificar_saude_links",
    "verificar_wordpress_posts",
]
