# SARA · Saúde: Alerta de Renovação Antecipada

*Nenhum contrato vence sem ser visto.*

Plataforma para o **gestor de contratos da saúde pública estadual (SC)** acompanhar os prazos de vigência,
priorizar o que afeta o paciente e agir dentro da janela de **180 dias** que a norma exige para iniciar a renovação
(IN SEA/SC nº 7/2026, art. 6º, §2º). Quando o prazo se perde, sobra a contratação emergencial (Lei 14.133/2021, art. 75, VIII).

Projeto criado no **Hackathon Trainee Softplan 2026** e evoluído depois do evento, com apoio de IA.

## Demonstração

- **Online:** https://peagatrevisan.github.io/sara-contratos/ — painel com o recorte de 11/12/2026, alertas por e-mail e leitura de contrato em PDF. Nesta versão a IA fica desligada.
- **Completa:** rode localmente (abaixo) para ter a busca no PNCP, o envio automático de e-mail e o parecer com IA.

## Antes e depois

![SARA: versão do hackathon e versão atual](docs/antes-depois.png)

## Rodar em 1 minuto

Pré-requisito: **Python 3.10+** instalado.

| Sistema | Comando |
|---|---|
| Windows | dê dois cliques em `run.bat` |
| macOS / Linux | `./run.sh` |

Abra **http://localhost:8000**. (O script cria um ambiente virtual, instala as dependências e abre o navegador.)

Manual: `python -m venv .venv`, ative, `pip install -r requirements.txt`, `python -m uvicorn app.main:app --port 8000`.

## Como usar

1. **Fontes de dados** → **Buscar no PNCP** (API pública, CNPJ do Fundo Estadual de Saúde já preenchido)
   e/ou carregue o arquivo `contratos.json`/`.csv` baixado do **dados.sc.gov.br** (conjunto *Contratos*).
   O botão *Ver atualização no portal (API)* mostra a data da última atualização e os links de download.
2. **Painel** → cartões com número e % dos vigentes (30/90/120/180 dias), filtros, ranking por prazo ou score,
   detalhe do contrato e **alerta por e-mail** (envio automático via SMTP ou e-mail pronto no Outlook/Gmail).
3. **Ler contrato (PDF)** → envie o contrato ou o Termo de Referência. A regra extrai número, CNPJ, preço mensal,
   total, vigência e cláusulas de prorrogação; informe a data de publicação no DOE e a Sara calcula o prazo.
   **Gerar parecer** usa a IA se houver chave; sem chave, gera o parecer por regra. **Adicionar ao painel** guarda o contrato.

## Configuração opcional (`.env`)

Copie `.env.example` para `.env`:

- **E-mail automático**: `SMTP_*` (no Gmail, use uma *senha de app*). Sem isso, os botões Outlook/Gmail abrem o e-mail pronto.
- **IA**: `ANTHROPIC_API_KEY`. Sem chave, tudo funciona só com regras.

## Regra calcula · IA sugere · pessoa decide

- **Regra**: vigência, dias restantes, faixas, score `0,5 × vencimento + 0,3 × valor + 0,2 × criticidade`, extração do PDF.
- **IA** (opcional): parecer, riscos e checklist a partir das cláusulas já mascaradas, citando só a base legal fornecida.
- **Pessoa**: confere os campos, informa a data de publicação, valida e decide.

## Dados, limitações e privacidade

- Fontes: **PNCP** (`pncp.gov.br/api/consulta`) e **Portal de Dados Abertos de SC** (`dados.sc.gov.br`, conjunto *Contratos*).
- A base do dados.sc.gov.br **não inclui contratos da SES geridos em outro sistema**; no PNCP a busca é por data de publicação.
- Criticidade e categoria são **sugestões por palavras-chave**; precisam de revisão humana.
- PDFs escaneados (só imagem) não são lidos nesta versão.
- Fornecedor pessoa física aparece como "nome omitido"; CPF, e-mail, telefone e matrícula são mascarados;
  os PDFs ficam só em memória e `data/` não vai para o Git.

Arquitetura e decisões: [`docs/ARQUITETURA.md`](docs/ARQUITETURA.md).

## Testes

```bash
pip install pytest && python -m pytest -q
```
