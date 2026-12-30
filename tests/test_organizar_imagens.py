import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from organizar_imagens import identificar_duplicatas, listar_imagens, main


def criar_arquivo(caminho: Path, conteudo: bytes, data: datetime) -> Path:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_bytes(conteudo)
    timestamp = data.timestamp()
    os.utime(caminho, (timestamp, timestamp))
    return caminho


class OrganizarImagensTest(unittest.TestCase):
    def test_identifica_iguais_por_conteudo_em_subpastas(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            origem = Path(tmp) / "origem"
            criar_arquivo(origem / "a.png", b"mesma-imagem", datetime(2026, 1, 2, 10))
            criar_arquivo(origem / "sub" / "b.jpg", b"mesma-imagem", datetime(2026, 1, 2, 11))
            criar_arquivo(origem / "c.png", b"outra-imagem!", datetime(2026, 1, 3, 10))
            criar_arquivo(origem / "ignorar.txt", b"mesma-imagem", datetime(2026, 1, 2, 12))

            imagens = listar_imagens(origem)
            duplicatas = identificar_duplicatas(imagens)

            self.assertEqual(len(imagens), 3)
            self.assertEqual(len(duplicatas), 1)
            self.assertEqual(len(next(iter(duplicatas.values()))), 2)

    def test_move_renomeando_por_data_e_sequencial(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            origem = Path(tmp) / "origem"
            destino = Path(tmp) / "destino"
            criar_arquivo(origem / "a.png", b"um", datetime(2026, 1, 2, 10))
            criar_arquivo(origem / "b.png", b"dois", datetime(2026, 1, 2, 11))
            criar_arquivo(origem / "c.png", b"tres", datetime(2026, 1, 3, 10))

            codigo = main(
                ["--origem", str(origem), "--destino", str(destino), "--sim"]
            )

            self.assertEqual(codigo, 0)
            self.assertTrue((destino / "imagem_2026-01-02_0001.png").is_file())
            self.assertTrue((destino / "imagem_2026-01-02_0002.png").is_file())
            self.assertTrue((destino / "imagem_2026-01-03_0001.png").is_file())
            self.assertTrue((destino / "relatorio_duplicatas.csv").is_file())
            self.assertEqual(list(origem.glob("*.png")), [])


if __name__ == "__main__":
    unittest.main()
