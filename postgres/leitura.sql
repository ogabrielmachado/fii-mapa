-- Executar uma vez como administrador local da homologação.
\set ON_ERROR_STOP on
BEGIN;
DO $$ BEGIN
 IF current_database() <> 'mapafiis' OR inet_client_addr() IS NOT NULL THEN
  RAISE EXCEPTION 'Esperada conexão local ao mapafiis';
 END IF;
END $$;
CREATE ROLE mapafiis_api LOGIN NOINHERIT CONNECTION LIMIT 6;
ALTER ROLE mapafiis_api SET default_transaction_read_only = on;
GRANT CONNECT ON DATABASE mapafiis TO mapafiis_api;
GRANT USAGE ON SCHEMA public TO mapafiis_api;
GRANT SELECT (carga, chave) ON versao_ativa TO mapafiis_api;
GRANT SELECT (carga, cnpj, ticker) ON informes TO mapafiis_api;
GRANT SELECT ON historico_v2 TO mapafiis_api;
GRANT SELECT (referencia, revisao) ON public.informes TO mapafiis_api;
GRANT SELECT (carga, cnpj, id, nome, endereco, area, tipo) ON public.participacoes TO mapafiis_api;
GRANT SELECT (chave_geo, qualidade) ON public.participacoes TO mapafiis_api;
GRANT SELECT (nome, segmento) ON public.informes TO mapafiis_api;
GRANT SELECT ON public.pontos_ativos TO mapafiis_api;
COMMIT;
