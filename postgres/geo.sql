\set ON_ERROR_STOP on
BEGIN;
DO $$ BEGIN
 IF current_database() <> 'mapafiis' OR inet_client_addr() IS NOT NULL THEN
  RAISE EXCEPTION 'Esperada conexão local ao mapafiis';
 END IF;
 IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='mapafiis_geo') THEN
  CREATE ROLE mapafiis_geo LOGIN NOINHERIT CONNECTION LIMIT 2;
 END IF;
END $$;
CREATE TABLE IF NOT EXISTS public.geo_cota(
 dia date PRIMARY KEY, usados integer NOT NULL CONSTRAINT geo_cota_max_1500 CHECK(usados BETWEEN 0 AND 1500)
);
CREATE OR REPLACE VIEW public.reservas_hoje AS
 SELECT coalesce((SELECT usados FROM public.geo_cota
 WHERE dia=(CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date),0) AS reservas;
GRANT SELECT ON public.reservas_hoje TO mapafiis_api,mapafiis_geo;
CREATE OR REPLACE FUNCTION public.reservar_geo() RETURNS boolean
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
 WITH reserva AS (
   INSERT INTO public.geo_cota AS c(dia,usados)
   VALUES ((clock_timestamp() AT TIME ZONE 'UTC')::date,1)
   ON CONFLICT (dia) DO UPDATE SET usados=c.usados+1 WHERE c.usados<1500
   RETURNING usados
 ) SELECT EXISTS(SELECT FROM reserva)
$$;
REVOKE ALL ON FUNCTION public.reservar_geo() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.reservar_geo() TO mapafiis_geo;
GRANT CONNECT ON DATABASE mapafiis TO mapafiis_geo;
GRANT USAGE ON SCHEMA public TO mapafiis_geo;
GRANT SELECT(carga) ON public.versao_ativa TO mapafiis_geo;
GRANT SELECT(carga,chave_geo) ON public.participacoes TO mapafiis_geo;
GRANT SELECT(chave) ON public.pontos_manuais TO mapafiis_geo;
GRANT SELECT(chave,lat,lon,fonte,precisao,tentativas,atualizado,bloqueado),
 INSERT(chave,lat,lon,fonte,precisao,tentativas),
 UPDATE(lat,lon,precisao,tentativas,atualizado)
 ON public.geocodificacoes TO mapafiis_geo;
COMMIT;
