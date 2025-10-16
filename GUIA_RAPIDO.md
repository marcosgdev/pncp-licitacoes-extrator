# Guia Rápido - Extração Otimizada

## Instalação Rápida

```bash
# Instalar dependências básicas
pip install requests tqdm urllib3

# Opcional: Para PDFs
pip install PyPDF2

# Opcional: Para OCR
pip install pdf2image pytesseract
# + Instalar Tesseract no sistema
```

---

## Uso Básico

### 1. Extrair licitações de CNPJs

```bash
# Modo otimizado (recomendado)
python cnpj_extractor_script.py --parallel --workers 4

# Modo sequencial (mais lento, mais seguro)
python cnpj_extractor_script.py
```

### 2. Baixar documentos (PDFs)

```bash
# Baixar PDFs e extrair texto
python download_documentos_completos.py --workers 5

# Com OCR para PDFs escaneados
python download_documentos_completos.py --workers 5 --ocr
```

---

## Scripts Prontos

### Windows
```bash
run_optimized.bat
```

### Linux/Mac
```bash
chmod +x run_optimized.sh
./run_optimized.sh
```

---

## Comandos Úteis

### Teste rápido (10 CNPJs)
```bash
python cnpj_extractor_script.py --limite 10 --parallel
```

### Retomar após interrupção
```bash
# Automático - apenas execute novamente
python cnpj_extractor_script.py --parallel
```

### Limpar e recomeçar
```bash
python cnpj_extractor_script.py --clear-checkpoint --parallel
```

### Download sem extração de texto
```bash
python download_documentos_completos.py --sem-texto --workers 10
```

---

## Argumentos Principais

### cnpj_extractor_script.py

| Argumento | Descrição | Padrão |
|-----------|-----------|--------|
| `--cnpj-file` | Arquivo com CNPJs | cnpj_list.txt |
| `--parallel` | Ativar processamento paralelo | Desativado |
| `--workers` | Número de workers | 4 |
| `--ano-inicial` | Ano inicial | 2020 |
| `--limite` | Limitar CNPJs (teste) | Sem limite |
| `--no-cache` | Desativar cache | Cache ativo |
| `--no-compression` | Desativar compressão | Compressão ativa |
| `--clear-checkpoint` | Limpar checkpoint | - |

### download_documentos_completos.py

| Argumento | Descrição | Padrão |
|-----------|-----------|--------|
| `--workers` | Downloads paralelos | 5 |
| `--limite` | Limitar documentos | Sem limite |
| `--ocr` | Ativar OCR | Desativado |
| `--sem-texto` | Não extrair texto | Extrai texto |
| `--no-compression` | Desativar compressão | Compressão ativa |

---

## Configurações Recomendadas

### Máquina Moderna (8+ GB RAM, 4+ cores)
```bash
python cnpj_extractor_script.py --parallel --workers 8
python download_documentos_completos.py --workers 8 --ocr
```

### Máquina Média (4-8 GB RAM, 2-4 cores)
```bash
python cnpj_extractor_script.py --parallel --workers 4
python download_documentos_completos.py --workers 4
```

### Máquina Básica (< 4 GB RAM)
```bash
python cnpj_extractor_script.py --workers 2
python download_documentos_completos.py --workers 2
```

---

## Estrutura de Arquivos

```
data_extract/
├── cnpj_list.txt              # Lista de CNPJs (entrada)
├── cnpj_extractor_script.py   # Script principal
├── download_documentos_completos.py
├── run_optimized.bat          # Executar no Windows
├── run_optimized.sh           # Executar no Linux/Mac
└── data/
    ├── cache/                 # Cache HTTP (auto-criado)
    ├── logs/                  # Logs e relatórios
    │   ├── checkpoint.json
    │   ├── extraction_cnpj.log
    │   ├── relatorio_extracao.txt
    │   └── relatorio_download_pdfs.txt
    └── raw/
        ├── por_cnpj/          # JSONs extraídos
        └── documentos_completos/
            ├── pdfs/          # PDFs baixados
            └── textos/        # Textos extraídos
```

---

## Verificar Resultados

### Ver estatísticas
```bash
# Windows
type data\logs\relatorio_extracao.txt

# Linux/Mac
cat data/logs/relatorio_extracao.txt
```

### Contar arquivos processados
```bash
# Windows
dir /b data\raw\por_cnpj\*.json.gz | find /c /v ""

# Linux/Mac
ls data/raw/por_cnpj/*.json.gz | wc -l
```

### Ver logs em tempo real
```bash
# Windows
type data\logs\extraction_cnpj.log

# Linux/Mac
tail -f data/logs/extraction_cnpj.log
```

---

## Problemas Comuns

### "Rate limit atingido"
- **Solução:** Script ajusta automaticamente
- Ou reduza workers: `--workers 2`

### "Erro de memória"
- **Solução:** Reduza workers: `--workers 2`
- Ou desative compressão: `--no-compression`

### "Script travou"
- **Solução:** Ctrl+C e execute novamente
- Checkpoint retoma automaticamente

### "Cache muito grande"
- **Solução:** Delete `data/cache/`
- Ou use `--no-cache`

---

## Otimizações Ativas por Padrão

✅ Cache de requisições HTTP
✅ Retry automático (3 tentativas)
✅ Rate limiting adaptativo
✅ Checkpoint automático
✅ Compressão de arquivos
✅ Métricas de performance

---

## Próximos Passos

1. **Teste básico:**
   ```bash
   python cnpj_extractor_script.py --limite 5 --parallel
   ```

2. **Verifique resultados:**
   ```bash
   cat data/logs/relatorio_extracao.txt
   ```

3. **Extração completa:**
   ```bash
   python cnpj_extractor_script.py --parallel --workers 4
   ```

4. **Download de PDFs:**
   ```bash
   python download_documentos_completos.py --workers 5
   ```

---

## Ajuda

```bash
# Ver todas as opções
python cnpj_extractor_script.py --help
python download_documentos_completos.py --help
```

## Documentação Completa

Veja [OTIMIZACOES.md](OTIMIZACOES.md) para detalhes de todas as otimizações.

---

**Dica:** Comece sempre com `--limite 10` para testar!
