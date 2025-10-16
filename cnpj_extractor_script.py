#!/usr/bin/env python3
"""
Extrator massivo de licitações por CNPJ usando PNCP API
Processa lista de CNPJs e extrai todos os documentos disponíveis
Suporte para upload direto para nuvem (Hugging Face, AWS S3, Google Drive)
"""

import requests
import json
import time
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from tqdm import tqdm
import logging
import os
import hashlib
import gzip
import pickle
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from functools import lru_cache
import multiprocessing as mp

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('data/logs/extraction_cnpj.log'),
        logging.StreamHandler()
    ]
)

class RequestCache:
    """Sistema de cache para requisições HTTP."""

    def __init__(self, cache_dir: str = "data/cache"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.hits = 0
        self.misses = 0

    def _get_cache_key(self, url: str, params: dict = None) -> str:
        """Gera chave única para cache."""
        cache_str = f"{url}_{json.dumps(params, sort_keys=True) if params else ''}"
        return hashlib.md5(cache_str.encode()).hexdigest()

    def get(self, url: str, params: dict = None) -> Optional[dict]:
        """Busca resposta no cache."""
        cache_key = self._get_cache_key(url, params)
        cache_file = self.cache_dir / f"{cache_key}.gz"

        if cache_file.exists():
            try:
                with gzip.open(cache_file, 'rb') as f:
                    data = pickle.load(f)
                    self.hits += 1
                    return data
            except Exception as e:
                logging.debug(f"Erro ao ler cache: {e}")

        self.misses += 1
        return None

    def set(self, url: str, data: dict, params: dict = None):
        """Salva resposta no cache."""
        cache_key = self._get_cache_key(url, params)
        cache_file = self.cache_dir / f"{cache_key}.gz"

        try:
            with gzip.open(cache_file, 'wb') as f:
                pickle.dump(data, f)
        except Exception as e:
            logging.debug(f"Erro ao salvar cache: {e}")

    def get_stats(self) -> dict:
        """Retorna estatísticas do cache."""
        total = self.hits + self.misses
        hit_rate = (self.hits / total * 100) if total > 0 else 0
        return {
            'hits': self.hits,
            'misses': self.misses,
            'hit_rate': hit_rate
        }


class RateLimiter:
    """Rate limiter adaptativo com backoff exponencial."""

    def __init__(self, calls_per_second: float = 2.0):
        self.calls_per_second = calls_per_second
        self.min_interval = 1.0 / calls_per_second
        self.last_call = 0
        self.consecutive_errors = 0
        self.backoff_time = 0

    def wait(self):
        """Aguarda o tempo necessário antes da próxima chamada."""
        now = time.time()
        time_since_last = now - self.last_call

        # Aplicar backoff se houver erros consecutivos
        wait_time = self.min_interval + self.backoff_time

        if time_since_last < wait_time:
            time.sleep(wait_time - time_since_last)

        self.last_call = time.time()

    def register_error(self):
        """Registra erro e aumenta backoff."""
        self.consecutive_errors += 1
        self.backoff_time = min(2 ** self.consecutive_errors, 60)  # Max 60s
        logging.warning(f"⚠️  Rate limit atingido. Backoff: {self.backoff_time}s")

    def register_success(self):
        """Registra sucesso e reseta backoff."""
        if self.consecutive_errors > 0:
            self.consecutive_errors = 0
            self.backoff_time = 0
            logging.info("✓ Rate limit normalizado")


class HTTPSessionManager:
    """Gerenciador de sessões HTTP com retry automático."""

    def __init__(self, max_retries: int = 3, backoff_factor: float = 0.5):
        self.session = requests.Session()

        # Configurar retry automático
        retry_strategy = Retry(
            total=max_retries,
            backoff_factor=backoff_factor,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "OPTIONS"]
        )

        adapter = HTTPAdapter(max_retries=retry_strategy, pool_maxsize=20)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

        # Headers padrão
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })

    def get(self, url: str, **kwargs) -> requests.Response:
        """Realiza GET com retry automático."""
        kwargs.setdefault('timeout', 30)
        return self.session.get(url, **kwargs)

    def close(self):
        """Fecha a sessão."""
        self.session.close()


