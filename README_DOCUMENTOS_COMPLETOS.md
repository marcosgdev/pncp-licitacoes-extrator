# 📄 Download de Documentos Completos (PDFs)

Este script baixa os documentos completos (PDFs) das licitações e acórdãos, extraindo o texto para criar um dataset rico para treinar modelos de IA.

---

## 🎯 O que faz?

### **Transforma isso (metadados):**
```json
{
  "objetoContrato": "AQUISIÇÃO DE 2 APARELHOS DE AR...",
  "valorInicial": 21000.0
}
```

### **Em isso (documento completo):**
```
PREGÃO ELETRÔNICO Nº 324/2021
MINISTÉRIO DA FAZENDA

1. OBJETO DA LICITAÇÃO
   Aquisição de 2 aparelhos de ar condicionado...

2. JUSTIFICATIVA
   Os aparelhos atuais apresentam defeitos...

3. ESPECIFICAÇÕES TÉCNICAS
   3.1 Capacidade: 48.000 BTU/h
   3.2 Tipo: Piso-teto
   ...

[5.000 - 50.000 palavras de contexto rico]
```

---

## 📦 Instalação

### **1. Instalar biblioteca para extrair texto de PDFs:**
```bash
pip install PyPDF2
```

### **2. Estrutura de pastas (criada automaticamente):**
```
data/
├── raw/
│   ├── por_cnpj/              # Metadados (entrada)
│   ├── tcu/                    # Acórdãos TCU (entrada)
│   └── documentos_completos/   # Saída
│       ├── pdfs/               # PDFs baixados
│       └── textos/             # Textos extraídos
└── logs/
    └── download_pdfs.log
```

---

## 🚀 Como Usar

### **Teste Rápido (10 documentos):**
```bash
python download_documentos_completos.py --limite 10
```

### **✅ Baixar TCU com upload para Hugging Face (RECOMENDADO):**
```bash
python download_documentos_completos.py --tcu-apenas --cloud huggingface --auto-upload
```
- ✅ Rápido (~50k acórdãos em 1-2 horas)
- ✅ PDFs diretos (sem necessidade de API)
- ✅ Alta qualidade de texto
- ✅ **Upload automático para nuvem** ☁️
- ✅ **Organizado em pastas** (documentos_completos/pdfs/tcu/)

### **Download completo PNCP + TCU com upload:**
```bash
python download_documentos_completos.py --cloud huggingface --auto-upload
```
⚠️ **Atenção:** Pode levar MUITO tempo e espaço em disco!

### **Apenas local (sem upload):**
```bash
python download_documentos_completos.py --tcu-apenas
```

### **Download sem extrair texto (mais rápido):**
```bash
python download_documentos_completos.py --sem-texto --limite 100
```

### **Aumentar velocidade (mais threads):**
```bash
python download_documentos_completos.py --workers 10 --limite 1000
```

---

## ⚙️ Opções Avançadas

| Parâmetro | Descrição | Padrão |
|-----------|-----------|--------|
| `--limite N` | Limitar a N documentos | Sem limite |
| `--sem-texto` | Baixar só PDFs, sem extrair texto | Extrai texto |
| `--workers N` | Número de downloads paralelos | 5 |
| `--tcu-apenas` | Baixar apenas acórdãos TCU | Todos |
| `--cloud PROVIDER` | Nuvem: local, huggingface, s3, gdrive | local |
| `--auto-upload` | Upload automático para nuvem | Desabilitado |

---

## 📊 O que você obtém?

### **Para cada documento:**

1. **PDF original** (`pdfs/ACORDAO-COMPLETO-2731474.pdf`)
   - Documento completo
   - Tamanho: 50 KB - 5 MB
   - Formato: PDF

2. **Texto extraído** (`textos/ACORDAO-COMPLETO-2731474.txt`)
   - Texto limpo e processável
   - Tamanho: 10 KB - 500 KB
   - Formato: TXT UTF-8
   - Pronto para treinar IA

---

## 📈 Estimativas

