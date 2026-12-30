\set ON_ERROR_STOP on
BEGIN;
DO $$ BEGIN
 IF current_database() <> 'mapafiis' OR inet_client_addr() IS NOT NULL THEN
   RAISE EXCEPTION 'Esperada conexão local ao mapafiis';
 END IF;
 IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='mapafiis_sync') THEN
   CREATE ROLE mapafiis_sync LOGIN NOINHERIT CONNECTION LIMIT 2;
 END IF;
END $$;
CREATE TABLE IF NOT EXISTS public.origem_revisoes(
 id_d1 bigint PRIMARY KEY, carga_d1 text NOT NULL,
 revisao bigint NOT NULL UNIQUE REFERENCES public.revisoes_geo(id)
);
GRANT CONNECT ON DATABASE mapafiis TO mapafiis_sync;
GRANT USAGE ON SCHEMA public TO mapafiis_sync;
GRANT SELECT(id,fontes,publicado) ON public.cargas TO mapafiis_sync;
GRANT SELECT(carga,chave_geo) ON public.participacoes TO mapafiis_sync;
GRANT SELECT(id_d1), INSERT ON public.origem_revisoes TO mapafiis_sync;
GRANT SELECT(id), INSERT(chave,carga,autor,motivo,criado,lat,lon) ON public.revisoes_geo TO mapafiis_sync;
GRANT USAGE ON SEQUENCE public.revisoes_geo_id_seq TO mapafiis_sync;
CREATE TABLE IF NOT EXISTS public.cursor_geo(
 unico boolean PRIMARY KEY CHECK(unico), ultimo bigint NOT NULL CHECK(ultimo>=0)
);
INSERT INTO public.cursor_geo VALUES(true,0) ON CONFLICT DO NOTHING;
GRANT SELECT, UPDATE(ultimo) ON public.cursor_geo TO mapafiis_sync;
GRANT SELECT(chave,lat,lon,fonte,precisao,tentativas,atualizado,bloqueado),
 INSERT(chave,lat,lon,fonte,precisao,tentativas,atualizado,bloqueado),
 UPDATE(lat,lon,precisao,tentativas,atualizado)
 ON public.geocodificacoes TO mapafiis_sync;
COMMIT;
