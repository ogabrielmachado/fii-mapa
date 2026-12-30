"""Carga transacional de homologação, sem acesso ao D1."""
import hashlib
import json

import snapshot


COPIAS = {
    "informes": "COPY informes (carga,cnpj,referencia,revisao,nome,isin,ticker,bolsa,segmento,administrador) FROM STDIN",
    "participacoes": "COPY participacoes (carga,id,cnpj,nome,endereco,chave_geo,tipo,area,qualidade,original) FROM STDIN",
    "historico_v2": "COPY historico_v2 (carga,cnpj,data_referencia,revisao,total_imoveis,area_total,com_area) FROM STDIN",
}


def preparar(fontes):
    anos = sorted(fontes)
    if len(anos) <= 2:
        return snapshot.preparar(fontes)
    if anos != [str(i) for i in range(int(anos[0]), int(anos[-1]) + 1)]:
        raise ValueError("Janela histórica incompleta")
    # Preserve os tickers e as participações da janela corrente.
    stats, tabelas = snapshot.preparar({ano: fontes[ano] for ano in anos[-2:]})
    anteriores = snapshot.m.carteiras(
        snapshot.m.ler_zip(fontes[ano], ano) for ano in anos[:-2]
    )[2]
    atuais = {r[0] for r in tabelas["informes"]}
    incluir = anteriores.index.get_level_values(0).isin(atuais)
    serie = anteriores[incluir].reset_index().astype(object)
    extras = serie.where(lambda df: df.notna(), None).values.tolist()
    tabelas["historico_v2"].extend(extras)
    stats["historico"] += len(extras)
    stats["periodos_sem_imoveis"] += sum(r[3] == 0 for r in extras)
    stats["referencias_fora_da_carteira"] = len(anteriores) - len(extras)
    return stats, tabelas


def publicar(fontes, db):
    manifesto = json.dumps({ano: hashlib.sha256(raw).hexdigest()
                            for ano, raw in sorted(fontes.items())})
    carga = hashlib.sha256(("v1" + manifesto).encode()).hexdigest()
    with db.transaction(), db.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(217831)")
        cur.execute("SELECT publicado FROM cargas WHERE id=%s", (carga,))
        existente = cur.fetchone()
        if existente:
            if existente[0] is None:
                raise ValueError("Carga incompleta já existe")
            return "Sem alterações"
        stats, tabelas = preparar(fontes)
        cur.execute("SELECT resumo, fontes FROM cargas JOIN versao_ativa ON carga=id")
        ativa = cur.fetchone()
        if ativa:
            if not set(json.loads(ativa[1])).issubset(fontes):
                raise ValueError("A carga removeria anos já publicados")
            anterior = json.loads(ativa[0])
            if any(stats[k] < .9 * anterior[k] for k in ("registros", "fundos", "historico")):
                raise ValueError("Queda superior a 10%")
        cur.execute("INSERT INTO cargas(id,fontes,resumo) VALUES (%s,%s,%s)",
                    (carga, manifesto, json.dumps(stats, allow_nan=False)))
        for nome, sql in COPIAS.items():
            if not tabelas[nome]:
                raise ValueError("Tabela vazia: " + nome)
            with cur.copy(sql) as copia:
                for linha in tabelas[nome]:
                    copia.write_row((carga, *linha))
        cur.execute("""
            WITH totais AS (
              SELECT cnpj, count(*) AS n FROM participacoes WHERE carga=%s GROUP BY cnpj
            )
            SELECT 1 FROM informes f
            LEFT JOIN totais t USING (cnpj)
            LEFT JOIN historico_v2 h ON h.carga=f.carga AND h.cnpj=f.cnpj
                AND h.data_referencia=f.referencia
            WHERE f.carga=%s AND (h.revisao IS DISTINCT FROM f.revisao
                OR h.total_imoveis IS DISTINCT FROM coalesce(t.n,0)) LIMIT 1
        """, (carga, carga))
        if cur.fetchone():
            raise ValueError("Histórico diverge da carteira atual")
        cur.execute("""INSERT INTO versao_ativa(chave,carga) VALUES(1,%s)
                       ON CONFLICT(chave) DO UPDATE SET carga=excluded.carga""", (carga,))
        return stats


if __name__ == "__main__":
    import argparse
    import psycopg

    parser = argparse.ArgumentParser()
    parser.add_argument("--desde", type=int)
    parser.add_argument("--agente", action="store_true", help="Usar ocarun via peer e SET ROLE")
    args = parser.parse_args()

    with psycopg.connect(host="/var/run/postgresql", dbname="mapafiis",
                         user="ocarun" if args.agente else "mapafiis_etl", autocommit=True) as banco:
        if args.agente:
            banco.execute("SET ROLE mapafiis_etl")
        print(publicar(dict(snapshot.arquivos(args.desde)), banco))
