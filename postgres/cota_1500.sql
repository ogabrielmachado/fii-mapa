-- Somente atualização da base de homologação já instalada, sem alteração de privilégios.
\set ON_ERROR_STOP on
BEGIN;
SET LOCAL lock_timeout='5s';
SET LOCAL statement_timeout='15s';
DO $$
BEGIN
 IF current_database() <> 'mapafiis' OR inet_client_addr() IS NOT NULL
    OR current_user <> 'postgres' OR to_regprocedure('public.reservar_geo()') IS NULL THEN
   RAISE EXCEPTION 'Esperada base local de homologação com controle de reservas instalado';
 END IF;
 IF NOT pg_try_advisory_xact_lock(217834) THEN
   RAISE EXCEPTION 'Lote em andamento. Aguarde o término';
 END IF;
 -- NOT VALID preserva dias anteriores com consumo superior ao novo limite.
 IF NOT EXISTS (SELECT FROM pg_constraint WHERE conrelid='public.geo_cota'::regclass
                AND conname='geo_cota_max_1500') THEN
   ALTER TABLE public.geo_cota ADD CONSTRAINT geo_cota_max_1500
     CHECK (usados BETWEEN 0 AND 1500) NOT VALID;
 END IF;
END $$;
CREATE OR REPLACE FUNCTION public.reservar_geo() RETURNS boolean
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
 WITH reserva AS (
   INSERT INTO public.geo_cota AS c(dia,usados)
   VALUES ((clock_timestamp() AT TIME ZONE 'UTC')::date,1)
   ON CONFLICT (dia) DO UPDATE SET usados=c.usados+1 WHERE c.usados<1500
   RETURNING usados
 ) SELECT EXISTS(SELECT FROM reserva)
$$;
COMMIT;
SELECT 'FII_cota_ok limite=1500 reservas_utc=' || reservas FROM public.reservas_hoje;