### **Acórdãos TCU:**
- Documentos: ~50.000
- Tamanho médio: 500 KB/PDF
- **Total: ~25 GB**
- Tempo: 1-2 horas
- Taxa de sucesso: ~95%

### **Contratos PNCP:**
- Documentos: ~450.000
- Tamanho médio: 1-2 MB/PDF
- **Total: ~500 GB - 1 TB**
- Tempo: 10-20 horas
- Taxa de sucesso: ~30-50% (nem todos têm PDF)

---

## 💡 Estratégia Recomendada

### **Opção 1: Começar com TCU (Melhor custo-benefício)**
```bash
# 1. Baixar acórdãos TCU (1-2h)
python download_documentos_completos.py --tcu-apenas

# Resultado: ~50k documentos completos, 25 GB
```

### **Opção 2: Amostra PNCP Seletiva**
```bash
# 2. Baixar amostra de contratos PNCP (teste com 1000)
python download_documentos_completos.py --limite 1000

# Análise: Ver quantos % têm PDFs disponíveis
# Depois decidir se baixa mais
```

### **Opção 3: Híbrida (Recomendado)**
```bash
# 1. TCU completo
python download_documentos_completos.py --tcu-apenas

# 2. PNCP seletivo (5-10k documentos)
python download_documentos_completos.py --limite 10000

# Total: ~60k documentos, ~50 GB, 2-3 horas
```

---

## 🔍 Verificar Progresso

### **Durante execução:**
- Console mostra progresso em tempo real
- Barra de progresso com tqdm
- Logs detalhados em `data/logs/download_pdfs.log`

### **Após conclusão:**
```bash
# Ver relatório
cat data/logs/relatorio_download_pdfs.txt

# Contar PDFs baixados
dir data\raw\documentos_completos\pdfs | find /c ".pdf"

# Ver tamanho total
dir data\raw\documentos_completos\pdfs
```

---

## 🎯 Próximos Passos

### **Depois de baixar os documentos:**

1. **Criar dataset enriquecido:**
```python
# Juntar metadados + texto completo
{
  "id": "00394460000141-1-000001/2021",
  "metadados": {...},
  "texto_completo": "PREGÃO ELETRÔNICO...",
  "num_palavras": 12543
}
```

2. **Treinar modelo de IA:**
- Fine-tuning BERT para classificação
- GPT para Q&A
- Análise de conformidade

3. **Upload para Hugging Face:**
```bash
# Seus documentos completos vão enriquecer o dataset!
```

---

## ⚠️ Avisos Importantes

### **Espaço em Disco:**
- ✅ TCU: ~25 GB
- ⚠️ PNCP completo: ~500 GB - 1 TB
- **Verifique espaço antes de começar!**

### **Tempo:**
- ✅ TCU: 1-2 horas
- ⚠️ PNCP completo: 10-20 horas
- **Execute em horário adequado**

### **Taxa de Sucesso:**
- ✅ TCU: ~95% (URLs diretas)
- 🟡 PNCP: ~30-50% (nem todos têm PDF via API)

### **Rate Limiting:**
- Script tem delay de 0.2s entre downloads
- Respeita servidores do governo
- Ajuste `--workers` se necessário

---

## 🆘 Problemas Comuns

### **Erro: PyPDF2 não instalado**
```bash
pip install PyPDF2
```

### **PDFs corrompidos:**
- Normal: ~5-10% podem falhar
- Script continua automaticamente
- Erros registrados no log

### **Disco cheio:**
```bash
# Limpar PDFs antigos se necessário
rm data/raw/documentos_completos/pdfs/*.pdf

# Ou baixar sem extrair texto (economiza 50% de espaço)
python download_documentos_completos.py --sem-texto
```

---

## 📞 Suporte

- Logs detalhados: `data/logs/download_pdfs.log`
- Relatório final: `data/logs/relatorio_download_pdfs.txt`
- Estatísticas em tempo real no console

---

**Criado para enriquecer seu dataset e criar modelos de IA de alta qualidade! 🚀**
