# Agente de Triagem de Vagas

*Repositório privado: esta página resume o projeto.*

## Problema

Ler vagas em várias fontes é repetitivo, e a maioria das vagas não combina com o perfil. Muitas vagas não são relevantes e podem ser descartadas logo no início, então a triagem precisa de regras rígidas, não só de preferências. Um LLM ajuda a ordenar as vagas, mas não dá para confiar nele para a decisão final nem para fazer cumprir essas regras.

## Arquitetura

- **Coleta:** APIs abertas de vagas e as páginas públicas de carreira das empresas que eu aprovo. Novas fontes entram atrás da mesma interface. As vagas são deduplicadas entre as fontes e guardadas em SQLite, com o histórico completo de status.
- **Pipeline de triagem:** toda vaga passa pelas mesmas etapas: um **filtro de regras determinístico e fail-closed**, filtros de idioma e de trabalho remoto, um **detector de prompt injection** e uma nota do LLM. A triagem só pode bloquear ou ordenar. Ela nunca aprova.
- **Camada de LLM:** o Claude dá as notas às vagas, pelo Claude Code na minha assinatura ou pela API do Claude, atrás de uma interface de provedor plugável. O modelo só pode *adicionar* restrições. Se ele falhar, a vaga espera revisão em vez de passar.
- **Humano no controle:** o agente ordena as vagas e explica cada pontuação. Uma pessoa revisa os resultados e toma todas as decisões.
- **Interfaces:** um app web privado (FastAPI) para celular e computador, e um worker no meu computador para as etapas que precisam dele. A CLI e um modo só local continuam existindo. Onde cada parte roda está em Como roda.

## Como foi construído

O projeto segue **spec-driven development (SDD)**: toda funcionalidade começa como uma spec (problema, requisitos com critérios de aceite), depois um design com ADRs, depois uma lista de tarefas, e só então o código. O projeto tem {agent_specs} specs e {agent_adrs} ADRs.

## Stack

Python, Pydantic, FastAPI, SQLite, Claude API, Claude Code, pytest, Google Cloud (Cloud Run, Cloud Scheduler), Terraform.

## Resultados

- **Evals como testes:** {agent_eval_cases} casos rotulados para nota, elegibilidade, prompt injection e o filtro de regras. Eles permitem comparar modelos e provedores antes de trocar.
- **{agent_tests} testes automatizados.**
- **Controle de custo:** um limite, por busca, de quantas vagas vão para o modelo pago, e relatórios de uso por fonte.
