# Agente de Busca de Vagas

*Repositório privado: esta página resume o projeto.*

## Problema

Procurar vagas em vários sites é repetitivo, e a maioria das vagas não combina com o perfil. Algumas vagas nunca devem receber candidatura, então a busca precisa de regras rígidas, não só de preferências. Um LLM ajuda a ordenar as vagas, mas não dá para confiar nele para a decisão final nem para fazer cumprir essas regras.

## Arquitetura

- **Coleta:** APIs abertas de vagas (Himalayas, Jobicy) e as páginas de carreira no Greenhouse, Lever e Ashby das empresas que eu aprovo. Novas fontes entram atrás da mesma interface. As vagas são deduplicadas entre as fontes e guardadas em SQLite, com o histórico completo de status.
- **Pipeline de triagem:** toda vaga passa pelas mesmas etapas: um **filtro de empresas determinístico e fail-closed** (qualquer empresa pode ser adicionada a uma blocklist na configuração), filtros de idioma e de trabalho remoto, um **detector de prompt injection** e uma nota do LLM. A triagem só pode bloquear ou ordenar. Ela nunca aprova.
- **Camada de LLM:** provedor plugável, local (Ollama, nada sai da máquina) ou a API do Claude. O modelo só pode *adicionar* restrições. Se ele falhar, a vaga espera revisão em vez de passar.
- **Humano no controle:** só eu aprovo uma vaga. Antes de qualquer envio, o filtro de empresas roda de novo na página aberta, e o formulário só é enviado depois da minha confirmação explícita. O modo de simulação (dry-run) é o padrão.
- **Interfaces:** uma CLI e um app web local (FastAPI).

## Como foi construído

O projeto segue **spec-driven development (SDD)**: toda funcionalidade começa como uma spec (problema, requisitos com critérios de aceite), depois um design com ADRs, depois uma lista de tarefas, e só então o código. O projeto tem 9 specs e 11 ADRs.

## Stack

Python, Pydantic, Playwright, FastAPI, SQLite, Claude API, Ollama, pytest.

## Resultados

- **Evals como testes:** mais de 70 casos rotulados para nota, elegibilidade e prompt injection, além de um eval offline para o filtro de empresas. Eles permitem comparar modelos e provedores antes de trocar.
- **Cerca de 490 testes automatizados.**
- **Controle de custo:** um limite, por busca, de quantas vagas vão para o modelo pago, e relatórios de uso por fonte.
