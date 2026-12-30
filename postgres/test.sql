BEGIN;
INSERT INTO cargas(id,fontes) VALUES ('teste','[]');
INSERT INTO versao_ativa VALUES (1,'teste');
INSERT INTO geocodificacoes(chave,lat,lon,fonte) VALUES ('a',-23,-46,'teste'),('b',NULL,NULL,'teste');
INSERT INTO revisoes_geo(chave,carga,autor,motivo,lat,lon) VALUES ('a','teste','local','teste',-22,-45);
DO $$
BEGIN
 IF NOT EXISTS (SELECT FROM cargas WHERE id='teste' AND publicado IS NOT NULL)
 OR (SELECT count(*) FROM pontos_ativos WHERE geom IS NOT NULL) <> 1
 OR NOT EXISTS (SELECT FROM pontos_ativos WHERE geom && ST_MakeEnvelope(-45.1,-22.1,-44.9,-21.9,4326)
 AND ST_DWithin(geom::geography,ST_SetSRID(ST_MakePoint(-45,-22),4326)::geography,10))
 THEN RAISE EXCEPTION 'Falha nos pontos ativos'; END IF;
 INSERT INTO revisoes_geo(chave,carga,autor,motivo) VALUES ('a','teste','local','reverter');
 IF NOT EXISTS (SELECT FROM pontos_ativos WHERE chave='a' AND ST_X(geom)=-46)
 THEN RAISE EXCEPTION 'Falha na reversão'; END IF;
END;
$$;
ROLLBACK;
