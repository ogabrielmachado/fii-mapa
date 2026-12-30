-- Executar uma vez como administrador no banco mapafiis de homologação.
BEGIN;
CREATE ROLE mapafiis_etl LOGIN;
GRANT CONNECT ON DATABASE mapafiis TO mapafiis_etl;
GRANT USAGE ON SCHEMA public TO mapafiis_etl;
GRANT SELECT, INSERT ON cargas, informes, participacoes, historico_v2, versao_ativa TO mapafiis_etl;
GRANT UPDATE (publicado) ON cargas TO mapafiis_etl;
GRANT UPDATE (carga) ON versao_ativa TO mapafiis_etl;
COMMIT;
