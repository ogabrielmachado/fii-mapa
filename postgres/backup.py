"""Envia apenas dumps restaurados e conferidos para o bucket privado de homologação."""
import base64
import datetime
import hashlib
import pathlib
import socket
import subprocess
import tempfile

BUCKET = "mapafiis-v2-hml-pg-backups"
LIMITE = 100_000_000


def enviar(cliente, namespace, arquivo, hoje):
    tamanho = arquivo.stat().st_size
    if not 0 < tamanho <= LIMITE:
        raise ValueError("Tamanho fora do limite")
    nome = f"diario-{hoje.toordinal() % 7}.dump"
    with arquivo.open("rb") as origem:
        digest = hashlib.file_digest(origem, "md5").digest()
        origem.seek(0)
        cliente.put_object(namespace, BUCKET, nome, origem, content_length=tamanho,
                           content_md5=base64.b64encode(digest).decode())
    with arquivo.open("rb") as origem:
        esperado = hashlib.file_digest(origem, "sha256").digest()
    resposta = cliente.get_object(namespace, BUCKET, nome)
    recebido = hashlib.sha256()
    for bloco in resposta.data.raw.stream(1024 * 1024, decode_content=False):
        recebido.update(bloco)
    if recebido.digest() != esperado:
        raise ValueError("Conteúdo remoto divergente")
    print("Cópia externa verificada", nome, tamanho)


def executar():
    import oci
    if socket.gethostname() != "mapafiis-v2-hml-postgis":
        raise RuntimeError("Host inesperado")
    identidade = oci.auth.signers.InstancePrincipalsSecurityTokenSigner()
    cliente = oci.object_storage.ObjectStorageClient({"region": "sa-saopaulo-1"}, signer=identidade)
    namespace = cliente.get_namespace().data
    with tempfile.TemporaryDirectory() as pasta:
        arquivo = pathlib.Path(pasta) / "mapafiis.dump"
        subprocess.run(["bash", "/opt/mapafiis/ensaio.sh", "/var/run/postgresql", arquivo], check=True)
        enviar(cliente, namespace, arquivo, datetime.datetime.now(datetime.UTC).date())


if __name__ == "__main__":
    executar()
