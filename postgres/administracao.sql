\set ON_ERROR_STOP on
BEGIN;
DO $$ BEGIN
 IF current_database() <> 'mapafiis' OR inet_client_addr() IS NOT NULL THEN
  RAISE EXCEPTION 'Esperada conexão local ao mapafiis';
 END IF;
END $$;
GRANT SELECT (chave,id,criado,motivo,lat,lon) ON public.revisoes_geo TO mapafiis_api;

-- Uma função fixa permite adicionar eventos sem conceder escrita nas tabelas.
CREATE OR REPLACE FUNCTION public.revisar_endereco(
 registro text, versao_carga text, anterior bigint, ator text, justificativa text,
 latitude double precision, longitude double precision
) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE
 endereco_chave text;
 ultima bigint;
 manual boolean;
BEGIN
 IF ator IS NULL OR length(trim(ator)) NOT BETWEEN 1 AND 256 OR
    justificativa IS NULL OR length(trim(justificativa)) NOT BETWEEN 5 AND 300 OR
    anterior IS NULL OR anterior < 0 OR (latitude IS NULL) <> (longitude IS NULL) THEN
   RETURN false;
 END IF;
 -- Bloqueio compartilhado com a publicação. A versão ativa fica estável até o commit.
 PERFORM pg_advisory_xact_lock(217832);
 SELECT p.chave_geo INTO endereco_chave
 FROM public.versao_ativa v JOIN public.participacoes p ON p.carga=v.carga
 WHERE v.chave=1 AND v.carga=versao_carga AND p.id=registro FOR SHARE OF v;
 IF endereco_chave IS NULL THEN RETURN false; END IF;
 SELECT id,lat IS NOT NULL INTO ultima,manual FROM public.revisoes_geo
 WHERE chave=endereco_chave ORDER BY id DESC LIMIT 1;
 IF coalesce(ultima,0)<>anterior OR (latitude IS NULL AND NOT coalesce(manual,false)) THEN
   RETURN false;
 END IF;
 INSERT INTO public.revisoes_geo(chave,carga,autor,motivo,lat,lon)
 VALUES(endereco_chave,versao_carga,ator,justificativa,latitude,longitude);
 RETURN true;
END $$;
REVOKE ALL ON FUNCTION public.revisar_endereco(text,text,bigint,text,text,double precision,double precision) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.revisar_endereco(text,text,bigint,text,text,double precision,double precision) TO mapafiis_api;
COMMIT;
