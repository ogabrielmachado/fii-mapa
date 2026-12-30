-- Protótipo de leitura. Parâmetros validados pelo chamador:
-- oeste, sul, leste, norte, tipo, ticker, busca. Filtros opcionais nulos.
-- A linha 901 indica excesso. Descartar a resposta e pedir recorte menor.
SELECT g.lat, g.lon, count(*) AS registros
FROM public.versao_ativa v
JOIN public.participacoes p ON p.carga=v.carga
JOIN public.informes f ON f.carga=p.carga AND f.cnpj=p.cnpj
JOIN public.pontos_ativos g ON g.chave=p.chave_geo
WHERE v.chave=1
  AND ST_Intersects(g.geom, ST_MakeEnvelope($1,$2,$3,$4,4326))
  AND ($5::text IS NULL OR p.tipo=$5)
  AND ($6::text IS NULL OR f.ticker=upper($6 COLLATE "C"))
  AND ($7::text IS NULL OR strpos(upper((p.nome||' '||p.endereco||' '||f.nome||' '||
      f.cnpj||' '||coalesce(f.ticker,'')) COLLATE "C"),upper(trim($7) COLLATE "C"))>0)
GROUP BY g.lat, g.lon
ORDER BY g.lat, g.lon
LIMIT 901;
