#!/usr/bin/env python3
"""
Script para baixar documentos completos (PDFs) das licitações
Extrai texto dos PDFs para criar dataset completo para IA
"""

import requests
import json
import time
from pathlib import Path
from typing import List, Dict, Optional
import logging
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import gzip
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('data/logs/download_pdfs.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

class DocumentDownloader:
    """Baixa documentos completos (PDFs) das licitações."""

    def __init__(
        self,
        extract_text: bool = True,
        use_ocr: bool = False,
        max_workers: int = 5,
        cloud_provider: str = "local",
        auto_upload: bool = False,
        use_compression: bool = True
    ):
        self.input_dir = Path("data/raw/por_cnpj")
        self.output_dir_pdf = Path("data/raw/documentos_completos/pdfs")
        self.output_dir_text = Path("data/raw/documentos_completos/textos")

        self.output_dir_pdf.mkdir(parents=True, exist_ok=True)
        if extract_text:
            self.output_dir_text.mkdir(parents=True, exist_ok=True)

        self.extract_text = extract_text
        self.use_ocr = use_ocr
        self.max_workers = max_workers
        self.use_compression = use_compression

        # HTTP Session com retry
        self.session = self._create_session()

        # Cloud storage
        self.auto_upload = auto_upload
        if auto_upload:
            # Importar CloudStorage do script principal
            import sys
            sys.path.insert(0, str(Path(__file__).parent))
            from cnpj_extractor_script import CloudStorage
            self.cloud = CloudStorage(provider=cloud_provider)
            logging.info(f"☁️  Upload automático habilitado: {cloud_provider}")

        # Estatísticas
        self.stats = {
            'contratos_processados': 0,
            'urls_encontradas': 0,
            'pdfs_baixados': 0,
            'pdfs_pulados': 0,
            'textos_extraidos': 0,
            'textos_ocr': 0,
            'arquivos_uploaded': 0,
            'erros': 0,
            'tamanho_total_mb': 0,
            'tempo_total': 0
        }

        self.inicio = None

    def _create_session(self) -> requests.Session:
        """Cria sessão HTTP com retry automático."""
        session = requests.Session()

        # Configurar retry
        retry_strategy = Retry(
            total=3,
            backoff_factor=0.5,
            status_forcelist=[429, 500, 502, 503, 504]
        )

        adapter = HTTPAdapter(max_retries=retry_strategy, pool_maxsize=20)
        session.mount("http://", adapter)
        session.mount("https://", adapter)

        session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })

        return session

    def extrair_urls_pncp(self, cnpj: str) -> List[Dict]:
        """
        Extrai URLs de documentos dos metadados do PNCP.

        Retorna lista de dicionários com:
        - id: identificador único
        - url: URL para download
        - tipo: tipo de documento
        """
        # Tentar arquivo comprimido primeiro
        arquivo_gz = self.input_dir / f"{cnpj}.json.gz"
        arquivo = self.input_dir / f"{cnpj}.json"

        if arquivo_gz.exists():
            with gzip.open(arquivo_gz, 'rt', encoding='utf-8') as f:
                contratos = json.load(f)
        elif arquivo.exists():
            with open(arquivo, 'r', encoding='utf-8') as f:
                contratos = json.load(f)
        else:
            return []

        urls_documentos = []

        for contrato in contratos:
            self.stats['contratos_processados'] += 1

            # Identificador único
            doc_id = contrato.get('numeroControlePncpCompra',
                                  contrato.get('numeroControlePNCP', f"doc_{self.stats['contratos_processados']}"))

            # Tentar obter URLs de documentos via API PNCP
            # A API tem endpoint para documentos anexos
            numero_controle = contrato.get('numeroControlePNCP')
            if numero_controle:
                # Formato: CNPJ-sequencial-numero/ano
                # Exemplo: 00394460000141-2-000002/2021
                partes = numero_controle.split('-')
                if len(partes) >= 3:
                    cnpj_doc = partes[0]
                    sequencial = partes[1]
                    numero_ano = partes[2]

                    # URL da API para documentos
                    url_api = f"https://pncp.gov.br/api/consulta/v1/contratos/{cnpj_doc}/{sequencial}/{numero_ano}"

                    urls_documentos.append({
                        'id': doc_id,
                        'url_api': url_api,
                        'tipo': 'contrato_api',
                        'metadados': contrato
                    })

        self.stats['urls_encontradas'] += len(urls_documentos)
        return urls_documentos

    def extrair_urls_tcu(self) -> List[Dict]:
        """Extrai URLs de PDFs dos acórdãos do TCU."""
        arquivo_tcu = list(Path("data/raw/tcu").glob("acordaos_*.json"))

        if not arquivo_tcu:
            return []

        urls_documentos = []

        with open(arquivo_tcu[0], 'r', encoding='utf-8') as f:
            acordaos = json.load(f)

        for acordao in acordaos:
            doc_id = acordao.get('key', acordao.get('numeroAcordao', ''))
            url_pdf = acordao.get('urlArquivoPdf')

            if url_pdf:
                urls_documentos.append({
                    'id': doc_id,
                    'url': url_pdf,
                    'tipo': 'acordao_tcu',
                    'metadados': acordao
                })

        self.stats['urls_encontradas'] += len(urls_documentos)
        return urls_documentos

    def baixar_documento_api_pncp(self, doc_info: Dict) -> Optional[Path]:
        """Tenta baixar documento completo via API PNCP."""
        try:
            url_api = doc_info['url_api']
            response = self.session.get(url_api, timeout=30)

            if response.status_code == 200:
                dados = response.json()

                # Procurar URLs de documentos anexos
                documentos = dados.get('documentos', [])

                if documentos:
                    # Pegar o primeiro documento (normalmente é o edital/contrato)
                    doc_url = documentos[0].get('url') or documentos[0].get('urlDocumento')

                    if doc_url:
                        return self.baixar_pdf(doc_url, doc_info['id'])

            return None

        except Exception as e:
            logging.debug(f"Erro ao buscar via API: {e}")
            return None

    def baixar_pdf(self, url: str, doc_id: str, tipo_doc: str = "pdf") -> Optional[Path]:
        """Baixa um PDF da URL fornecida."""
        try:
            # Criar nome de arquivo seguro
            nome_seguro = "".join(c if c.isalnum() or c in ['-', '_'] else '_' for c in doc_id)
            output_file = self.output_dir_pdf / f"{nome_seguro}.pdf"

            # Verificar se já existe
            if output_file.exists():
                logging.debug(f"PDF já existe: {output_file.name}")
                self.stats['pdfs_pulados'] += 1
                return output_file

            # Baixar usando sessão com retry
            response = self.session.get(url, timeout=60, stream=True)

            if response.status_code == 200:
                # Verificar se é realmente um PDF
                content_type = response.headers.get('Content-Type', '')
                if 'pdf' not in content_type.lower() and 'application/octet-stream' not in content_type.lower():
                    logging.warning(f"Conteúdo não é PDF: {content_type}")
                    return None

                # Salvar PDF
                with open(output_file, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        f.write(chunk)

                # Atualizar estatísticas
                tamanho_mb = output_file.stat().st_size / (1024 * 1024)
                self.stats['pdfs_baixados'] += 1
                self.stats['tamanho_total_mb'] += tamanho_mb

                logging.info(f"✓ Baixado: {output_file.name} ({tamanho_mb:.2f} MB)")

                # Upload para nuvem se habilitado
                if self.auto_upload:
                    remote_path = f"documentos_completos/pdfs/{tipo_doc}/{output_file.name}"
                    if self.cloud.upload_file(output_file, remote_path):
                        self.stats['arquivos_uploaded'] += 1

                return output_file
            else:
                logging.warning(f"Erro HTTP {response.status_code} ao baixar {url}")
                return None

        except Exception as e:
            logging.error(f"Erro ao baixar PDF: {e}")
            self.stats['erros'] += 1
            return None

    def extrair_texto_pdf(self, pdf_path: Path) -> Optional[str]:
        """Extrai texto de um PDF usando PyPDF2 ou OCR."""
        if not self.extract_text:
            return None

        try:
            import PyPDF2

            texto_completo = []
            usar_ocr = False

            with open(pdf_path, 'rb') as f:
                pdf_reader = PyPDF2.PdfReader(f)

                for page in pdf_reader.pages:
                    texto = page.extract_text()
                    if texto:
                        texto_completo.append(texto)

            texto_final = "\n\n".join(texto_completo)

            # Se o texto extraído for muito pequeno, pode ser PDF escaneado
            if len(texto_final.strip()) < 100 and self.use_ocr:
                logging.info(f"⚠️  Pouco texto extraído de {pdf_path.name}, tentando OCR...")
                texto_ocr = self.extrair_texto_ocr(pdf_path)
                if texto_ocr:
                    texto_final = texto_ocr
                    usar_ocr = True

            if texto_final.strip():
                # Salvar texto extraído
                if self.use_compression:
                    texto_file = self.output_dir_text / f"{pdf_path.stem}.txt.gz"
                    with gzip.open(texto_file, 'wt', encoding='utf-8') as f:
                        f.write(texto_final)
                else:
                    texto_file = self.output_dir_text / f"{pdf_path.stem}.txt"
                    with open(texto_file, 'w', encoding='utf-8') as f:
                        f.write(texto_final)

                self.stats['textos_extraidos'] += 1
                if usar_ocr:
                    self.stats['textos_ocr'] += 1

                tamanho_kb = len(texto_final) / 1024
                logging.info(f"✓ Texto extraído: {texto_file.name} ({tamanho_kb:.1f} KB{', OCR' if usar_ocr else ''})")

                # Upload texto para nuvem se habilitado
                if self.auto_upload:
                    remote_path = f"documentos_completos/textos/{texto_file.name}"
                    if self.cloud.upload_file(texto_file, remote_path):
                        self.stats['arquivos_uploaded'] += 1

                return texto_final

            return None

        except ImportError:
            logging.warning("PyPDF2 não instalado. Instale com: pip install PyPDF2")
            return None
        except Exception as e:
            logging.error(f"Erro ao extrair texto de {pdf_path.name}: {e}")
            return None

    def extrair_texto_ocr(self, pdf_path: Path) -> Optional[str]:
        """Extrai texto de PDF usando OCR (Tesseract)."""
        try:
            from pdf2image import convert_from_path
            import pytesseract

            # Converter PDF para imagens
            images = convert_from_path(str(pdf_path), dpi=300, fmt='png')

            texto_completo = []

            for i, image in enumerate(images):
                # Aplicar OCR em cada página
                texto = pytesseract.image_to_string(image, lang='por')
                if texto.strip():
                    texto_completo.append(texto)

            return "\n\n".join(texto_completo)

        except ImportError:
            logging.warning("OCR não disponível. Instale com: pip install pdf2image pytesseract")
            logging.warning("Tesseract também precisa estar instalado no sistema")
            return None
        except Exception as e:
            logging.debug(f"Erro no OCR: {e}")
            return None

    def processar_documento(self, doc_info: Dict) -> bool:
        """Processa um documento: baixa PDF e extrai texto."""
        try:
            # Tentar baixar
            pdf_path = None

            if doc_info['tipo'] == 'contrato_api':
                # Tentar via API PNCP
                pdf_path = self.baixar_documento_api_pncp(doc_info)
            elif doc_info['tipo'] == 'acordao_tcu':
                # Baixar diretamente da URL
                pdf_path = self.baixar_pdf(doc_info['url'], doc_info['id'], tipo_doc='tcu')

            # Se conseguiu baixar, extrair texto
            if pdf_path and self.extract_text:
                self.extrair_texto_pdf(pdf_path)
                return True

            return pdf_path is not None

        except Exception as e:
            logging.error(f"Erro ao processar documento {doc_info['id']}: {e}")
            self.stats['erros'] += 1
            return False

    def baixar_lote(self, lista_cnpjs: List[str] = None, limite: int = None):
        """
        Baixa documentos em lote.

        Args:
            lista_cnpjs: Lista de CNPJs para processar (None = todos)
            limite: Limite de documentos a baixar (None = sem limite)
        """
        self.inicio = time.time()

        logging.info("🚀 Iniciando download de documentos completos")
        logging.info(f"⚙️  Configurações:")
        logging.info(f"   - Extração de texto: {'Ativada' if self.extract_text else 'Desativada'}")
        logging.info(f"   - OCR: {'Ativado' if self.use_ocr else 'Desativado'}")
        logging.info(f"   - Compressão: {'Ativada' if self.use_compression else 'Desativada'}")
        logging.info(f"   - Workers: {self.max_workers}")
        logging.info("="*70)

        # Coletar todos os documentos
        documentos = []

        # 1. Processar CNPJs do PNCP
        if lista_cnpjs is None:
            arquivos_cnpj = list(self.input_dir.glob("*.json"))
            lista_cnpjs = [f.stem for f in arquivos_cnpj]

        logging.info(f"📂 Processando {len(lista_cnpjs)} arquivos de CNPJs...")

        for cnpj in lista_cnpjs:
            urls = self.extrair_urls_pncp(cnpj)
            documentos.extend(urls)

        # 2. Processar acórdãos do TCU
        logging.info("⚖️  Processando acórdãos do TCU...")
        urls_tcu = self.extrair_urls_tcu()
        documentos.extend(urls_tcu)

        logging.info(f"✓ Total de documentos encontrados: {len(documentos)}")

        # Aplicar limite se especificado
        if limite:
            documentos = documentos[:limite]
            logging.info(f"⚠️  Limitando a {limite} documentos")

        # Download paralelo
        logging.info(f"📥 Iniciando download com {self.max_workers} threads...")

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {executor.submit(self.processar_documento, doc): doc for doc in documentos}

            with tqdm(total=len(documentos), desc="Baixando documentos") as pbar:
                for future in as_completed(futures):
                    future.result()
                    pbar.update(1)

                    # Rate limiting
                    time.sleep(0.2)

        # Relatório final
        self.gerar_relatorio()

    def gerar_relatorio(self):
        """Gera relatório do download."""
        # Calcular tempo total
        if self.inicio:
            self.stats['tempo_total'] = time.time() - self.inicio

        logging.info("\n" + "="*70)
        logging.info("📊 RELATÓRIO DE DOWNLOAD DE DOCUMENTOS")
        logging.info("="*70)
        logging.info(f"Contratos processados: {self.stats['contratos_processados']:,}")
        logging.info(f"URLs encontradas: {self.stats['urls_encontradas']:,}")
        logging.info(f"PDFs baixados: {self.stats['pdfs_baixados']:,}")
        logging.info(f"PDFs pulados (já existentes): {self.stats['pdfs_pulados']:,}")
        logging.info(f"Textos extraídos: {self.stats['textos_extraidos']:,}")
        if self.use_ocr:
            logging.info(f"Textos via OCR: {self.stats['textos_ocr']:,}")
        logging.info(f"Tamanho total: {self.stats['tamanho_total_mb']:.2f} MB")
        if self.auto_upload:
            logging.info(f"Arquivos uploaded: {self.stats['arquivos_uploaded']:,}")
        logging.info(f"Erros: {self.stats['erros']}")

        # Performance
        if self.stats['tempo_total'] > 0:
            horas = int(self.stats['tempo_total'] // 3600)
            minutos = int((self.stats['tempo_total'] % 3600) // 60)
            segundos = int(self.stats['tempo_total'] % 60)
            logging.info(f"Tempo total: {horas:02d}:{minutos:02d}:{segundos:02d}")

            # Taxa de download
            if self.stats['pdfs_baixados'] > 0:
                tempo_medio = self.stats['tempo_total'] / self.stats['pdfs_baixados']
                logging.info(f"Tempo médio/PDF: {tempo_medio:.1f}s")

        logging.info("="*70)

        # Salvar relatório
        relatorio_file = Path("data/logs/relatorio_download_pdfs.txt")
        relatorio_file.parent.mkdir(parents=True, exist_ok=True)

        from datetime import datetime

        with open(relatorio_file, 'w', encoding='utf-8') as f:
            f.write(f"RELATÓRIO DE DOWNLOAD DE DOCUMENTOS\n")
            f.write(f"Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"\n")
            f.write(f"Contratos processados: {self.stats['contratos_processados']:,}\n")
            f.write(f"URLs encontradas: {self.stats['urls_encontradas']:,}\n")
            f.write(f"PDFs baixados: {self.stats['pdfs_baixados']:,}\n")
            f.write(f"PDFs pulados: {self.stats['pdfs_pulados']:,}\n")
            f.write(f"Textos extraídos: {self.stats['textos_extraidos']:,}\n")
            f.write(f"Textos via OCR: {self.stats['textos_ocr']:,}\n")
            f.write(f"Tamanho total: {self.stats['tamanho_total_mb']:.2f} MB\n")
            f.write(f"Erros: {self.stats['erros']}\n")
            if self.stats['tempo_total'] > 0:
                horas = int(self.stats['tempo_total'] // 3600)
                minutos = int((self.stats['tempo_total'] % 3600) // 60)
                segundos = int(self.stats['tempo_total'] % 60)
                f.write(f"Tempo total: {horas:02d}:{minutos:02d}:{segundos:02d}\n")


def main():
    """Executa download de documentos."""
    import argparse

    parser = argparse.ArgumentParser(
        description='Baixa documentos completos (PDFs) e extrai texto (Otimizado)'
    )

    parser.add_argument(
        '--limite',
        type=int,
        default=None,
        help='Limitar número de documentos a baixar (para testes)'
    )
    parser.add_argument(
        '--sem-texto',
        action='store_true',
        help='Não extrair texto dos PDFs (mais rápido)'
    )
    parser.add_argument(
        '--ocr',
        action='store_true',
        help='Ativar OCR para PDFs escaneados (requer tesseract)'
    )
    parser.add_argument(
        '--workers',
        type=int,
        default=5,
        help='Número de downloads paralelos (padrão: 5)'
    )
    parser.add_argument(
        '--tcu-apenas',
        action='store_true',
        help='Baixar apenas acórdãos do TCU'
    )
    parser.add_argument(
        '--cloud',
        default='local',
        choices=['local', 'huggingface', 's3', 'gdrive'],
        help='Provedor de nuvem para upload (padrão: local)'
    )
    parser.add_argument(
        '--auto-upload',
        action='store_true',
        help='Fazer upload automático para a nuvem'
    )
    parser.add_argument(
        '--no-compression',
        action='store_true',
        help='Desabilitar compressão de arquivos de texto'
    )

    args = parser.parse_args()

    # Criar downloader
    downloader = DocumentDownloader(
        extract_text=not args.sem_texto,
        use_ocr=args.ocr,
        max_workers=args.workers,
        cloud_provider=args.cloud,
        auto_upload=args.auto_upload,
        use_compression=not args.no_compression
    )

    # Executar download
    try:
        if args.tcu_apenas:
            logging.info("⚖️  Modo: Apenas acórdãos TCU")
            downloader.baixar_lote(lista_cnpjs=[], limite=args.limite)
        else:
            downloader.baixar_lote(limite=args.limite)
    finally:
        # Fechar sessão
        downloader.session.close()


if __name__ == "__main__":
    main()
