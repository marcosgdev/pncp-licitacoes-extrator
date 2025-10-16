@echo off
REM Script otimizado para extração de licitações do PNCP
REM Usa todas as otimizações disponíveis

echo ========================================
echo Extrator de Licitações PNCP - Otimizado
echo ========================================
echo.

REM Criar diretórios necessários
if not exist "data\logs" mkdir data\logs
if not exist "data\cache" mkdir data\cache
if not exist "data\raw\por_cnpj" mkdir data\raw\por_cnpj

echo [1/2] Extraindo licitações por CNPJ...
echo.

REM Executar extração com todas as otimizações
python cnpj_extractor_script.py ^
    --cnpj-file cnpj_list.txt ^
    --parallel ^
    --workers 4 ^
    --ano-inicial 2020

echo.
echo ========================================
echo [2/2] Baixando documentos completos...
echo.

REM Baixar PDFs e extrair texto
python download_documentos_completos.py ^
    --workers 5 ^
    --limite 100

echo.
echo ========================================
echo Extração concluída!
echo.
echo Verifique os resultados em:
echo - data/raw/por_cnpj/
echo - data/raw/documentos_completos/
echo.
echo Relatórios em:
echo - data/logs/relatorio_extracao.txt
echo - data/logs/relatorio_download_pdfs.txt
echo ========================================

pause
