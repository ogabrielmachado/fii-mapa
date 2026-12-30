"""Confere valores publicados sem converter unidades nem modificar a carga."""
import argparse
import json
from decimal import Decimal
from pathlib import Path

import main as m
from natureza import alerta, classificar, indicadores


def medir(areas):
    valores = [Decimal(x.replace(",", ".")) for x in areas if x]
    if not all(v.is_finite() for v in valores):
        raise ValueError("Área não finita")
    soma = sum(valores, Decimal(0))
    maiores = sum(sorted(valores, reverse=True)[:3], Decimal(0))
    return dict(registros=len(areas), ausentes=len(areas)-len(valores),
                zeros=valores.count(0), negativas=sum(v < 0 for v in valores),
                acima_ou_igual_10_milhoes=sum(v >= 10_000_000 for v in valores),
                soma=str(soma), tres_maiores=str(maiores), restante=str(soma-maiores),
                percentual=round(float(100*maiores/soma), 3) if soma > 0 else None)


def relatorio(fontes):
    anos = sorted(fontes)
    if len(anos) < 2:
        raise ValueError("Forneça ao menos dois anos")
    arquivos = {ano: m.ler_zip(fontes[ano], ano) for ano in anos}
    fundos, atuais, _ = m.carteiras(arquivos[ano] for ano in anos[-2:])
    nomes = fundos.set_index(m.CNPJ).Nome_Fundo_Classe
    # Recupera o texto da coluna pelo cabeçalho, antes da conversão para float.
    brutas = {}
    for ano in anos[-2:]:
        for item in arquivos[ano][1].itertuples():
            brutas[item.Original] = item.Area
    resumo = medir([brutas[linha] for linha in atuais.Original])
    maiores = atuais.nlargest(3, "Area").dropna(subset=["Area"])
    evidencias = []
    for ano, (_, imoveis) in arquivos.items():
        for item in imoveis[imoveis[m.CNPJ].isin(maiores[m.CNPJ])].itertuples():
            evidencias.append(dict(ano=ano, fundo=nomes[item.CNPJ_Fundo_Classe],
                                   linha_original=item.Original,
                                   referencia=item.Data_Referencia, revisao=item.Versao))
    usos = indicadores((r, brutas[r.Original]) for r in atuais.itertuples())
    pendencias = []
    for r in atuais.itertuples():
        area = brutas[r.Original]
        motivo = alerta(area)
        if motivo != "sem alerta":
            pendencias.append(dict(cnpj=r.CNPJ_Fundo_Classe, referencia=r.Data_Referencia,
                                   revisao=r.Versao, imovel=r.Nome_Imovel, area_original=area,
                                   natureza_estimada=classificar(r.Nome_Imovel, r.Outras_Caracteristicas_Relevantes),
                                   motivo=motivo))
    return dict(janela=anos[-2:], resumo=resumo, natureza_estimada=usos,
                criterio="Percentuais sobre todos os registros. Uso estimado por texto. "
                         "Fundos podem aparecer em várias categorias. Unidade da área não confirmada.",
                revisar_areas=pendencias, linhas_maiores=maiores.Original.tolist(),
                informes_dos_fundos_com_maiores_valores=evidencias)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zips", nargs="+", type=Path)
    args = parser.parse_args()
    fontes = {p.stem[-4:]: p.read_bytes() for p in args.zips}
    if len(fontes) != len(args.zips):
        parser.error("Ano duplicado")
    print(json.dumps(relatorio(fontes), ensure_ascii=False, indent=2))
