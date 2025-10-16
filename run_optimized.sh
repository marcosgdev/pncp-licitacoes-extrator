#!/bin/bash
# Script otimizado para extração de licitações do PNCP
# Usa todas as otimizações disponíveis

echo "========================================"
echo "Extrator de Licitações PNCP - Otimizado"
echo "========================================"
echo ""

# Criar diretórios necessários
mkdir -p data/logs
mkdir -p data/cache
mkdir -p data/raw/por_cnpj

echo "[1/2] Extraindo licitações por CNPJ..."
echo ""

# Executar extração com todas as otimizações
python3 cnpj_extractor_script.py \
    --cnpj-file cnpj_list.txt \
    --parallel \
    --workers 4 \
    --ano-inicial 2020

echo ""
echo "========================================"
echo "[2/2] Baixando documentos completos..."
echo ""

# Baixar PDFs e extrair texto
python3 download_documentos_completos.py \
    --workers 5 \
    --limite 100

echo ""
echo "========================================"
echo "Extração concluída!"
echo ""
echo "Verifique os resultados em:"
echo "- data/raw/por_cnpj/"
echo "- data/raw/documentos_completos/"
echo ""
echo "Relatórios em:"
echo "- data/logs/relatorio_extracao.txt"
echo "- data/logs/relatorio_download_pdfs.txt"
echo "========================================"
