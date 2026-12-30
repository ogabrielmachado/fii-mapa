-- Executar uma vez como administrador local da homologação.
\set ON_ERROR_STOP on
BEGIN;
DO $$ BEGIN
 IF current_database() <> 'mapafiis' OR inet_client_addr() IS NOT NULL THEN
  RAISE EXCEPTION 'Esperada conexão local ao mapafiis';
 END IF;
END $$;
GRANT SELECT (referencia, revisao) ON public.informes TO mapafiis_api;
GRANT SELECT (carga, cnpj, id, nome, endereco, area, tipo) ON public.participacoes TO mapafiis_api;
COMMIT;
