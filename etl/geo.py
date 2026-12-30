from enderecos import analisar, simples, logradouro

from revisar_geo import catalogo, filtrar, grupo


def separar(chave):
    return analisar(chave).consulta


def conferir(item, partes, cep=None):
    if cep and item.get("postcode"):
        recebido = "".join(c for c in str(item["postcode"]) if c.isdigit())
        if recebido != cep:
            return False
    rua, numero, cidade, uf = partes
    return (simples(item.get("city") or "") == simples(cidade)
            and (item.get("state_code") or "").lower().split("-")[-1] == uf
            and str(item.get("housenumber")) == numero
            and simples(logradouro(item.get("street"))) == simples(rua))



def planejar(filas, limite, cidades):
    pesos = {r["k"]: r["n"] for r in filas}
    candidatas = [(k, dados) for k in pesos if (dados := analisar(k)).consulta]
    pendentes = [(k, d) for k, d in filtrar(candidatas, cidades) if pesos[k] > 0]
    lotes = {}
    for chave, dados in pendentes:
        identidade = grupo(dados.consulta) if cidades is not None else chave
        lotes.setdefault(identidade, []).append((chave, dados))
    def impacto(lote):
        return sum(pesos[chave] for chave, _ in lote)

    fila = sorted(lotes.values(), key=impacto, reverse=True)[:min(limite, 100)]
    return fila, sum(map(impacto, fila))
