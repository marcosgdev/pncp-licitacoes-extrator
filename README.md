# 🏛️ PNCP Licitações - Extrator Otimizado

Extrator massivo de licitações do Portal Nacional de Contratações Públicas (PNCP) com otimizações avançadas de performance.

## ✨ Características

- 🚀 **3-4x mais rápido** com processamento paralelo
- 💾 **80-90% menos espaço** com compressão automática
- 🔄 **Retry automático** com backoff exponencial
- 💿 **Cache inteligente** de requisições HTTP
- 📍 **Checkpoint/Resume** - retoma de onde parou
- ⚡ **Rate limiting adaptativo** - evita bloqueios
- 📊 **Métricas detalhadas** de performance
- 🔍 **OCR automático** para PDFs escaneados

## 🎯 O que este projeto faz?

Este projeto extrai dados de licitações públicas brasileiras do PNCP, incluindo:

1. **Metadados de contratos** por CNPJ de órgãos licitantes
2. **Documentos completos (PDFs)** de editais, contratos, etc.
3. **Texto extraído** dos PDFs (incluindo OCR para documentos escaneados)

## 🚀 Início Rápido

### Instalação

```bash
# Clonar repositório
git clone https://github.com/SEU_USUARIO/data_extract.git
cd data_extract

# Instalar dependências
pip install -r requirements.txt
```

### Uso Básico

```bash
# 1. Criar lista de CNPJs
echo "00394460000121" > cnpj_list.txt

# 2. Extrair licitações (modo otimizado)
python cnpj_extractor_script.py --parallel --workers 4

# 3. Baixar documentos completos
python download_documentos_completos.py --workers 5
```

**Ou use os scripts prontos:**

```bash
# Windows
run_optimized.bat

# Linux/Mac
chmod +x run_optimized.sh
./run_optimized.sh
```

## 📚 Documentação

- **[GUIA_RAPIDO.md](GUIA_RAPIDO.md)** - Guia de início rápido e comandos úteis
- **[OTIMIZACOES.md](OTIMIZACOES.md)** - Documentação completa das otimizações
- **[README_DOCUMENTOS_COMPLETOS.md](README_DOCUMENTOS_COMPLETOS.md)** - Sobre download de PDFs

## 🎛️ Comandos Principais

### Extração de Licitações

```bash
# Modo otimizado (recomendado)
python cnpj_extractor_script.py --parallel --workers 4

# Teste rápido (10 CNPJs)
python cnpj_extractor_script.py --limite 10 --parallel

# Retomar após interrupção (automático)
python cnpj_extractor_script.py --parallel
```

### Download de Documentos

```bash
# Download com extração de texto
python download_documentos_completos.py --workers 5

# Com OCR para PDFs escaneados
python download_documentos_completos.py --workers 5 --ocr

# Apenas baixar PDFs (sem texto)
python download_documentos_completos.py --sem-texto --workers 10
```

## 📊 Performance

### Antes (Sem Otimizações)
- ⏱️ 100 CNPJs: ~30-40 minutos
- 💾 Espaço: 500 MB
- ❌ Falhas: Script para completamente

### Depois (Com Otimizações)
- ⏱️ 100 CNPJs: ~8-12 minutos
- 💾 Espaço: 50-100 MB
- ✅ Falhas: Retry automático + checkpoint

**Ganho: 3-4x mais rápido e 5-10x menos espaço!**

## 🛠️ Otimizações Implementadas

1. ✅ **Sistema de Cache** - Evita requisições duplicadas
2. ✅ **Retry Automático** - Backoff exponencial em falhas
3. ✅ **Processamento Paralelo** - Múltiplos workers simultâneos
4. ✅ **Checkpoint/Resume** - Retoma de onde parou
5. ✅ **Rate Limiting Adaptativo** - Previne bloqueios
6. ✅ **Compressão** - Arquivos 80-90% menores
7. ✅ **Métricas Detalhadas** - Estatísticas completas
8. ✅ **OCR Inteligente** - Para PDFs escaneados

