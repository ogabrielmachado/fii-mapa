-- Uso único por administrador local no banco de homologação já inicializado.
-- O PostgreSQL autentica o usuário de sistema ocarun pelo socket local (peer).
\set ON_ERROR_STOP on
BEGIN;
DO $$
BEGIN
 IF current_database() <> 'mapafiis' OR inet_client_addr() IS NOT NULL THEN
   RAISE EXCEPTION 'Esperada conexão local ao mapafiis';
 END IF;
 IF EXISTS (SELECT FROM pg_roles WHERE rolname IN ('ocarun','mapafiis_etl')) THEN
   RAISE EXCEPTION 'Revisar papéis existentes antes de continuar';
 END IF;
END;
$$;
CREATE ROLE mapafiis_etl NOLOGIN;
GRANT CONNECT ON DATABASE mapafiis TO mapafiis_etl;
GRANT USAGE ON SCHEMA public TO mapafiis_etl;
GRANT SELECT, INSERT ON cargas, informes, participacoes, historico_v2, versao_ativa TO mapafiis_etl;
GRANT UPDATE (publicado) ON cargas TO mapafiis_etl;
GRANT UPDATE (carga) ON versao_ativa TO mapafiis_etl;
CREATE ROLE ocarun LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
GRANT CONNECT ON DATABASE mapafiis TO ocarun;
GRANT mapafiis_etl TO ocarun;
COMMIT;
