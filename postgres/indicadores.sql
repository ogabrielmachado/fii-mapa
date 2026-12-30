\set ON_ERROR_STOP on
BEGIN;
DO $$ BEGIN
 IF current_database() <> 'mapafiis' OR inet_client_addr() IS NOT NULL THEN
  RAISE EXCEPTION 'Esperada conexão local ao mapafiis';
 END IF;
END $$;
CREATE OR REPLACE VIEW public.indicadores_carga AS
 SELECT to_char(c.publicado AT TIME ZONE 'UTC','YYYY-MM-DD HH24:MI:SS') publicado,
        c.resumo, (SELECT count(*) FROM public.cargas WHERE erro IS NOT NULL) falhas,
        (SELECT count(*) FROM public.participacoes p JOIN public.pontos_ativos g ON g.chave=p.chave_geo
         WHERE p.carga=v.carga AND g.lat IS NOT NULL AND g.lon IS NOT NULL) localizados,
        (SELECT count(DISTINCT p.chave_geo) FROM public.participacoes p LEFT JOIN public.pontos_ativos g ON g.chave=p.chave_geo
         WHERE p.carga=v.carga AND g.lat IS NULL) pendentes
 FROM public.versao_ativa v JOIN public.cargas c ON c.id=v.carga
 WHERE v.chave=1 AND c.publicado IS NOT NULL;
GRANT SELECT ON public.indicadores_carga TO mapafiis_api;
COMMIT;
