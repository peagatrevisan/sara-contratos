# Arquitetura

```mermaid
flowchart LR
  subgraph Navegador["Navegador · web/ (HTML + JS, sem framework)"]
    R[Painel] --- P[Ler contrato PDF] --- F[Fontes de dados] --- S[Sobre]
  end
  subgraph Servidor["Servidor local · FastAPI (app/)"]
    API[main.py · rotas /api]
    CORE[core/ · regras.py · extracao.py · normaliza.py]
    SVC[services/ · pncp.py · dados_sc.py · email_service.py · llm.py]
    ST[(data/*.json)]
  end
  Navegador -- HTTP localhost:8000 --> API
  API --> CORE
  API --> SVC
  API <--> ST
  SVC -- API pública --> PNCP[(PNCP)]
  SVC -- API CKAN --> SC[(dados.sc.gov.br)]
  SVC -- SMTP --> MAIL[(E-mail)]
  SVC -. opcional .-> LLM[(API Claude)]
```

## Camadas

| Pasta | Papel |
|---|---|
| `web/` | Interface: painel, leitor de PDF, fontes, sobre. Formatação pt-BR. |
| `docs/index.html` | Demonstração estática (GitHub Pages): mesma lógica de regras e leitura de PDF em JavaScript, com uma amostra de contratos reais; sem servidor e sem IA. |
| `app/main.py` | Rotas HTTP. Não tem regra de negócio: orquestra `core` e `services`. |
| `app/core/regras.py` | Vigência, faixas 30/90/120/180, criticidade por palavras-chave, categoria, score, ação sugerida. |
| `app/core/extracao.py` | Texto do PDF (PyMuPDF), remoção de cabeçalhos, **máscara de dados pessoais**, extração por regex. |
| `app/core/normaliza.py` | Formato único para registros do dados.sc.gov.br e do PNCP; omite fornecedor pessoa física. |
| `app/services/pncp.py` | Consulta `/api/consulta/v1/contratos` por CNPJ, em janelas de 365 dias, com paginação e espera em caso de 429. |
| `app/services/dados_sc.py` | Metadados do conjunto via API CKAN e leitura do arquivo JSON/CSV publicado. |
| `app/services/email_service.py` | Envio SMTP (se configurado) e links `mailto:`/Gmail sempre. |
| `app/services/llm.py` | Parecer e triagem por LLM, só com chave; base legal fixa no prompt; nunca cita nomes. |
| `app/storage.py` | Persistência simples em JSON (suficiente para o piloto; trocar por banco na escala). |

## Rotas

| Método | Rota | O que faz |
|---|---|---|
| GET | `/api/status` | Bases carregadas, SMTP e IA ativos, e-mail padrão |
| GET | `/api/fontes/sc` | Metadados ao vivo do conjunto Contratos (dados.sc.gov.br) |
| POST | `/api/fontes/sc/arquivo` | Carrega o JSON/CSV do portal, filtra a unidade, deduplica e salva |
| POST | `/api/fontes/pncp/sincronizar` | Busca contratos do órgão no PNCP e salva |
| GET | `/api/painel?ref=&fonte=` | Vigentes com dias, faixa, criticidade, score e cartões |
| POST | `/api/triagem` | Criticidade por IA (ou regra) de um contrato |
| POST | `/api/alerta` | Monta o alerta; envia por SMTP se pedido; devolve links Outlook/Gmail |
| POST | `/api/pdf/ler` | Extrai campos do PDF (regra), com máscara |
| POST | `/api/pdf/prazo` | Calcula fim, dias e faixa com a data de publicação |
| POST | `/api/pdf/parecer` | Parecer por IA (ou regra) |
| GET/POST/DELETE | `/api/enviados` | Contratos enviados pelo gestor (não entram nos cartões) |

## Decisões

- **Regra antes de IA**: tudo que é cálculo é determinístico e testável; a IA só sugere e sempre com selo "revisar".
- **Data de referência explícita**: a tela mostra e permite fixar a data (ex.: recorte 11/12/2026) para os números não mudarem sozinhos.
- **Enviados separados**: contratos enviados por PDF não entram nos cartões, para não misturar base oficial com conferência manual.
- **Privacidade por padrão**: máscara antes de exibir ou enviar à IA; PDFs só em memória; `data/` fora do Git.
- **Sem dependência de nuvem**: roda em `localhost`; e-mail e IA são opcionais.

## Próximos passos

Comparação de preço com o Banco de Preços em Saúde (Lei 14.133, art. 23), aditivos e preço homologado,
visão de rede (unidades × contratos × fornecedores), OCR para PDFs escaneados e banco de dados para multiusuário.
