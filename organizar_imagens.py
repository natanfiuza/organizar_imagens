"""Identifica imagens fisicamente iguais e organiza os arquivos por data.

A igualdade e fisica: dois arquivos so sao considerados iguais quando tem o
mesmo tamanho e o mesmo hash MD5 do conteudo. Agrupar primeiro pelo tamanho
evita calcular o hash de arquivos que nao podem ter duplicata, o que torna a
varredura mais rapida do que hashear tudo.

Por padrao sao movidos somente os arquivos que tem outro com o mesmo MD5;
imagens unicas ficam na origem (--todos muda isso). O script mostra o plano e
pede confirmacao antes de mover qualquer arquivo. Use --dry-run para so gerar
o relatorio, --sim para executar sem perguntar, ou --restaurar para desfazer
uma execucao anterior a partir do relatorio.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import shutil
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

ORIGEM_PADRAO = Path(r"C:\Users\nataniel\Desktop\luperce\magens")
DESTINO_PADRAO = Path(r"c:\temp\imganes_iguais")
EXTENSOES_IMAGEM = {
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp",
    ".tif", ".tiff", ".avif", ".heic", ".heif",
}
TAMANHO_BLOCO = 1024 * 1024  # 1 MiB
PADRAO_NOME_DESTINO = re.compile(r"^imagem_(\d{4}-\d{2}-\d{2})_(\d+)\.png$", re.IGNORECASE)


@dataclass
class ArquivoImagem:
    caminho: Path
    tamanho: int
    modificado_em: datetime
    hash_md5: str | None = None
    destino: Path | None = None

    @property
    def data(self) -> str:
        return self.modificado_em.strftime("%Y-%m-%d")


def calcular_md5(caminho: Path) -> str:
    """MD5 e mais rapido que SHA-256 e basta para detectar duplicatas."""
    digest = hashlib.md5(usedforsecurity=False)
    with caminho.open("rb") as arquivo:
        for bloco in iter(lambda: arquivo.read(TAMANHO_BLOCO), b""):
            digest.update(bloco)
    return digest.hexdigest()


def listar_imagens(origem: Path) -> list[ArquivoImagem]:
    imagens: list[ArquivoImagem] = []
    for caminho in sorted(origem.rglob("*")):
        if not caminho.is_file() or caminho.suffix.lower() not in EXTENSOES_IMAGEM:
            continue
        stat = caminho.stat()
        imagens.append(
            ArquivoImagem(
                caminho=caminho,
                tamanho=stat.st_size,
                modificado_em=datetime.fromtimestamp(stat.st_mtime),
            )
        )
    return imagens


def identificar_duplicatas(imagens: list[ArquivoImagem]) -> dict[str, list[ArquivoImagem]]:
    """Retorna {hash: [arquivos]} apenas dos grupos com mais de um arquivo."""
    por_tamanho: dict[int, list[ArquivoImagem]] = defaultdict(list)
    for imagem in imagens:
        por_tamanho[imagem.tamanho].append(imagem)

    por_hash: dict[str, list[ArquivoImagem]] = defaultdict(list)
    for mesmo_tamanho in por_tamanho.values():
        if len(mesmo_tamanho) < 2:
            continue  # tamanho unico => conteudo unico, sem precisar de hash
        for imagem in mesmo_tamanho:
            imagem.hash_md5 = calcular_md5(imagem.caminho)
            por_hash[imagem.hash_md5].append(imagem)

    return {h: grupo for h, grupo in por_hash.items() if len(grupo) > 1}


def proxima_sequencia_por_data(destino: Path) -> Counter[str]:
    """Continua a numeracao a partir do que ja existe na pasta de destino."""
    sequencia: Counter[str] = Counter()
    if destino.is_dir():
        for existente in destino.iterdir():
            correspondencia = PADRAO_NOME_DESTINO.match(existente.name)
            if correspondencia:
                data, numero = correspondencia.groups()
                sequencia[data] = max(sequencia[data], int(numero))
    return sequencia


def planejar_destinos(imagens: list[ArquivoImagem], destino: Path) -> None:
    """Define imagem_{data}_{sequencial_da_data}.png para cada arquivo."""
    sequencia = proxima_sequencia_por_data(destino)
    ordenadas = sorted(imagens, key=lambda i: (i.modificado_em, str(i.caminho).lower()))
    for imagem in ordenadas:
        sequencia[imagem.data] += 1
        nome = f"imagem_{imagem.data}_{sequencia[imagem.data]:04d}.png"
        imagem.destino = destino / nome


def selecionar_para_mover(
    imagens: list[ArquivoImagem],
    duplicatas: dict[str, list[ArquivoImagem]],
    todos: bool = False,
    manter_original: bool = False,
) -> list[ArquivoImagem]:
    """Por padrao move somente os arquivos que tem outro com o mesmo MD5."""
    if todos:
        return list(imagens)
    selecionadas: list[ArquivoImagem] = []
    for grupo in duplicatas.values():
        ordenado = sorted(grupo, key=lambda i: (i.modificado_em, str(i.caminho).lower()))
        # Com --manter-original, a copia mais antiga fica na origem.
        selecionadas.extend(ordenado[1:] if manter_original else ordenado)
    return selecionadas


def restaurar_do_relatorio(relatorio: Path, dry_run: bool = False) -> int:
    """Move de volta cada arquivo movido, usando o relatorio CSV gerado."""
    if not relatorio.is_file():
        print(f"Relatorio nao encontrado: {relatorio}", file=sys.stderr)
        return 1
    with relatorio.open(newline="", encoding="utf-8-sig") as arquivo:
        linhas = list(csv.DictReader(arquivo, delimiter=";"))

    restaurados = 0
    ignorados = 0
    for linha in linhas:
        if linha.get("movido") != "sim":
            continue
        atual = Path(linha["arquivo_destino"])
        original = Path(linha["arquivo_original"])
        if not atual.is_file() or original.exists():
            ignorados += 1
            continue
        if dry_run:
            print(f"Restauraria: {atual} -> {original}")
        else:
            original.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(atual), str(original))
        restaurados += 1
    acao = "seriam restaurados" if dry_run else "restaurados"
    print(f"{restaurados} arquivos {acao}; {ignorados} ignorados (ausentes ou destino ocupado).")
    return 0


def escrever_relatorio(
    caminho_relatorio: Path,
    imagens: list[ArquivoImagem],
    duplicatas: dict[str, list[ArquivoImagem]],
    movidas: set[Path],
) -> None:
    grupo_por_caminho = {
        imagem.caminho: hash_md5
        for hash_md5, grupo in duplicatas.items()
        for imagem in grupo
    }
    caminho_relatorio.parent.mkdir(parents=True, exist_ok=True)
    with caminho_relatorio.open("w", newline="", encoding="utf-8-sig") as arquivo:
        escritor = csv.writer(arquivo, delimiter=";")
        escritor.writerow(
            ["hash_md5", "grupo_duplicado", "arquivo_original", "arquivo_destino", "movido"]
        )
        for imagem in sorted(imagens, key=lambda i: str(i.caminho).lower()):
            escritor.writerow(
                [
                    imagem.hash_md5 or "",
                    grupo_por_caminho.get(imagem.caminho, ""),
                    str(imagem.caminho),
                    str(imagem.destino) if imagem.destino else "",
                    "sim" if imagem.caminho in movidas else "nao",
                ]
            )


def mover(imagens: list[ArquivoImagem], destino: Path) -> set[Path]:
    destino.mkdir(parents=True, exist_ok=True)
    movidas: set[Path] = set()
    for imagem in imagens:
        assert imagem.destino is not None
        if imagem.destino.exists():
            raise FileExistsError(f"Destino ja existe, nada foi sobrescrito: {imagem.destino}")
        shutil.move(str(imagem.caminho), str(imagem.destino))
        movidas.add(imagem.caminho)
    return movidas


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Identifica imagens iguais por hash e organiza renomeando por data."
    )
    parser.add_argument("--origem", type=Path, default=ORIGEM_PADRAO)
    parser.add_argument("--destino", type=Path, default=DESTINO_PADRAO)
    parser.add_argument(
        "--todos",
        action="store_true",
        help="Move todas as imagens, nao so as que tem duplicata de MD5.",
    )
    parser.add_argument(
        "--manter-original",
        "--deduplicar",
        dest="manter_original",
        action="store_true",
        help="Mantem a copia mais antiga de cada grupo na origem e move as demais.",
    )
    parser.add_argument(
        "--restaurar",
        action="store_true",
        help="Move de volta os arquivos registrados no relatorio da pasta de destino.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="So mostra o plano e gera o relatorio, sem mover nada.",
    )
    parser.add_argument(
        "--sim",
        action="store_true",
        help="Executa sem pedir confirmacao no terminal.",
    )
    args = parser.parse_args(argv)

    if args.restaurar:
        return restaurar_do_relatorio(
            args.destino / "relatorio_duplicatas.csv", dry_run=args.dry_run
        )

    if not args.origem.is_dir():
        print(f"Pasta de origem nao encontrada: {args.origem}", file=sys.stderr)
        return 1

    imagens = listar_imagens(args.origem)
    duplicatas = identificar_duplicatas(imagens)
    para_mover = selecionar_para_mover(
        imagens, duplicatas, todos=args.todos, manter_original=args.manter_original
    )
    planejar_destinos(para_mover, args.destino)

    total_duplicados = sum(len(grupo) for grupo in duplicatas.values())
    print(f"Imagens encontradas: {len(imagens)}")
    print(f"Grupos de arquivos iguais: {len(duplicatas)} ({total_duplicados} arquivos)")
    for hash_md5, grupo in sorted(duplicatas.items()):
        print(f"  MD5 {hash_md5}:")
        for imagem in grupo:
            print(f"    {imagem.caminho}")
    print(f"Arquivos a mover para {args.destino}: {len(para_mover)}")

    relatorio = args.destino / "relatorio_duplicatas.csv"

    if args.dry_run:
        escrever_relatorio(relatorio, imagens, duplicatas, movidas=set())
        print(f"Dry-run: nada foi movido. Relatorio em {relatorio}")
        return 0

    if not args.sim:
        resposta = input("Mover e renomear esses arquivos? [s/N] ").strip().lower()
        if resposta not in {"s", "sim"}:
            escrever_relatorio(relatorio, imagens, duplicatas, movidas=set())
            print(f"Cancelado: nada foi movido. Relatorio em {relatorio}")
            return 0

    movidas = mover(para_mover, args.destino)
    escrever_relatorio(relatorio, imagens, duplicatas, movidas)
    print(f"Concluido: {len(movidas)} arquivos movidos. Relatorio em {relatorio}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