class CheckpointManager:
    """Gerenciador de checkpoints para retomar processamento."""

    def __init__(self, checkpoint_file: str = "data/logs/checkpoint.json"):
        self.checkpoint_file = Path(checkpoint_file)
        self.checkpoint_file.parent.mkdir(parents=True, exist_ok=True)
        self.data = self._load()

    def _load(self) -> dict:
        """Carrega checkpoint do disco."""
        if self.checkpoint_file.exists():
            try:
                with open(self.checkpoint_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logging.warning(f"Erro ao carregar checkpoint: {e}")
        return {'processados': [], 'ultima_atualizacao': None}

    def save(self):
        """Salva checkpoint no disco."""
        self.data['ultima_atualizacao'] = datetime.now().isoformat()
        with open(self.checkpoint_file, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, indent=2)

    def is_processed(self, cnpj: str) -> bool:
        """Verifica se CNPJ já foi processado."""
        return cnpj in self.data.get('processados', [])

    def mark_processed(self, cnpj: str):
        """Marca CNPJ como processado."""
        if 'processados' not in self.data:
            self.data['processados'] = []
        if cnpj not in self.data['processados']:
            self.data['processados'].append(cnpj)

    def get_remaining(self, all_cnpjs: List[str]) -> List[str]:
        """Retorna CNPJs que ainda não foram processados."""
        processados = set(self.data.get('processados', []))
        return [cnpj for cnpj in all_cnpjs if cnpj not in processados]

    def clear(self):
        """Limpa checkpoint."""
        self.data = {'processados': [], 'ultima_atualizacao': None}
        self.save()

class CloudStorage:
    """Gerenciador de armazenamento em nuvem."""
    
    def __init__(self, provider: str = "huggingface"):
        """
        Inicializa storage na nuvem.
        
        Args:
            provider: 'huggingface', 's3', 'gdrive', ou 'local'
        """
        self.provider = provider.lower()
        self._setup_provider()
    
    def _setup_provider(self):
        """Configura o provedor escolhido."""
        if self.provider == "huggingface":
            from huggingface_hub import HfApi, login
            
            # Login (use token de: https://huggingface.co/settings/tokens)
            hf_token = os.environ.get('HF_TOKEN')
            if hf_token:
                login(token=hf_token)
            
            self.api = HfApi()
            self.repo_id = os.environ.get('HF_REPO_ID', 'marcosgdev1/licitacoes-raw-data')
            logging.info(f"✓ Hugging Face configurado: {self.repo_id}")
        
        elif self.provider == "s3":
            import boto3
            
            self.s3_client = boto3.client(
                's3',
                aws_access_key_id=os.environ.get('AWS_ACCESS_KEY_ID'),
                aws_secret_access_key=os.environ.get('AWS_SECRET_ACCESS_KEY')
            )
            self.bucket_name = os.environ.get('S3_BUCKET', 'licitacoes-dataset')
            logging.info(f"✓ AWS S3 configurado: {self.bucket_name}")
        
        elif self.provider == "gdrive":
            from pydrive2.auth import GoogleAuth
            from pydrive2.drive import GoogleDrive
            
            gauth = GoogleAuth()
            gauth.LocalWebserverAuth()
            self.drive = GoogleDrive(gauth)
            
            # Criar pasta raiz se não existir
            self.root_folder_id = self._get_or_create_folder('licitacoes-raw')
            logging.info(f"✓ Google Drive configurado")
        
        elif self.provider == "local":
            logging.info("✓ Modo local (sem upload para nuvem)")
        
        else:
            raise ValueError(f"Provider não suportado: {self.provider}")
    
    def _get_or_create_folder(self, folder_name: str) -> str:
        """Cria ou obtém ID de pasta no Google Drive."""
        # Buscar pasta existente
        file_list = self.drive.ListFile({
            'q': f"title='{folder_name}' and mimeType='application/vnd.google-apps.folder' and trashed=false"
        }).GetList()
        
        if file_list:
            return file_list[0]['id']
        
        # Criar nova pasta
        folder = self.drive.CreateFile({
            'title': folder_name,
            'mimeType': 'application/vnd.google-apps.folder'
        })
        folder.Upload()
        return folder['id']
    
    def upload_file(self, local_path: Path, remote_path: str):
        """Upload de arquivo para nuvem."""
        try:
            if self.provider == "huggingface":
                self.api.upload_file(
                    path_or_fileobj=str(local_path),
                    path_in_repo=remote_path,
                    repo_id=self.repo_id,
                    repo_type="dataset"
                )
                logging.info(f"☁️  Uploaded para HF: {remote_path}")
            
            elif self.provider == "s3":
                self.s3_client.upload_file(
                    str(local_path),
                    self.bucket_name,
                    remote_path
                )
                logging.info(f"☁️  Uploaded para S3: {remote_path}")
            
            elif self.provider == "gdrive":
                file = self.drive.CreateFile({
                    'title': local_path.name,
                    'parents': [{'id': self.root_folder_id}]
                })
                file.SetContentFile(str(local_path))
                file.Upload()
                logging.info(f"☁️  Uploaded para GDrive: {local_path.name}")
            
            elif self.provider == "local":
                pass  # Já está salvo localmente
            
            return True
        
        except Exception as e:
            logging.error(f"❌ Erro no upload: {e}")
            return False
    
    def upload_folder(self, local_dir: Path, remote_prefix: str = ""):
        """Upload de pasta completa para nuvem."""
        if self.provider == "huggingface":
            try:
                self.api.upload_folder(
                    folder_path=str(local_dir),
                    path_in_repo=remote_prefix,
                    repo_id=self.repo_id,
                    repo_type="dataset"
                )
                logging.info(f"☁️  Pasta uploaded para HF: {remote_prefix}")
                return True
            except Exception as e:
                logging.error(f"❌ Erro no upload da pasta: {e}")
                return False
        else:
            # Upload arquivo por arquivo
            for file_path in local_dir.rglob("*.json"):
                remote_path = f"{remote_prefix}/{file_path.relative_to(local_dir)}"
                self.upload_file(file_path, remote_path)


class CNPJExtractor:
    """Extrator de licitações por CNPJ via PNCP."""

    def __init__(
        self,
        cnpj_file: str = "cnpj_orgaos_licitantes.txt",
        cloud_provider: str = "local",
        auto_upload: bool = False,
        use_cache: bool = True,
        use_compression: bool = True,
        max_workers: int = 4,
        resume: bool = True
    ):
        self.cnpj_file = Path(cnpj_file)
        self.output_dir = Path("data/raw/por_cnpj")
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Cloud storage
        self.cloud = CloudStorage(provider=cloud_provider)
        self.auto_upload = auto_upload

        # Otimizações
        self.use_cache = use_cache
        self.use_compression = use_compression
        self.max_workers = max_workers

        # Cache de requisições
        self.cache = RequestCache() if use_cache else None

        # Rate limiter adaptativo
        self.rate_limiter = RateLimiter(calls_per_second=2.0)

        # Gerenciador de sessão HTTP com retry
        self.http = HTTPSessionManager(max_retries=3)

        # Checkpoint manager
        self.checkpoint = CheckpointManager() if resume else None

        # APIs disponíveis
        self.apis = {
            'pncp': 'https://pncp.gov.br/api/pncp/v1',
            'comprasnet': 'https://pncp.gov.br/api/consulta/v1'
        }

        # Estatísticas expandidas
        self.stats = {
            'cnpjs_processados': 0,
            'cnpjs_com_dados': 0,
            'cnpjs_pulados': 0,
            'documentos_extraidos': 0,
            'arquivos_uploaded': 0,
            'erros': 0,
            'tempo_total': 0,
            'tempo_medio_cnpj': 0,
            'cache_hits': 0,
            'cache_misses': 0
        }

        self.inicio = None
    
    def carregar_cnpjs(self) -> List[str]:
        """Carrega lista de CNPJs do arquivo."""
        cnpjs = []
        
        logging.info(f"📂 Carregando CNPJs de {self.cnpj_file}")
        
        with open(self.cnpj_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                
                # Ignorar comentários e linhas vazias
                if line and not line.startswith('#'):
                    # Extrair CNPJ da linha
                    parts = line.split('#')[0].strip()
                    if parts:
                        # Remover formatação
                        cnpj = parts.replace('.', '').replace('/', '').replace('-', '')
                        if len(cnpj) == 14 and cnpj.isdigit():
                            cnpjs.append(cnpj)
        
        logging.info(f"✓ Carregados {len(cnpjs)} CNPJs válidos")
        return cnpjs
    
    def extrair_por_cnpj(self, cnpj: str, ano_inicial: int = 2020) -> List[Dict]:
        """Extrai todas as licitações de um CNPJ."""
        documentos = []

        # Formatar CNPJ para exibição
        cnpj_formatado = f"{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:]}"

        logging.info(f"🔍 Extraindo: {cnpj_formatado}")

        # Iterar por anos
        ano_atual = datetime.now().year

        for ano in range(ano_inicial, ano_atual + 1):
            try:
                # Endpoint de contratações por órgão
                url = f"{self.apis['pncp']}/orgaos/{cnpj}/contratacoes/ano/{ano}"

                # Tentar cache primeiro
                cached_data = None
                if self.cache:
                    cached_data = self.cache.get(url)

                if cached_data:
                    items = cached_data
                    self.stats['cache_hits'] += 1
                else:
                    # Rate limiting
                    self.rate_limiter.wait()

                    # Requisição com retry automático
                    response = self.http.get(url)

                    if response.status_code == 200:
                        dados = response.json()
                        items = dados if isinstance(dados, list) else dados.get('data', [])

                        # Salvar no cache
                        if self.cache and items:
                            self.cache.set(url, items)

                        self.rate_limiter.register_success()
                        self.stats['cache_misses'] += 1

                    elif response.status_code == 404:
                        # Sem dados para este ano
                        continue
                    elif response.status_code == 429:
                        # Rate limit atingido
                        self.rate_limiter.register_error()
                        continue
                    else:
                        logging.warning(f"  ! Erro {response.status_code} no ano {ano}")
                        continue

                if items:
                    documentos.extend(items)
                    logging.info(f"  ✓ {ano}: {len(items)} documentos")

            except Exception as e:
                logging.error(f"  ✗ Erro no ano {ano}: {e}")
                self.rate_limiter.register_error()

        # Buscar também por licitações (endpoint diferente)
        try:
            url_licitacoes = f"{self.apis['pncp']}/orgaos/{cnpj}/licitacoes"
            params = {
                'dataInicial': f"{ano_inicial}-01-01",
                'dataFinal': datetime.now().strftime("%Y-%m-%d"),
                'pagina': 1,
                'tamanhoPagina': 500
            }

            while True:
                # Verificar cache
                cached_data = None
                if self.cache:
                    cached_data = self.cache.get(url_licitacoes, params)

                if cached_data:
                    items = cached_data.get('data', [])
                    has_next = cached_data.get('hasNext', False)
                    self.stats['cache_hits'] += 1
                else:
                    # Rate limiting
                    self.rate_limiter.wait()

                    response = self.http.get(url_licitacoes, params=params)

                    if response.status_code == 200:
                        dados = response.json()
                        items = dados.get('data', [])
                        has_next = dados.get('hasNext', False)

                        # Salvar no cache
                        if self.cache:
                            self.cache.set(url_licitacoes, dados, params)

                        self.rate_limiter.register_success()
                        self.stats['cache_misses'] += 1
                    else:
                        break

                if not items:
                    break

                documentos.extend(items)

                if not has_next:
                    break

                params['pagina'] += 1

        except Exception as e:
            logging.warning(f"  ! Erro buscando licitações: {e}")

        return documentos
    
    def salvar_documentos(self, cnpj: str, documentos: List[Dict]):
        """Salva documentos de um CNPJ."""
        if not documentos:
            return

        # Criar arquivo por CNPJ
        if self.use_compression:
            output_file = self.output_dir / f"{cnpj}.json.gz"
            with gzip.open(output_file, 'wt', encoding='utf-8') as f:
                json.dump(documentos, f, ensure_ascii=False, indent=2)
        else:
            output_file = self.output_dir / f"{cnpj}.json"
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(documentos, f, ensure_ascii=False, indent=2)

        # Calcular tamanho
        tamanho_kb = output_file.stat().st_size / 1024
        logging.info(f"💾 Salvos {len(documentos)} documentos em {output_file.name} ({tamanho_kb:.1f} KB)")
    
    def processar_cnpj_individual(self, cnpj: str, ano_inicial: int = 2020) -> dict:
        """Processa um CNPJ individualmente (para uso em paralelo)."""
        try:
            # Extrair
            documentos = self.extrair_por_cnpj(cnpj, ano_inicial)

            # Salvar
            if documentos:
                self.salvar_documentos(cnpj, documentos)
                return {
                    'cnpj': cnpj,
                    'sucesso': True,
                    'num_docs': len(documentos)
                }
            else:
                return {
                    'cnpj': cnpj,
                    'sucesso': True,
                    'num_docs': 0
                }

        except Exception as e:
            logging.error(f"❌ Erro processando {cnpj}: {e}")
            return {
                'cnpj': cnpj,
                'sucesso': False,
                'erro': str(e)
            }

    def extrair_todos(self, limite: int = None, ano_inicial: int = 2020, use_parallel: bool = False):
        """Extrai de todos os CNPJs da lista."""
        self.inicio = time.time()

        cnpjs = self.carregar_cnpjs()

        # Verificar checkpoint para retomar
        if self.checkpoint:
            cnpjs_restantes = self.checkpoint.get_remaining(cnpjs)
            if len(cnpjs_restantes) < len(cnpjs):
                pulados = len(cnpjs) - len(cnpjs_restantes)
                logging.info(f"📌 Retomando: {pulados} CNPJs já processados, {len(cnpjs_restantes)} restantes")
                self.stats['cnpjs_pulados'] = pulados
                cnpjs = cnpjs_restantes

        if limite:
            cnpjs = cnpjs[:limite]
            logging.info(f"⚠️  Limitando a {limite} CNPJs para teste")

        logging.info(f"\n🚀 Iniciando extração de {len(cnpjs)} CNPJs")
        logging.info(f"⚙️  Configurações:")
        logging.info(f"   - Cache: {'Ativado' if self.use_cache else 'Desativado'}")
        logging.info(f"   - Compressão: {'Ativada' if self.use_compression else 'Desativada'}")
        logging.info(f"   - Processamento paralelo: {'Ativado' if use_parallel else 'Desativado'}")
        logging.info(f"   - Workers: {self.max_workers if use_parallel else 1}")
        logging.info("="*70)

        if use_parallel and self.max_workers > 1:
            # Processamento paralelo com ThreadPoolExecutor
            self._extrair_paralelo(cnpjs, ano_inicial)
        else:
            # Processamento sequencial
            self._extrair_sequencial(cnpjs, ano_inicial)

        # Relatório final
        self.gerar_relatorio_final()

    def _extrair_sequencial(self, cnpjs: List[str], ano_inicial: int):
        """Extração sequencial com barra de progresso."""
        for i, cnpj in enumerate(tqdm(cnpjs, desc="Processando CNPJs"), 1):
            resultado = self.processar_cnpj_individual(cnpj, ano_inicial)

            # Atualizar estatísticas
            if resultado['sucesso']:
                self.stats['cnpjs_processados'] += 1
                if resultado['num_docs'] > 0:
                    self.stats['cnpjs_com_dados'] += 1
                    self.stats['documentos_extraidos'] += resultado['num_docs']

                # Marcar checkpoint
                if self.checkpoint:
                    self.checkpoint.mark_processed(cnpj)
            else:
                self.stats['erros'] += 1

            # Checkpoint a cada 10 CNPJs
            if i % 10 == 0:
                self.salvar_estatisticas()
                if self.checkpoint:
                    self.checkpoint.save()

    def _extrair_paralelo(self, cnpjs: List[str], ano_inicial: int):
        """Extração paralela usando ThreadPoolExecutor."""
        logging.info(f"🔄 Processamento paralelo com {self.max_workers} workers")

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submeter todas as tarefas
            futures = {
                executor.submit(self.processar_cnpj_individual, cnpj, ano_inicial): cnpj
                for cnpj in cnpjs
            }

            # Processar resultados conforme completam
            with tqdm(total=len(cnpjs), desc="Processando CNPJs") as pbar:
                for future in as_completed(futures):
                    cnpj = futures[future]
                    resultado = future.result()

                    # Atualizar estatísticas
                    if resultado['sucesso']:
                        self.stats['cnpjs_processados'] += 1
                        if resultado['num_docs'] > 0:
                            self.stats['cnpjs_com_dados'] += 1
                            self.stats['documentos_extraidos'] += resultado['num_docs']

                        # Marcar checkpoint
                        if self.checkpoint:
                            self.checkpoint.mark_processed(cnpj)
                    else:
                        self.stats['erros'] += 1

                    pbar.update(1)

                    # Checkpoint periódico
                    if self.stats['cnpjs_processados'] % 10 == 0:
                        self.salvar_estatisticas()
                        if self.checkpoint:
                            self.checkpoint.save()
    
    def salvar_estatisticas(self):
        """Salva estatísticas atuais."""
        stats_file = Path("data/logs/extraction_stats.json")
        stats_file.parent.mkdir(parents=True, exist_ok=True)
        
        with open(stats_file, 'w', encoding='utf-8') as f:
            json.dump(self.stats, f, indent=2)
    
    def gerar_relatorio_final(self):
        """Gera relatório final da extração."""
        # Calcular tempo total
        if self.inicio:
            self.stats['tempo_total'] = time.time() - self.inicio
            if self.stats['cnpjs_processados'] > 0:
                self.stats['tempo_medio_cnpj'] = self.stats['tempo_total'] / self.stats['cnpjs_processados']

        # Estatísticas de cache
        if self.cache:
            cache_stats = self.cache.get_stats()
            self.stats['cache_hits'] = cache_stats['hits']
            self.stats['cache_misses'] = cache_stats['misses']

        logging.info("\n" + "="*70)
        logging.info("📊 RELATÓRIO FINAL DA EXTRAÇÃO")
        logging.info("="*70)
        logging.info(f"CNPJs processados: {self.stats['cnpjs_processados']}")
        logging.info(f"CNPJs pulados (checkpoint): {self.stats['cnpjs_pulados']}")
        logging.info(f"CNPJs com dados: {self.stats['cnpjs_com_dados']}")
        logging.info(f"Documentos extraídos: {self.stats['documentos_extraidos']:,}")
        logging.info(f"Erros: {self.stats['erros']}")

        # Taxa de sucesso
        taxa = (self.stats['cnpjs_com_dados'] / self.stats['cnpjs_processados'] * 100
                if self.stats['cnpjs_processados'] > 0 else 0)
        logging.info(f"Taxa de sucesso: {taxa:.1f}%")

        # Média de docs por CNPJ
        media = (self.stats['documentos_extraidos'] / self.stats['cnpjs_com_dados']
                if self.stats['cnpjs_com_dados'] > 0 else 0)
        logging.info(f"Média docs/CNPJ: {media:.0f}")

        # Performance
        if self.stats['tempo_total'] > 0:
            horas = int(self.stats['tempo_total'] // 3600)
            minutos = int((self.stats['tempo_total'] % 3600) // 60)
            segundos = int(self.stats['tempo_total'] % 60)
            logging.info(f"Tempo total: {horas:02d}:{minutos:02d}:{segundos:02d}")
            logging.info(f"Tempo médio/CNPJ: {self.stats['tempo_medio_cnpj']:.1f}s")

        # Cache
        if self.cache:
            total_requests = self.stats['cache_hits'] + self.stats['cache_misses']
            hit_rate = (self.stats['cache_hits'] / total_requests * 100) if total_requests > 0 else 0
            logging.info(f"Cache hit rate: {hit_rate:.1f}% ({self.stats['cache_hits']}/{total_requests})")

        logging.info("="*70)

        # Salvar relatório
        relatorio_file = Path("data/logs/relatorio_extracao.txt")
        with open(relatorio_file, 'w', encoding='utf-8') as f:
            f.write(f"RELATÓRIO DE EXTRAÇÃO POR CNPJ\n")
            f.write(f"Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"\n")
            f.write(f"CNPJs processados: {self.stats['cnpjs_processados']}\n")
            f.write(f"CNPJs pulados: {self.stats['cnpjs_pulados']}\n")
            f.write(f"CNPJs com dados: {self.stats['cnpjs_com_dados']}\n")
            f.write(f"Documentos extraídos: {self.stats['documentos_extraidos']:,}\n")
            f.write(f"Erros: {self.stats['erros']}\n")
            f.write(f"Taxa de sucesso: {taxa:.1f}%\n")
            f.write(f"Média docs/CNPJ: {media:.0f}\n")
            if self.stats['tempo_total'] > 0:
                f.write(f"Tempo total: {int(self.stats['tempo_total']//3600):02d}:{int((self.stats['tempo_total']%3600)//60):02d}:{int(self.stats['tempo_total']%60):02d}\n")
                f.write(f"Tempo médio/CNPJ: {self.stats['tempo_medio_cnpj']:.1f}s\n")
            if self.cache:
                total_requests = self.stats['cache_hits'] + self.stats['cache_misses']
                hit_rate = (self.stats['cache_hits'] / total_requests * 100) if total_requests > 0 else 0
                f.write(f"Cache hit rate: {hit_rate:.1f}%\n")


def main():
    """Executa extração."""
    import argparse

    parser = argparse.ArgumentParser(
        description='Extrai licitações massivamente por CNPJ (Otimizado)'
    )
    parser.add_argument(
        '--cnpj-file',
        default='cnpj_list.txt',
        help='Arquivo com lista de CNPJs'
    )
    parser.add_argument(
        '--limite',
        type=int,
        default=None,
        help='Limitar número de CNPJs (para testes)'
    )
    parser.add_argument(
        '--ano-inicial',
        type=int,
        default=2020,
        help='Ano inicial para busca'
    )
    parser.add_argument(
        '--cloud',
        default='local',
        choices=['local', 'huggingface', 's3', 'gdrive'],
        help='Provedor de nuvem para upload'
    )
    parser.add_argument(
        '--auto-upload',
        action='store_true',
        help='Upload automático para nuvem'
    )
    parser.add_argument(
        '--no-cache',
        action='store_true',
        help='Desabilitar cache de requisições'
    )
    parser.add_argument(
        '--no-compression',
        action='store_true',
        help='Desabilitar compressão de arquivos JSON'
    )
    parser.add_argument(
        '--parallel',
        action='store_true',
        help='Ativar processamento paralelo'
    )
    parser.add_argument(
        '--workers',
        type=int,
        default=4,
        help='Número de workers paralelos (padrão: 4)'
    )
    parser.add_argument(
        '--no-resume',
        action='store_true',
        help='Não retomar de checkpoint (começar do zero)'
    )
    parser.add_argument(
        '--clear-checkpoint',
        action='store_true',
        help='Limpar checkpoint antes de começar'
    )

    args = parser.parse_args()

    # Criar extrator com otimizações
    extractor = CNPJExtractor(
        cnpj_file=args.cnpj_file,
        cloud_provider=args.cloud,
        auto_upload=args.auto_upload,
        use_cache=not args.no_cache,
        use_compression=not args.no_compression,
        max_workers=args.workers,
        resume=not args.no_resume
    )

    # Limpar checkpoint se solicitado
    if args.clear_checkpoint and extractor.checkpoint:
        logging.info("🗑️  Limpando checkpoint...")
        extractor.checkpoint.clear()

    # Executar extração
    try:
        extractor.extrair_todos(
            limite=args.limite,
            ano_inicial=args.ano_inicial,
            use_parallel=args.parallel
        )
    finally:
        # Fechar sessão HTTP
        extractor.http.close()


if __name__ == "__main__":
    main()