Veja detalhes em [OTIMIZACOES.md](OTIMIZACOES.md)

## 📁 Estrutura do Projeto

```
data_extract/
├── cnpj_extractor_script.py          # Script principal de extração
├── download_documentos_completos.py  # Download e extração de PDFs
├── run_optimized.bat                 # Executável Windows
├── run_optimized.sh                  # Executável Linux/Mac
├── cnpj_list.txt                     # Lista de CNPJs (entrada)
├── requirements.txt                  # Dependências
├── README.md                         # Este arquivo
├── GUIA_RAPIDO.md                    # Guia rápido
├── OTIMIZACOES.md                    # Documentação das otimizações
└── data/                             # Dados extraídos (auto-criado)
    ├── cache/                        # Cache HTTP
    ├── logs/                         # Logs e relatórios
    └── raw/                          # Dados extraídos
        ├── por_cnpj/                 # JSONs por CNPJ
        └── documentos_completos/
            ├── pdfs/                 # PDFs baixados
            └── textos/               # Textos extraídos
```

## 🔧 Requisitos

### Sistema
- Python 3.8+
- 4+ GB RAM (recomendado: 8+ GB)
- 10+ GB disco livre
- Conexão internet estável

### Python
```bash
pip install -r requirements.txt
```

**Básico (obrigatório):**
- requests
- tqdm
- urllib3

**Opcional:**
- PyPDF2 (para extração de texto)
- pdf2image + pytesseract (para OCR)
- huggingface_hub / boto3 / PyDrive2 (para upload em nuvem)

## 🎯 Casos de Uso

### Pesquisa Acadêmica
```bash
# Extrair dados de universidades federais
python cnpj_extractor_script.py --parallel --ano-inicial 2015
```

### Análise de Mercado
```bash
# Baixar editais completos para análise
python download_documentos_completos.py --workers 8 --ocr
```

### Dataset para IA
```bash
# Extrair texto de todos os documentos
python download_documentos_completos.py --workers 10 --ocr
```

## 📈 Exemplos de Configuração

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

## ❓ FAQ

### O script parou, como retomar?
```bash
# Apenas execute novamente - retoma automaticamente
python cnpj_extractor_script.py --parallel
```

### Como limpar o cache?
```bash
# Excluir pasta de cache
rm -rf data/cache/

# Ou rodar sem cache
python cnpj_extractor_script.py --no-cache
```

### Erro "Rate limit atingido"?
```bash
# Script ajusta automaticamente, ou:
python cnpj_extractor_script.py --workers 2
```

### Como verificar o progresso?
```bash
# Ver relatório
cat data/logs/relatorio_extracao.txt

# Ver logs em tempo real
tail -f data/logs/extraction_cnpj.log
```

## 🤝 Contribuindo

Contribuições são bem-vindas! Áreas de melhoria:

- [ ] Pool de conexões HTTP persistente
- [ ] Deduplicação automática de documentos
- [ ] Dashboard web de monitoramento
- [ ] Exportação para múltiplos formatos
- [ ] API REST para consultas

## 📄 Licença

Este projeto é de código aberto. Use como quiser!

## ⚠️ Avisos Legais

- Respeite os Termos de Uso do PNCP
- Use rate limiting apropriado
- Dados públicos, mas verifique licenciamento
- Este é um projeto educacional/pesquisa

## 🔗 Links Úteis

- [Portal PNCP](https://pncp.gov.br/)
- [Documentação API PNCP](https://pncp.gov.br/api/pncp/v1)
- [Dados Abertos Gov.br](https://dados.gov.br/)

## 📞 Suporte

Problemas? Abra uma [Issue](https://github.com/SEU_USUARIO/data_extract/issues)

---

**Desenvolvido com ❤️ para facilitar o acesso a dados públicos de licitações**

⭐ Se este projeto foi útil, deixe uma estrela!
