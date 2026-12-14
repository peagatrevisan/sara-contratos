"""Testes das regras de extração com trechos no formato dos contratos da SES/SC (sem dados pessoais)."""
from datetime import date

from app.core import extracao as x
from app.core import regras

CONTRATO = """CONTRATO DE PRESTAÇÃO DE SERVIÇOS
Contrato nº 648/2025 – SES 53627/2024
CONTRATANTE: Secretaria de Estado da Saúde /Fundo Estadual de Saúde
CNPJ: 80.673.411/0001-87
CONTRATADA: EMPRESA EXEMPLO LTDA. CNPJ: 00.000.000/0001-00
CLÁUSULA PRIMEIRA – DO OBJETO DO CONTRATO 1.1. Constitui objeto do presente Contrato a contratação de serviços terceirizados continuados de limpeza, conforme especificações.
3.2. O preço total mensal dos postos para a prestação dos serviços será de R$ 5.684.991,66 (cinco milhões).
5.1. O prazo de vigência da contratação é de 24 (vinte quatro) meses contados da publicação no
DOE, prorrogável por até 10 anos, na forma dos artigos 106 e 107 da Lei Federal n° 14.133/2021.
5.4.1. A Contratada deverá manifestar por escrito, à CONTRATANTE seu interesse ou desinteresse na prorrogação do presente contrato, no prazo de até 15 (quinze) dias corridos.
Contato: fulano@saude.sc.gov.br (48) 3664-8754 CPF 123.456.789-00
Assinaturas do documento
FULANO (CPF: 751.XXX.849-XX)
"""


def test_campos_do_contrato():
    e = x.extrair(CONTRATO)
    assert e.tipo == "Contrato"
    assert e.numero == "648/2025"
    assert e.cnpj_contratada == "00.000.000/0001-00"
    assert e.preco_mensal == 5684991.66
    assert e.vigencia_meses == 24
    assert e.valor_total == round(5684991.66 * 24, 2)
    assert e.conta_da_publicacao and e.prorrogavel_ate_anos == 10
    assert any("15 (quinze) dias" in t for t in e.trechos_prorrogacao)


def test_mascara():
    m = x.mascarar(x.normalizar(CONTRATO))
    assert "fulano@" not in m and "123.456.789-00" not in m and "3664-8754" not in m
    assert "751.XXX" not in m and "Assinaturas do documento" not in m


def test_fim_pela_publicacao():
    e = x.extrair(CONTRATO)
    assert x.calcular_fim(e, date(2025, 12, 5)) == date(2027, 12, 5)


def test_regras():
    assert regras.faixa(6) == "≤30 dias" and regras.faixa(150) == "≤180 dias" and regras.faixa(200) == ">180 dias"
    assert regras.criticidade("Manutenção de mesas cirúrgicas")[0] == "Alta"
    assert regras.criticidade("Locação de Imóvel para a Agência de Saúde")[0] == "Baixa"
    assert not regras.eh_vigente(date(2026, 12, 31), "Encerrado", date(2026, 12, 11))
    assert regras.eh_vigente(date(2026, 12, 31), "Em Execução", date(2026, 12, 11))
