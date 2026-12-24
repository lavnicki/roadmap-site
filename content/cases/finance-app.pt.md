# App de Finanças Pessoais

*Repositório público. O código e os dados de teste são públicos; os meus dados financeiros não, por isso não há demo. O código, as specs e a documentação estão em português.*

## Problema

Minhas contas, cartões e financiamentos ficam em bancos diferentes, e nenhum deles mostra o número de que eu preciso: quanto sobra depois da próxima fatura. As parcelas dificultam, porque uma compra de hoje tira dinheiro dos meses seguintes. Eu queria uma visão única, somente leitura, sem copiar extrato para planilha.

## Arquitetura

- **Ingestão:** um job agendado lê contas, transações, faturas e financiamentos pelo Open Finance, com a Pluggy como provedor. O provedor fica atrás de uma interface, então os testes e a execução local usam um provedor fictício. O app nunca movimenta dinheiro.
- **Sincronização idempotente:** os dados brutos são gravados primeiro e normalizados depois. Rodar a mesma sincronização duas vezes não muda nada, e ela nunca desfaz uma correção que eu fiz à mão.
- **Regras:** categorias, parcelas e transferências entre as minhas próprias contas são funções puras, sem I/O e sem relógio, então toda regra pode ser testada com uma data fixa.
- **Banco de dados:** Postgres com row-level security forçada em toda tabela de usuário, mesmo com um só usuário hoje. O isolamento é uma propriedade do banco, e não de cada consulta.
- **App web:** páginas renderizadas no servidor (FastAPI, Jinja2, HTMX) para ver quanto sobra depois da próxima fatura, gastos por categoria, parcelas, conexões e categorias.

## Como foi construído

Agentes de IA escreveram o código a partir de specs, dentro da Fábrica de Software com Agentes, outro projeto deste site: um modelo constrói, outro diferente revisa, e gates automáticos decidem se um pull request pode entrar. O repositório tem {finance_prs} pull requests com merge feito, e o design registra {finance_adrs} ADRs. Eu aprovo cada deploy em produção.

## Stack

Python, FastAPI, Jinja2, HTMX, Postgres (Supabase), Pluggy, Google Cloud (Cloud Run, Cloud Scheduler, Secret Manager), Terraform, GitHub Actions, pytest.

## Resultados

- **Em produção desde dezembro de 2026,** para um usuário: eu.
- **{finance_tests} testes automatizados,** todos com dados fictícios. Uma varredura em cada pull request procura dados pessoais.
- **O que não existe:** orçamento, alertas de orçamento, pagamentos recorrentes, previsão de saldo e acesso para outras pessoas. O primeiro mês completo de uso real também não foi conferido.
