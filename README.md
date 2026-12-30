# Organizar imagens

Identifica arquivos de imagem fisicamente iguais (mesmo tamanho e mesmo hash
MD5 do conteúdo, incluindo subpastas) e move **somente os arquivos que têm
outro com o mesmo MD5**, renomeando para
`imagem_{data_arquivo}_{numero_sequencial_da_data}.png` na pasta de destino.
Imagens únicas ficam onde estão. A data usada é a de modificação do arquivo e
o sequencial reinicia a cada data, continuando a partir do que já existe no
destino.

Caminhos padrão:

- Origem: `C:\Users\nataniel\Desktop\luperce\magens`
- Destino: `c:\temp\imganes_iguais`

## Uso

```powershell
pipenv install
pipenv run organizar --dry-run   # só mostra o plano e gera o relatório
pipenv run organizar             # mostra o plano e pede confirmação
pipenv run organizar --sim       # executa sem perguntar
pipenv run organizar --restaurar # desfaz: devolve os arquivos ao local original
```

Opções:

- `--origem PASTA` / `--destino PASTA`: trocam os caminhos padrão.
- `--manter-original`: mantém a cópia mais antiga de cada grupo na origem e
  move só as demais.
- `--todos`: move todas as imagens, mesmo as sem duplicata.
- `--restaurar`: usa o `relatorio_duplicatas.csv` da pasta de destino para
  mover cada arquivo de volta ao caminho original (com `--dry-run`, só lista).

Ao final é gerado `relatorio_duplicatas.csv` na pasta de destino, com o hash,
o grupo de duplicatas, o caminho original e o novo nome de cada arquivo.

> Atenção: renomear para `.png` não converte o formato. Um `.jpg` renomeado
> continua sendo JPEG por dentro, apenas com extensão `.png`.

## Testes

```powershell
pipenv run test
```
