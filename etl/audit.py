"""Diagnóstico reproduzível dos ZIPs trimestrais."""
import sys
from pathlib import Path
import main as m


def resumo(fundos, atuais, hist):
    end = atuais.Endereco.map(m.normalizar)
    validos = ~end.isin(m.SEM_ENDERECO)
    por_endereco = atuais[validos].groupby(end)[m.CNPJ].nunique()
    return dict(fundos=len(fundos), com_ativos=atuais[m.CNPJ].nunique(),
                registros=len(atuais), enderecos=end[validos].nunique(),
                invalidos=int((~validos).sum()), compartilhados=int((por_endereco > 1).sum()),
                repeticoes=int(atuais.assign(chave=end).duplicated([m.CNPJ, "Nome_Imovel", "chave"]).sum()),
                sem_area=int(atuais.Area.isna().sum()), historico=len(hist),
                top3_pct=round(float(100 * atuais.Area.nlargest(3).sum()/atuais.Area.sum()), 3))


if __name__ == "__main__":
    print(resumo(*m.carteiras([m.ler_zip(Path(p).read_bytes(), Path(p).stem[-4:]) for p in sys.argv[1:]])))
