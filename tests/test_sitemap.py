import unittest
from xml.etree import ElementTree as ET
from scripts.sitemap_v2 import gerar


class Sitemap(unittest.TestCase):
    def test_somente_paginas_publicas(self):
        ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
        raiz = ET.fromstring(gerar())
        self.assertEqual(raiz.tag, ns+"urlset")
        links = [item.findtext(ns+"loc") for item in raiz]
        self.assertCountEqual(links, ["https://mapafiis.com"+rota for rota in (
            "/", "/fundos", "/comparar", "/sobre", "/metodologia",
            "/privacidade", "/termos", "/contato")])
